"""Turn measurements into PC Score, and work out which maxio apps a rig can run.

Score v1 = 1000 x weighted geometric mean of (measurement / reference).
1000 is a sensible mid-range gaming PC from 2022-23; the references below are
fixed for v1 and must never change silently. A new formula gets a new version,
and the card prints the version, so posted scores stay comparable.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .bench import Measurements

SCORE_VERSION = 1

# What a 1000-point rig measures. AI speeds are tokens/s x billions of params,
# so a small card running the 4B model is not scored as if it were "faster".
REFERENCE = {
    "ai_tg": 200.0,   # e.g. 25 tok/s on an 8B model
    "ai_pp": 1500.0,  # e.g. ~180 tok/s prompt reading on an 8B model
    "cpu_multi": 300.0,
    "cpu_single": 50.0,
    "ram": 15.0,
}
WEIGHTS = {"ai_tg": 0.35, "ai_pp": 0.25, "cpu_multi": 0.15, "cpu_single": 0.10, "ram": 0.15}
PARTS = {  # how the card groups them
    "gpu_ai": ("ai_tg", "ai_pp"),
    "cpu": ("cpu_multi", "cpu_single"),
    "memory": ("ram",),
}


def ratios(m: Measurements) -> dict[str, float]:
    r = {
        "cpu_multi": m.cpu_multi / REFERENCE["cpu_multi"],
        "cpu_single": m.cpu_single / REFERENCE["cpu_single"],
        "ram": m.ram_gbps / REFERENCE["ram"],
    }
    if m.has_gpu:
        r["ai_tg"] = m.ai_tg * m.params_b / REFERENCE["ai_tg"]
        r["ai_pp"] = m.ai_pp * m.params_b / REFERENCE["ai_pp"]
    return r


def _geo(r: dict[str, float], keys) -> int | None:
    keys = [k for k in keys if k in r and r[k] > 0]
    if not keys:
        return None
    total = sum(WEIGHTS[k] for k in keys)
    return round(1000 * math.exp(sum(WEIGHTS[k] * math.log(r[k]) for k in keys) / total))


@dataclass
class Score:
    total: int
    parts: dict[str, int | None]
    partial: bool  # True when the GPU part could not run


def score(m: Measurements) -> Score:
    r = ratios(m)
    return Score(
        total=_geo(r, WEIGHTS) or 0,
        parts={name: _geo(r, keys) for name, keys in PARTS.items()},
        partial=not m.has_gpu,
    )


# ---- which maxio apps this rig can run -------------------------------------

@dataclass(frozen=True)
class AppFit:
    name: str
    status: str  # "ready", "qualifies", "limited", "setup"
    note: str


def apps_for(vram_gb: float, m: Measurements) -> list[AppFit]:
    """Only "ready" means it works today. Later apps say whether the rig qualifies."""
    vram = round(vram_gb)
    tg = m.ai_tg
    apps = [AppFit("PC Score", "ready", "Works on every PC")]

    if m.has_gpu:
        apps.append(AppFit("Private AI", "ready", f"{m.model} at {tg:.0f} tokens/s, offline"))
    else:
        apps.append(AppFit("Private AI", "setup", "One-time setup in the Private AI tab"))

    if m.has_gpu and tg >= 15:
        apps.append(AppFit("Trading desk", "ready", "Fast enough for daily briefs and chart reading"))
    elif m.has_gpu:
        apps.append(AppFit("Trading desk", "limited", "Runs, but slowly on this card"))
    else:
        apps.append(AppFit("Trading desk", "setup", "Needs Private AI set up"))

    measured = [f"a 1024 px picture in {m.image_seconds:.0f} s" if m.image_seconds else "",
                f"transcripts {m.transcribe_x:.0f}x faster than real time" if m.transcribe_x else "",
                f"video upscaled at {m.video_fps:.0f} frames/s" if m.video_fps else ""]
    measured = [text for text in measured if text]
    if vram >= 8:
        note = ("Measured here: " + ", ".join(measured)) if measured else "Transcripts, pictures and video upscaling"
        apps.append(AppFit("Creative studio", "ready", note))
    else:
        apps.append(AppFit("Creative studio", "limited", "Transcripts and upscaling work; painting pictures needs 8 GB"))
    apps.append(AppFit("On-chain guard", "ready", "Read-only, runs on any PC"))
    apps.append(AppFit("Earn mode", "qualifies" if vram >= 8 else "limited",
                       "Later. " + ("Enough VRAM for paid GPU jobs" if vram >= 8 else "Too little VRAM for most jobs")))
    return apps
