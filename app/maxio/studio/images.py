"""Make images on this PC with stable-diffusion.cpp (Vulkan: AMD, NVIDIA and Intel cards).

The model is SDXL Lightning, which needs only 4 steps. Its image network is loaded with 8-bit
weights so it fits an 8 GB card next to Windows: a 1024 x 1024 picture takes about 20 seconds
on an RX 6650 XT. Engine and model files are pinned by SHA-256. The chat model must not be
in VRAM at the same time; the caller frees it first (see state.ImageRun).
"""

from __future__ import annotations

import json
import random
import re
import shutil
import subprocess
import sys
import time
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Callable

from ..ai.catalog import Download
from ..ai.download import data_dir, fetch
from ..ai.winjob import bind_to_this_process

ENGINE_VERSION = "master-1151-d68f288"
ENGINE = Download(
    name="stable-diffusion.cpp (Vulkan)",
    url=("https://github.com/leejet/stable-diffusion.cpp/releases/download/"
         f"{ENGINE_VERSION}/sd-master-d68f288-bin-win-vulkan-x64.zip"),
    sha256="84a685fdef0a480813783d3145fa8dc193efc9a280d54471597d31aa02db31aa",
    size=31_000_000,
)
MODEL_LABEL = "SDXL Lightning"
MODEL = Download(  # ByteDance, OpenRAIL++-M licence
    name="sdxl_lightning_4step.safetensors",
    url="https://huggingface.co/ByteDance/SDXL-Lightning/resolve/main/sdxl_lightning_4step.safetensors",
    sha256="e0d996ee0013e79d9d3561f50fcafb9a17e3ff07b780358e3b66d67932c4d490",
    size=6_938_040_682,
)
VAE = Download(  # the SDXL image decoder that does not break in half precision (MIT licence)
    name="sdxl_vae.safetensors",
    url="https://huggingface.co/madebyollin/sdxl-vae-fp16-fix/resolve/main/sdxl_vae.safetensors",
    sha256="235745af8d86bf4a4c1b5b4f529868b37019a10f7c0b2e79ad0abca3a22bc6e1",
    size=334_641_162,
)
DOWNLOAD_BYTES = ENGINE.size + MODEL.size + VAE.size

SIZES = {"square": (1024, 1024), "wide": (1216, 832), "tall": (832, 1216)}
SIZE_LABELS = {"square": "Square", "wide": "Wide", "tall": "Tall"}
MAX_PROMPT = 600
Status = Callable[[str, int, int], None]  # (what, bytes done, bytes total)


class ImageError(RuntimeError):
    pass


# ---- engine and model -----------------------------------------------------------------------

def _engine_dir() -> Path:
    return data_dir() / "engines" / f"sd-{ENGINE_VERSION}"


def engine_exe() -> Path | None:
    folder = _engine_dir()
    return next(folder.rglob("sd-cli.exe"), None) if folder.exists() else None


def _ok(item: Download) -> bool:
    marker = data_dir() / "models" / (item.name + ".ok")
    return marker.exists() and marker.read_text().strip() == item.sha256


def installed() -> bool:
    return engine_exe() is not None and _ok(MODEL) and _ok(VAE)


def ensure(status: Status | None = None) -> tuple[Path, Path, Path]:
    """Download (once) engine, model and decoder. Returns (sd-cli.exe, model, vae)."""
    def report(what: str):
        return (lambda d, t: status(what, d, t)) if status else None

    exe = engine_exe()
    if exe is None:
        root = data_dir() / "engines"
        archive = fetch(ENGINE, root / f"sd-{ENGINE_VERSION}-vulkan-x64.zip", report("the image engine"))
        tmp = _engine_dir().with_name(_engine_dir().name + ".tmp")
        shutil.rmtree(tmp, ignore_errors=True)
        with zipfile.ZipFile(archive) as z:
            z.extractall(tmp)  # zipfile strips absolute paths and ".." parts
        tmp.replace(_engine_dir())
        exe = engine_exe()
        if exe is None:
            raise ImageError("sd-cli.exe is missing from the downloaded engine")
    models = data_dir() / "models"
    vae = fetch(VAE, models / VAE.name, report("the image decoder"))
    model = fetch(MODEL, models / MODEL.name, report("the image model"))
    return exe, model, vae


