"""Run llama.cpp's llama-server as a child process on 127.0.0.1 and talk to it.

The app never touches the GPU itself: llama-server (Vulkan build) does, and we
speak its OpenAI-style HTTP API on localhost. Nothing is exposed to the network.
"""

from __future__ import annotations

import json
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Iterator

from .catalog import ENGINE, ENGINE_VERSION, Model, pick_model
from .download import data_dir, fetch
from .winjob import bind_to_this_process

# (stage, done, total). stage is "engine", "model", "starting" or "ready".
Status = Callable[[str, int, int], None]

# Older builds log "ggml_vulkan: 0 = NAME (driver) | ...";
# `llama-server --list-devices` prints "  Vulkan0: NAME (8176 MiB, 7378 MiB free)".
_DEVICE_RE = re.compile(r"ggml_vulkan: \d+ = (.+?)(?: \(|\s*\||$)|^\s*Vulkan\d+: (.+?) \(\d+ MiB")
_LAYERS_RE = re.compile(r"offloaded (\d+)/(\d+) layers to GPU")


def parse_device(lines: Iterable[str]) -> str | None:
    """First Vulkan device, e.g. 'AMD Radeon RX 6650 XT'."""
    for line in lines:
        m = _DEVICE_RE.search(line)
        if m:
            return (m.group(1) or m.group(2)).strip()
    return None


def list_devices(exe: Path) -> list[str]:
    """Ask the engine which GPUs it can use (fast, no model loaded)."""
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    try:
        out = subprocess.run([str(exe), "--list-devices"], capture_output=True, text=True,
                             cwd=exe.parent, timeout=60, creationflags=flags)
    except (OSError, subprocess.TimeoutExpired):
        return []
    return (out.stdout + out.stderr).splitlines()


def parse_layers(lines: Iterable[str]) -> tuple[int, int] | None:
    for line in lines:
        m = _LAYERS_RE.search(line)
        if m:
            return int(m.group(1)), int(m.group(2))
    return None


def parse_sse(lines: Iterable[bytes]) -> Iterator[dict]:
    """Yield JSON objects from a text/event-stream body."""
    for raw in lines:
        line = raw.decode("utf-8", "replace").strip()
        if not line.startswith("data:"):
            continue
        payload = line[5:].strip()
        if payload == "[DONE]":
            return
        try:
            yield json.loads(payload)
        except json.JSONDecodeError:
            continue


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def ensure_engine(status: Status | None = None) -> Path:
    """Download (once) and unpack the pinned llama.cpp Vulkan build. Returns llama-server.exe."""
    root = data_dir() / "engines"
    folder = root / f"llama-{ENGINE_VERSION}"
    exe = next(folder.rglob("llama-server.exe"), None) if folder.exists() else None
    if exe:
        return exe
    zip_path = fetch(ENGINE, root / f"llama-{ENGINE_VERSION}-vulkan.zip",
                     (lambda d, t: status("engine", d, t)) if status else None)
    tmp = folder.with_name(folder.name + ".tmp")
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(tmp)  # zipfile strips absolute paths and ".." parts
    tmp.replace(folder)
    exe = next(folder.rglob("llama-server.exe"), None)
    if not exe:
        raise FileNotFoundError(f"llama-server.exe not found in {ENGINE.name}")
    return exe


def installed(vram_gb: float) -> bool:
    """True when engine and model are already on disk, so starting needs no download."""
    model = pick_model(vram_gb)
    root = data_dir()
    engine_ok = any((root / "engines" / f"llama-{ENGINE_VERSION}").rglob("llama-server.exe"))
    marker = root / "models" / (model.file.name + ".ok")
    return engine_ok and marker.exists() and marker.read_text().strip() == model.file.sha256


def ensure_model(model: Model, status: Status | None = None) -> Path:
    return fetch(model.file, data_dir() / "models" / model.file.name,
                 (lambda d, t: status("model", d, t)) if status else None)


