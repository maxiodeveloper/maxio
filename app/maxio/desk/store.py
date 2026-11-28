"""Where briefs and desk settings live (maxio's data folder), and the 06:30 task.

The scheduled task is created only when the user switches it on in the app.
"""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import date
from pathlib import Path

from ..ai.download import data_dir
from ..runtime import self_command
from .coins import COINS, DEFAULT, MAX_COINS

TASK_NAME = "maxio morning brief"
TASK_TIME = "06:30"


def _briefs() -> Path:
    d = data_dir() / "briefs"
    d.mkdir(parents=True, exist_ok=True)
    return d


def save(brief: dict) -> Path:
    path = _briefs() / f"{brief['date']}.json"
    path.write_text(json.dumps(brief, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def get(day: str) -> dict | None:
    try:
        return json.loads((_briefs() / f"{day}.json").read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def latest() -> dict | None:
    files = sorted(_briefs().glob("????-??-??.json"))
    return get(files[-1].stem) if files else None


def _seen() -> Path:
    return data_dir() / "brief-seen.txt"


def unread() -> str:
    """The date of the newest brief if nobody has looked at it yet, else ''."""
    files = sorted(_briefs().glob("????-??-??.json"))
    if not files:
        return ""
    try:
        seen = _seen().read_text(encoding="utf-8").strip()
    except OSError:
        seen = ""
    return files[-1].stem if files[-1].stem > seen else ""


def mark_seen() -> None:
    day = unread()
    if day:
        _seen().write_text(day, encoding="utf-8")


def has_today(today: date) -> bool:
    return (_briefs() / f"{today.isoformat()}.json").exists()


def coins() -> list[str]:
    try:
        chosen = json.loads((data_dir() / "desk.json").read_text(encoding="utf-8")).get("coins", [])
    except (FileNotFoundError, json.JSONDecodeError):
        chosen = []
    chosen = [c for c in chosen if c in COINS][:MAX_COINS]
    return chosen or list(DEFAULT)


def set_coins(symbols: list[str]) -> list[str]:
    chosen = [s for s in dict.fromkeys(symbols) if s in COINS][:MAX_COINS] or list(DEFAULT)
    (data_dir() / "desk.json").write_text(json.dumps({"coins": chosen}), encoding="utf-8")
    return chosen


# ---- Windows scheduled task -----------------------------------------------------

def _schtasks(*args: str) -> subprocess.CompletedProcess:
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    return subprocess.run(["schtasks", *args], capture_output=True, text=True, creationflags=flags)


def task_enabled() -> bool:
    if sys.platform != "win32":
        return False
    return _schtasks("/Query", "/TN", TASK_NAME).returncode == 0


def enable_task() -> str:
    """Make the brief every morning at 06:30, even when the window is closed. Returns '' or an error."""
    if sys.platform != "win32":
        return "Only available on Windows"
    command = subprocess.list2cmdline(self_command("--brief"))
    r = _schtasks("/Create", "/F", "/SC", "DAILY", "/ST", TASK_TIME, "/TN", TASK_NAME, "/TR", command)
    return "" if r.returncode == 0 else (r.stderr or r.stdout).strip()


def disable_task() -> str:
    if sys.platform != "win32":
        return ""
    r = _schtasks("/Delete", "/F", "/TN", TASK_NAME)
    return "" if r.returncode == 0 else (r.stderr or r.stdout).strip()
