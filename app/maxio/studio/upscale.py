"""Creative studio: make a video or a picture sharper and larger, on the graphics card.

The engine is Real-ESRGAN (ncnn build), which runs on AMD, NVIDIA and Intel cards through
Vulkan. A video is cut into frames with FFmpeg, every frame is upscaled twice as large with the
fast video model (about 20 frames a second for 640 px wide footage on an RX 6650 XT), and the
frames are joined again with the original sound. A picture uses the slower, more careful
photo model at four times the size. The video model was trained on animation: it sharpens
edges and smooths textures, which suits screen recordings and cartoons more than faces.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from pathlib import Path
from typing import Callable

from ..ai.catalog import Download
from ..ai.download import data_dir, fetch
from ..ai.winjob import bind_to_this_process

ENGINE_VERSION = "20220424"
ENGINE = Download(
    name="Real-ESRGAN 0.2.5",
    url="https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/"
        "realesrgan-ncnn-vulkan-20220424-windows.zip",
    sha256="abc02804e17982a3be33675e4d471e91ea374e65b70167abc09e31acb412802d",
    size=45474481,
)
VIDEOS = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v"}
PICTURES = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
VIDEO_MODEL, VIDEO_SCALE = "realesr-animevideov3", 2
PICTURE_MODEL, PICTURE_SCALE = "realesrgan-x4plus", 4
MAX_FRAMES = 18000  # ten minutes at 30 frames a second
MAX_OUT_PIXELS = 3840 * 2160  # nothing larger than 4K comes out
MAX_PICTURE_SIDE = 2048  # a picture larger than this is already big enough
Status = Callable[[str, float], None]  # (what is happening, 0..1)


class UpscaleError(RuntimeError):
    """Shown to the user as it is."""


def _engine_dir() -> Path:
    return data_dir() / "engines" / f"realesrgan-{ENGINE_VERSION}"


def engine_exe() -> Path | None:
    folder = _engine_dir()
    return next(folder.rglob("realesrgan-ncnn-vulkan.exe"), None) if folder.exists() else None


def ensure(status: Status | None = None) -> Path:
    """Download (once) the engine with its models. Returns realesrgan-ncnn-vulkan.exe."""
    exe = engine_exe()
    if exe is None:
        root = data_dir() / "engines"
        archive = fetch(ENGINE, root / f"realesrgan-{ENGINE_VERSION}-windows.zip",
                        (lambda d, t: status("Downloading the upscale engine", d / t if t else 0)) if status else None)
        tmp = _engine_dir().with_name(_engine_dir().name + ".tmp")
        shutil.rmtree(tmp, ignore_errors=True)
        with zipfile.ZipFile(archive) as z:
            z.extractall(tmp)  # zipfile strips absolute paths and ".." parts
        tmp.replace(_engine_dir())
        exe = engine_exe()
        if exe is None:
            raise UpscaleError("The upscale engine is missing from its download")
    return exe


def kind_of(name: str) -> str:
    """video, picture, or an empty string for a file this cannot upscale."""
    ext = Path(name).suffix.lower()
    return "video" if ext in VIDEOS else "picture" if ext in PICTURES else ""


def output_path(src: Path, scale: int) -> Path:
    """Next to the original, never over it: clip.mp4 -> clip-maxio-2x.mp4 (then -2, -3 ...)."""
    ext = ".mp4" if kind_of(src.name) == "video" else ".png"
    base = src.with_name(f"{src.stem}-maxio-{scale}x")
    out, n = base.with_suffix(ext), 1
    while out.exists():
        n += 1
        out = base.with_name(f"{base.name}-{n}").with_suffix(ext)
    return out


def _quiet() -> int:
    return subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0


def _run(cmd: list[str], holder: dict | None, cwd: Path | None = None) -> subprocess.Popen:
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=cwd, creationflags=_quiet())
    bind_to_this_process(proc)  # stops with maxio, even on a crash
    if holder is not None:
        holder["proc"] = proc
    return proc


def probe(src: Path) -> dict:
    """{"width", "height", "fps", "frames", "audio"} of a video, read with ffprobe."""
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise UpscaleError("Upscaling a video needs FFmpeg on this PC (winget install Gyan.FFmpeg).")
    r = subprocess.run([ffprobe, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(src)],
                       capture_output=True, text=True, creationflags=_quiet())
    try:
        info = json.loads(r.stdout or "{}")
        video = next(s for s in info["streams"] if s.get("codec_type") == "video")
        num, _, den = str(video.get("avg_frame_rate") or video["r_frame_rate"]).partition("/")
        fps = float(num) / float(den or 1)
        seconds = float(video.get("duration") or info["format"]["duration"])
        return {"width": int(video["width"]), "height": int(video["height"]), "fps": fps,
                "frames": int(video.get("nb_frames") or round(seconds * fps)),
                "audio": any(s.get("codec_type") == "audio" for s in info["streams"])}
    except (KeyError, StopIteration, ValueError, ZeroDivisionError) as exc:
        raise UpscaleError("FFmpeg could not read this video.") from exc


def check_video(info: dict, scale: int = VIDEO_SCALE) -> None:
    if info["frames"] > MAX_FRAMES:
        raise UpscaleError("That video is longer than ten minutes. Cut the part you need first.")
    if info["width"] * scale * info["height"] * scale > MAX_OUT_PIXELS:
        raise UpscaleError(f"That video is already {info['width']} by {info['height']}: twice that is beyond 4K.")


def _wait(proc: subprocess.Popen, holder: dict | None, tick: Callable[[], None] = lambda: None) -> None:
    """Wait for a step, reporting progress and honouring Stop."""
    while proc.poll() is None:
        if holder is not None and holder.get("stopped"):
            proc.terminate()
            raise UpscaleError("Stopped.")
        tick()
        time.sleep(0.4)
    if holder is not None and holder.get("stopped"):
        raise UpscaleError("Stopped.")


def _count(folder: Path) -> int:
    try:
        return sum(1 for _ in folder.iterdir())
    except OSError:
        return 0


def time_left(done: int, frames: int, elapsed: float) -> str:
    """", about 3 min left", once enough frames are done to tell; nothing before that."""
    if done <= 30 or elapsed <= 0:
        return ""
    seconds = (frames - done) * elapsed / done
    return f", about {seconds / 60:.0f} min left" if seconds >= 90 else ", under a minute left"


def picture(src: Path, status: Status = lambda text, part: None, holder: dict | None = None) -> Path:
    """A picture four times as large. Returns the new file, saved next to the original."""
    from PIL import Image, UnidentifiedImageError
    exe = ensure(status)
    try:
        image = Image.open(src)
        image.load()
    except (UnidentifiedImageError, OSError) as exc:
        raise UpscaleError("That file is not a picture maxio can read.") from exc
    if max(image.size) > MAX_PICTURE_SIDE:
        raise UpscaleError(f"That picture is already {image.width} by {image.height}, large enough as it is.")
    out = output_path(src, PICTURE_SCALE)
    with tempfile.TemporaryDirectory(prefix="maxio-upscale-") as tmp:
        plain = Path(tmp) / "in.png"
        image.convert("RGB").save(plain)
        status("Sharpening the picture", 0.3)
        proc = _run([str(exe), "-i", str(plain), "-o", str(out), "-n", PICTURE_MODEL, "-s", str(PICTURE_SCALE)],
                    holder, exe.parent)
        _wait(proc, holder)
    if proc.returncode != 0 or not out.exists():
        raise UpscaleError("The graphics card could not upscale this picture (it may be out of memory).")
    return out


def video(src: Path, status: Status = lambda text, part: None, holder: dict | None = None) -> Path:
    """A video twice as large, with its sound. Returns the new file, saved next to the original."""
    exe = ensure(status)
    ffmpeg = shutil.which("ffmpeg")
    info = probe(src)  # also says so when FFmpeg is missing
    check_video(info)
    frames = max(info["frames"], 1)
    out = output_path(src, VIDEO_SCALE)
    work_root = data_dir() / "tmp"
    work_root.mkdir(parents=True, exist_ok=True)
    need = frames * info["width"] * info["height"] * (1 + VIDEO_SCALE ** 2) * 0.4  # JPEG frames, in and out
    if shutil.disk_usage(work_root).free < need * 1.3:
        raise UpscaleError(f"This needs about {need * 1.3 / 1e9:.1f} GB of free disk space while it works.")
    with tempfile.TemporaryDirectory(prefix="upscale-", dir=work_root) as tmp:
        small, large = Path(tmp) / "in", Path(tmp) / "out"
        small.mkdir()
        large.mkdir()
        status("Cutting the video into frames", 0.0)
        proc = _run([ffmpeg, "-y", "-v", "error", "-i", str(src), "-qscale:v", "2", str(small / "%08d.jpg")], holder)
        _wait(proc, holder, lambda: status("Cutting the video into frames", 0.12 * min(_count(small) / frames, 1)))
        frames = _count(small)
        if proc.returncode != 0 or not frames:
            raise UpscaleError("FFmpeg could not read this video.")
        started = time.monotonic()

        def upscaling() -> None:
            done = _count(large)
            status(f"Sharpening frame {done} of {frames}{time_left(done, frames, time.monotonic() - started)}",
                   0.12 + 0.78 * done / frames)

        proc = _run([str(exe), "-i", str(small), "-o", str(large), "-n", VIDEO_MODEL, "-s", str(VIDEO_SCALE),
                     "-f", "jpg"], holder, exe.parent)
        _wait(proc, holder, upscaling)
        if proc.returncode != 0 or _count(large) < frames:
            raise UpscaleError("The graphics card could not finish this video (it may be out of memory).")
        status("Putting the video back together", 0.92)
        proc = _run([ffmpeg, "-y", "-v", "error", "-framerate", f"{info['fps']:.6f}", "-i", str(large / "%08d.jpg"),
                     "-i", str(src), "-map", "0:v", "-map", "1:a?", "-c:v", "libx264", "-crf", "17", "-preset", "medium",
                     "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart",
                     str(out)], holder)
        _wait(proc, holder)
        if proc.returncode != 0 or not out.exists():
            raise UpscaleError("FFmpeg could not write the new video.")
    return out
