"""One shared Private AI service for the window: set up once in the background,
then answer questions. The UI polls ``snapshot()``; worker threads never touch UI."""

from __future__ import annotations

import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Iterator

from .server import ChatResult, LlamaServer, ensure_ready, installed

SYSTEM = (
    "You are maxio, a private assistant running fully offline on the user's own PC. "
    "Be concise and concrete. Always reply in the language of the user's latest message. "
    "When markets come up, explain and summarise; never tell the user to buy or sell, "
    "and remind them it is not financial advice."
)


@dataclass
class Snapshot:
    stage: str = "idle"  # idle, engine, model, starting, ready, error
    done: int = 0
    total: int = 0
    error: str = ""
    model: str = ""
    device: str = ""
    layers: str = ""
    busy: bool = False
    partial: str = ""
    last: ChatResult | None = None
    turn: int = 0  # increments when an answer finishes


@dataclass
class AiService:
    vram_gb: float = 0.0
    _snap: Snapshot = field(default_factory=Snapshot)
    _lock: threading.Lock = field(default_factory=threading.Lock)
    _server: LlamaServer | None = None
    _history: list[dict] = field(default_factory=list)

    def snapshot(self) -> Snapshot:
        with self._lock:
            return Snapshot(**vars(self._snap))

    def _set(self, **kw) -> None:
        with self._lock:
            for k, v in kw.items():
                setattr(self._snap, k, v)

    def start(self) -> None:
        """Begin setup in the background. Safe to call again after an error."""
        with self._lock:
            if self._snap.stage not in ("idle", "error"):
                return
            self._snap.stage, self._snap.error = "engine", ""
        threading.Thread(target=self._setup, daemon=True).start()

    def _setup(self) -> None:
        try:
            server = ensure_ready(self.vram_gb, lambda s, d, t: self._set(stage=s, done=d, total=t))
        except Exception as exc:  # shown in the window, with a retry button
            self._set(stage="error", error=str(exc))
            return
        self._server = server
        layers = server.layers
        self._set(stage="ready", model=server.model.label, device=server.device or "GPU",
                  layers=f"{layers[0]}/{layers[1]}" if layers else "")

    def ask(self, question: str) -> bool:
        with self._lock:
            if self._snap.stage != "ready" or self._snap.busy or not question.strip():
                return False
            self._snap.busy, self._snap.partial = True, ""
        self._history.append({"role": "user", "content": question.strip()})
        threading.Thread(target=self._answer, daemon=True).start()
        return True

    def _answer(self) -> None:
        def on_token(piece: str) -> None:
            with self._lock:
                self._snap.partial += piece

        try:
            assert self._server
            messages = [{"role": "system", "content": SYSTEM}] + self._history[-12:]
            result = self._server.chat(messages, on_token)
            self._history.append({"role": "assistant", "content": result.text})
            self._set(busy=False, last=result, partial=result.text, turn=self.snapshot().turn + 1)
        except Exception as exc:
            self._history.pop()
            self._set(busy=False, error=f"Answer failed: {exc}", turn=self.snapshot().turn + 1)

    @contextmanager
    def borrow(self, timeout: float = 240) -> Iterator[LlamaServer | None]:
        """Hold the engine for a benchmark: start it if needed, block chat while held.

        Yields None if the engine is not installed or failed to start (see snapshot().error).
        Never starts a download: that stays an explicit choice in the Private AI tab.
        """
        if self.snapshot().stage == "idle" and not installed(self.vram_gb):
            yield None
            return
        self.start()
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            with self._lock:
                stage, busy = self._snap.stage, self._snap.busy
                if stage == "ready" and not busy:
                    self._snap.busy = True
                    break
            if stage == "error":
                yield None
                return
            time.sleep(0.25)
        else:
            yield None
            return
        try:
            yield self._server
        finally:
            self._set(busy=False)

    def reset(self) -> None:
        """Forget the conversation (not while an answer is still streaming)."""
        with self._lock:
            if self._snap.busy:
                return
            self._snap.partial, self._snap.last = "", None
        self._history.clear()

    def stop(self) -> None:
        if self._server:
            self._server.stop()
            self._server = None
