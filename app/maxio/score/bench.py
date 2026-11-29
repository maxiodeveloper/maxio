"""The measurements behind PC Score. Each one is short, fixed and repeated, so a
rerun lands within a few percent (the M3 bar is under 5%). Every test keeps the
best of three samples: interference only ever makes a sample slower.

- CPU: zlib compression of a fixed 1 MiB buffer (half random, half zeros), one
  thread and then one thread per logical core. zlib releases the GIL, so Python
  threads really run in parallel. Chosen over hashing because SHA has dedicated
  instructions on some CPUs only, which would skew the comparison.
- Memory: copying a 256 MiB buffer (a memcpy), reported as GB/s read + write.
- GPU AI: llama-server with the model maxio picked for this card. Prompt reading
  (a fixed ~700-token text, prompt cache off) and generation (exactly 128
  tokens, end-of-text ignored, temperature 0).
"""

from __future__ import annotations

import json
import os
import threading
import time
import urllib.request
import zlib
from dataclasses import asdict, dataclass
from typing import Callable

# (phase label, 0..1 progress of the whole run)
Progress = Callable[[str, float], None]

_BLOCK = (os.urandom(1 << 16) + bytes(1 << 16)) * 8  # 1 MiB

GPU_TEXT = " ".join(
    f"Block {i}: the card warms up as load climbs from idle to full, then settles." for i in range(48)
)
GEN_TOKENS = 128


@dataclass
class Measurements:
    cpu_single: float = 0.0  # MiB/s compressed, one thread
    cpu_multi: float = 0.0  # MiB/s compressed, all threads
    ram_gbps: float = 0.0  # GB/s copy (read + write)
    ai_tg: float = 0.0  # tokens/s generated
    ai_pp: float = 0.0  # tokens/s prompt read
    params_b: float = 0.0  # model size the AI numbers were measured with
    model: str = ""
    device: str = ""
    gpu_note: str = ""  # why the GPU part is missing, if it is
    # PC Score v2: how fast the newer apps are on this rig. Shown on the card, not part of the total,
    # so totals stay comparable with every earlier run and with the leaderboard.
    video_fps: float = 0.0  # 640 x 360 frames upscaled to twice the size, per second
    image_seconds: float = 0.0  # the last 1024 px picture painted on this PC
    transcribe_x: float = 0.0  # the last transcript: how many times faster than the recording

    @property
    def has_gpu(self) -> bool:
        return self.ai_tg > 0 and self.ai_pp > 0 and self.params_b > 0

    def to_dict(self) -> dict:
        return asdict(self)


def _compress_for(seconds: float) -> int:
    n, end = 0, time.perf_counter() + seconds
    while time.perf_counter() < end:
        zlib.compress(_BLOCK, 6)
        n += 1
    return n


def cpu_single(seconds: float = 4.0) -> float:
    start = time.perf_counter()
    n = _compress_for(seconds)
    return n / (time.perf_counter() - start)


def cpu_multi(seconds: float = 4.0, threads: int | None = None) -> float:
    threads = threads or os.cpu_count() or 1
    counts = [0] * threads

    def run(i: int) -> None:
        counts[i] = _compress_for(seconds)

    workers = [threading.Thread(target=run, args=(i,), daemon=True) for i in range(threads)]
    start = time.perf_counter()
    for w in workers:
        w.start()
    for w in workers:
        w.join()
    return sum(counts) / (time.perf_counter() - start)


def ram_bandwidth(seconds: float = 3.0, mib: int = 256) -> float:
    # Contents don't matter to a memcpy; two buffers = 2 x mib of RAM at peak.
    a, b = bytearray(mib << 20), bytearray(mib << 20)
    a[: 1 << 20] = os.urandom(1 << 20)
    b[:] = a  # touch every page once before timing
    n, start = 0, time.perf_counter()
    while time.perf_counter() - start < seconds:
        b[:] = a
        n += 1
    elapsed = time.perf_counter() - start
    return n * mib * 2 / 1024 / elapsed


def _post(url: str, body: dict) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.load(r)


def gpu_ai(base_url: str, runs: int = 3) -> tuple[float, float]:
    """(prompt tokens/s, generated tokens/s), best of ``runs``."""
    url = base_url + "/completion"
    # Warm-up with the real workload: the first long prompt runs on a cold GPU clock.
    _post(url, {"prompt": GPU_TEXT, "n_predict": 8, "cache_prompt": False, "temperature": 0})
    pp, tg = [], []
    for _ in range(runs):
        t = _post(url, {"prompt": GPU_TEXT, "n_predict": 1, "cache_prompt": False, "temperature": 0})["timings"]
        pp.append(float(t["prompt_per_second"]))
        t = _post(url, {"prompt": "Count upward from one:", "n_predict": GEN_TOKENS, "ignore_eos": True,
                        "cache_prompt": False, "temperature": 0, "seed": 1})["timings"]
        tg.append(float(t["predicted_per_second"]))
    return max(pp), max(tg)