@dataclass
class ChatResult:
    text: str
    tokens: int
    tokens_per_second: float
    prompt_tokens_per_second: float = 0.0


class LlamaServer:
    def __init__(self, exe: Path, model: Model, model_path: Path, gpu_layers: int = 999,
                 extra_args: list[str] | None = None):
        self.exe, self.model, self.model_path = exe, model, model_path
        self.gpu_layers = gpu_layers
        self.extra_args = list(extra_args or [])
        self.port = _free_port()
        self.log: list[str] = []
        self.devices: list[str] = []
        self.proc: subprocess.Popen | None = None

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    @property
    def device(self) -> str | None:
        return parse_device(self.log) or parse_device(self.devices)

    @property
    def layers(self) -> tuple[int, int] | None:
        return parse_layers(self.log)

    def start(self, timeout: float = 180) -> None:
        cmd = [
            str(self.exe), "-m", str(self.model_path),
            "--host", "127.0.0.1", "--port", str(self.port),
            "-ngl", str(self.gpu_layers), "-c", str(self.model.context),
            # One request at a time gets the whole context window. Newer builds default to
            # several slots, which can split -c between them and silently shorten long chats.
            "-np", "1",
            "--jinja", *self.extra_args,
        ]
        self.devices = list_devices(self.exe)
        flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                     cwd=self.exe.parent, creationflags=flags)
        bind_to_this_process(self.proc)  # dies with maxio even on a crash, freeing the VRAM
        threading.Thread(target=self._pump, daemon=True).start()
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.proc.poll() is not None:
                tail = "\n".join(self.log[-15:])
                raise RuntimeError(f"llama-server exited ({self.proc.returncode}):\n{tail}")
            try:
                with urllib.request.urlopen(self.url + "/health", timeout=2) as r:
                    if r.status == 200:
                        return
            except (urllib.error.URLError, OSError):
                pass
            time.sleep(0.5)
        self.stop()
        raise TimeoutError("llama-server did not become ready")

    def _pump(self) -> None:
        assert self.proc and self.proc.stdout
        for raw in self.proc.stdout:
            self.log.append(raw.decode("utf-8", "replace").rstrip())
            if len(self.log) > 2000:
                del self.log[:1000]

    def chat(self, messages: list[dict], on_token: Callable[[str], None] | None = None,
             max_tokens: int = 1024, temperature: float = 0.7, seed: int | None = None) -> ChatResult:
        body = {
            "messages": messages, "stream": True, "max_tokens": max_tokens,
            "temperature": temperature,
            # Qwen3 thinks out loud by default; a trading assistant should just answer.
            "chat_template_kwargs": {"enable_thinking": False},
        }
        if seed is not None:
            body["seed"] = seed
        req = urllib.request.Request(self.url + "/v1/chat/completions", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        parts: list[str] = []
        timings: dict = {}
        started = time.monotonic()
        tokens = 0
        with urllib.request.urlopen(req, timeout=600) as resp:
            for event in parse_sse(resp):
                timings = event.get("timings") or timings
                for choice in event.get("choices", []):
                    piece = (choice.get("delta") or {}).get("content")
                    if piece:
                        tokens += 1
                        parts.append(piece)
                        if on_token:
                            on_token(piece)
        elapsed = max(time.monotonic() - started, 1e-6)
        return ChatResult(
            text="".join(parts).strip(),
            tokens=int(timings.get("predicted_n") or tokens),
            tokens_per_second=float(timings.get("predicted_per_second") or tokens / elapsed),
            prompt_tokens_per_second=float(timings.get("prompt_per_second") or 0.0),
        )

    def stop(self) -> None:
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None


def ensure_ready(vram_gb: float, status: Status | None = None) -> LlamaServer:
    """Everything needed for a first answer: engine, model, running server."""
    model = pick_model(vram_gb)
    exe = ensure_engine(status)
    path = ensure_model(model, status)
    if status:
        status("starting", 0, 0)
    server = LlamaServer(exe, model, path)
    server.start()
    if status:
        status("ready", 0, 0)
    return server