# ---- generating -----------------------------------------------------------------------------

def clean_prompt(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()[:MAX_PROMPT]


def command(exe: Path, model: Path, vae: Path, prompt: str, negative: str, width: int, height: int,
            seed: int, out: Path) -> list[str]:
    """SDXL Lightning's recipe: 4 Euler steps on the SGM-uniform schedule, no guidance."""
    cmd = [str(exe), "-m", str(model), "--vae", str(vae),
           "--type", "q8_0",  # 8-bit weights: the image network drops from 4.9 to 2.9 GB of VRAM
           "--vae-tiling",  # decode in tiles, so the last step fits too
           "-p", prompt, "-W", str(width), "-H", str(height), "--steps", "4", "--cfg-scale", "1",
           "--sampling-method", "euler", "--scheduler", "sgm_uniform", "-s", str(seed), "-o", str(out)]
    if negative:
        cmd += ["-n", negative]
    return cmd


def friendly_error(log_tail: str) -> str:
    low = log_tail.lower()
    if "memory available" in low or "capacity exceeded" in low or "out of memory" in low:
        return ("The graphics card ran out of memory. Close other programs that use the GPU (games, "
                "browsers with video) and try again.")
    errors = [ln for ln in log_tail.splitlines() if "[E]" in ln]
    reason = errors[-1].split("[E]")[-1].split(" --- ")[0].strip() if errors else "unknown error"
    return "The image engine stopped: " + reason


def generate(prompt: str, size: str = "square", seed: int | None = None, negative: str = "",
             status: Status | None = None, holder: dict | None = None) -> dict:
    """Make one picture and save it to the gallery. Returns its entry (see ``recent``)."""
    prompt, negative = clean_prompt(prompt), clean_prompt(negative)
    if not prompt:
        raise ImageError("Describe the picture first")
    width, height = SIZES.get(size, SIZES["square"])
    seed = random.randrange(1, 2**31) if seed is None else int(seed)
    exe, model, vae = ensure(status)
    now = datetime.now().astimezone()
    iid = now.strftime("%Y%m%d-%H%M%S")
    out = _dir() / f"{iid}.png"
    started = time.monotonic()
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    proc = subprocess.Popen(command(exe, model, vae, prompt, negative, width, height, seed, out),
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=exe.parent, creationflags=flags)
    bind_to_this_process(proc)  # stops with maxio, even on a crash
    if holder is not None:
        holder["proc"] = proc
    log = proc.communicate()[0].decode("utf-8", "replace")
    if holder is not None:
        holder["proc"] = None
        if holder.get("stopped"):
            out.unlink(missing_ok=True)
            raise ImageError("Stopped")
    if proc.returncode != 0 or not out.exists():
        raise ImageError(friendly_error(log[-3000:]))
    entry = {"id": iid, "at": now.isoformat(timespec="seconds"), "prompt": prompt, "width": width,
             "height": height, "seed": seed, "seconds": round(time.monotonic() - started, 1), "model": MODEL_LABEL}
    (_dir() / f"{iid}.json").write_text(json.dumps(entry, indent=2), encoding="utf-8")
    return entry


# ---- gallery --------------------------------------------------------------------------------

_ID = re.compile(r"\d{8}-\d{6}")


def _dir() -> Path:
    d = data_dir() / "images"
    d.mkdir(parents=True, exist_ok=True)
    return d


def path_of(iid: str) -> Path | None:
    if not _ID.fullmatch(iid or ""):
        return None
    p = _dir() / f"{iid}.png"
    return p if p.exists() else None


def recent(limit: int = 12) -> list[dict]:
    out = []
    for path in sorted(_dir().glob("*.json"), reverse=True)[:limit]:
        try:
            out.append(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            continue
    return out


def delete(iid: str) -> None:
    if _ID.fullmatch(iid or ""):
        for ext in (".png", ".json"):
            (_dir() / f"{iid}{ext}").unlink(missing_ok=True)
