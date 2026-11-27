"""Keep every score run locally, so reruns can be compared. Never uploaded."""

from __future__ import annotations

import json
from datetime import datetime

from ..ai.download import data_dir
from ..hardware import Rig
from .bench import Measurements
from .scoring import SCORE_VERSION, Score

MAX_KEPT = 50


def _path():
    return data_dir() / "scores.json"


def load_all() -> list[dict]:
    try:
        return json.loads(_path().read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def save(rig: Rig, m: Measurements, s: Score) -> dict:
    now = datetime.now().astimezone()
    gpu = rig.main_gpu
    entry = {
        "version": SCORE_VERSION,
        "id": now.strftime("%Y%m%d-%H%M%S"),
        "at": now.isoformat(timespec="seconds"),
        "score": s.total,
        "partial": s.partial,
        "parts": s.parts,
        "measurements": m.to_dict(),
        "rig": {
            "gpu": gpu.name if gpu else "No graphics card",
            "vram_gb": round(gpu.vram_gb) if gpu else 0,
            "cpu": rig.cpu_name,
            "cores": rig.cpu_cores,
            "threads": rig.cpu_threads,
            "ram_gb": round(rig.ram_gb),
        },
    }
    runs = (load_all() + [entry])[-MAX_KEPT:]
    _path().write_text(json.dumps(runs, indent=2), encoding="utf-8")
    return entry


def get(run_id: str) -> dict | None:
    return next((r for r in load_all() if r.get("id") == run_id), None)


def latest() -> dict | None:
    runs = load_all()
    return runs[-1] if runs else None