VIDEO_FRAMES = 48


def gpu_video(exe, frames: int = VIDEO_FRAMES) -> float:
    """Frames per second for upscaling small synthetic frames to twice their size (Real-ESRGAN,
    through Vulkan). Includes loading the model once, as a real video does."""
    import subprocess
    import tempfile
    from pathlib import Path

    from PIL import Image, ImageDraw
    with tempfile.TemporaryDirectory(prefix="maxio-score-") as tmp:
        small, large = Path(tmp) / "in", Path(tmp) / "out"
        small.mkdir()
        large.mkdir()
        for i in range(frames):  # moving bars and text: edges to sharpen, the same on every PC
            frame = Image.new("RGB", (640, 360), (18, 24, 36))
            draw = ImageDraw.Draw(frame)
            for bar in range(12):
                x = (bar * 60 + i * 7) % 700 - 30
                draw.rectangle((x, 40 + bar * 22, x + 34, 56 + bar * 22), fill=(226 - bar * 12, 68 + bar * 9, 92))
            draw.text((24, 320), f"maxio frame {i:03d}", fill=(230, 235, 242))
            frame.save(small / f"{i:04d}.jpg", quality=92)
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        started = time.perf_counter()
        r = subprocess.run([str(exe), "-i", str(small), "-o", str(large), "-n", "realesr-animevideov3", "-s", "2",
                            "-f", "jpg"], cwd=Path(exe).parent, capture_output=True, timeout=180, creationflags=flags)
        elapsed = time.perf_counter() - started
        done = sum(1 for _ in large.iterdir())
    if r.returncode != 0 or done < frames:
        raise RuntimeError("the upscale engine did not finish")
    return frames / elapsed


def from_use(m: Measurements) -> None:
    """Speeds the user already got in real use: the last picture and the last transcript."""
    try:
        from ..studio import images, speech
        pictures = [p for p in images.recent(6) if p.get("seconds") and p.get("width") == 1024]
        if pictures:
            m.image_seconds = float(pictures[0]["seconds"])
        last = speech.recent(1)
        t = speech.load(last[0]["id"]) if last else None
        if t is not None and t.seconds > 0 and t.audio_seconds >= 30:
            m.transcribe_x = round(t.audio_seconds / t.seconds, 1)
    except Exception:
        pass  # these are extras: never fail a score run over them


def run_all(progress: Progress | None = None, borrow_gpu=None) -> Measurements:
    """The full ~60 s run. ``borrow_gpu`` is a context manager yielding a running
    LlamaServer or None (see AiService.borrow)."""
    say = progress or (lambda *_: None)
    m = Measurements()

    # Best of three short samples: background work (antivirus scans, browser tabs)
    # can only slow a sample down, so the best one is the truest and the most repeatable.
    say("Processor, one core", 0.02)
    m.cpu_single = max(cpu_single(3.0) for _ in range(3))
    say("Processor, all cores", 0.18)
    m.cpu_multi = max(cpu_multi(4.0) for _ in range(3))
    say("Memory", 0.42)
    m.ram_gbps = max(ram_bandwidth(2.0) for _ in range(3))

    if borrow_gpu is None:
        m.gpu_note = "GPU test skipped"
        say("Done", 1.0)
        return m

    say("Graphics card: loading the AI model", 0.55)
    with borrow_gpu() as server:
        if server is None:
            m.gpu_note = "Set up Private AI first to test the graphics card"
        else:
            say("Graphics card: AI speed", 0.70)
            try:
                m.ai_pp, m.ai_tg = gpu_ai(server.url)
                m.params_b, m.model = server.model.params_b, server.model.label
                m.device = server.device or ""
            except Exception as exc:  # report, don't crash the whole run
                m.gpu_note = f"GPU test failed: {exc}"
    try:  # only if the upscale engine is already on this PC: a score run never downloads anything
        from ..studio import upscale
        exe = upscale.engine_exe()
        if exe is not None:
            say("Graphics card: video upscaling", 0.90)
            m.video_fps = round(gpu_video(exe), 1)
    except Exception:
        m.video_fps = 0.0
    from_use(m)
    say("Done", 1.0)
    return m
