"""Text on the home screen: greeting, rig line and the label under each app.

Pure functions so they can be tested; the page itself lives in main.py and the
light drawing in assets/home.js.
"""

from __future__ import annotations

import re
from datetime import datetime

from .telemetry import Load

_NAME = re.compile(r"^(?:the )?user'?s name is ([A-Z][\w'-]{0,30}(?: [A-Z][\w'-]{0,30})?)\.?$", re.I)
_VENDOR = re.compile(r"^(AMD Radeon(?:\(TM\))?|NVIDIA GeForce|NVIDIA|Intel(?:\(R\))?(?: Arc(?:\(TM\))?)?)\s+", re.I)


def name_from_memories(facts: list[str]) -> str | None:
    """'User's name is Daniel' (from Private AI's memory) -> 'Daniel'. Newest wins."""
    for fact in reversed(facts):
        m = _NAME.match(fact.strip())
        if m:
            return m.group(1)
    return None


def greeting(now: datetime, name: str | None = None) -> str:
    h = now.hour
    part = "morning" if 5 <= h < 12 else "afternoon" if 12 <= h < 18 else "evening"
    return f"Good {part}, {name}" if name else f"Good {part}"


def short_gpu(name: str) -> str:
    """'AMD Radeon RX 6650 XT' -> 'RX 6650 XT'; 'NVIDIA GeForce RTX 4070' -> 'RTX 4070'."""
    short = _VENDOR.sub("", name.strip())
    return short or name


def rig_line(load: Load | None, vram_total_gb: float) -> str:
    total = f"{round(vram_total_gb)} GB" if vram_total_gb else ""
    if load is None:
        return f"VRAM {total}" if total else ""
    return f"GPU {load.gpu_pct:.0f}% · VRAM {load.vram_used_gb:.1f}/{total}" if total else f"GPU {load.gpu_pct:.0f}%"


def when(at: str, now: datetime) -> str:
    """ISO timestamp of a run -> 'today', 'yesterday', '3 days ago'."""
    try:
        then = datetime.fromisoformat(at)
    except ValueError:
        return ""
    days = (now.astimezone(then.tzinfo).date() - then.date()).days if then.tzinfo else (now.date() - then.date()).days
    return "today" if days <= 0 else "yesterday" if days == 1 else f"{days} days ago"


def score_label(run: dict | None, now: datetime) -> str:
    if not run:
        return "Not measured yet · about 45 s"
    partial = " (partial)" if run.get("partial") else ""
    return f"{run['score']:,}{partial} · measured {when(run.get('at', ''), now)}".rstrip(" ·")


def ai_label(is_installed: bool, model: str, tokens_per_second: float, download_gb: float) -> str:
    if not is_installed:
        return f"Set up · {download_gb:.1f} GB, one time"
    speed = f" · {tokens_per_second:.0f} tok/s" if tokens_per_second else ""
    return f"Ready · {model}{speed}"
