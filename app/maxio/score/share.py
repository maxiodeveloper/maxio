"""Share a PC Score with the public leaderboard, only when the user presses the button.

What is sent is exactly `payload()`: the score and its parts, the formula and app version,
the names of the graphics card and processor, memory sizes, and a display name if the user
typed one. No account, no identifier of the PC, nothing else. Everything in the app works
without ever sharing.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

from .. import __version__

# The public leaderboard (server/leaderboard). MAXIO_LEADERBOARD points a test build at another one.
LEADERBOARD_URL = "https://maxio.services/board"
NAME_OK = re.compile(r"[A-Za-z0-9][A-Za-z0-9 _.\-]{0,23}")
_NOT_HARDWARE = re.compile(r"[^A-Za-z0-9 ()@+,.\-/_]")


class ShareError(RuntimeError):
    pass


def base_url() -> str:
    return (os.environ.get("MAXIO_LEADERBOARD") or LEADERBOARD_URL).rstrip("/")


def enabled() -> bool:
    return base_url().startswith(("https://", "http://127.0.0.1:"))


def _hardware(name: str) -> str:
    return _NOT_HARDWARE.sub("", name or "").strip()[:80] or "Unknown"


def payload(run: dict, name: str = "") -> dict:
    """The complete message for one saved score run (see score/store.py)."""
    rig, parts = run["rig"], run.get("parts") or {}
    return {
        "name": name.strip(), "score": int(run["score"]), "formula": int(run.get("version", 1)),
        "app": __version__, "partial": bool(run.get("partial")),
        "gpu": _hardware(rig["gpu"]), "vram_gb": int(rig["vram_gb"]),
        "cpu": _hardware(rig["cpu"]), "ram_gb": int(rig["ram_gb"]),
        "parts": {k: int(parts.get(k) or 0) for k in ("gpu_ai", "cpu", "memory")},
    }


def _call(path: str, body: dict | None = None) -> dict:
    if not enabled():
        raise ShareError("The leaderboard is not open yet")
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base_url() + path, data=data, headers={
        "Content-Type": "application/json", "User-Agent": f"maxio/{__version__}"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read(200_000).decode("utf-8"))
    except urllib.error.HTTPError as exc:
        try:
            reason = json.loads(exc.read(4000).decode("utf-8")).get("error", "")
        except (ValueError, OSError):
            reason = ""
        raise ShareError(reason or f"The leaderboard answered with error {exc.code}") from exc
    except (OSError, ValueError) as exc:
        raise ShareError("Could not reach the leaderboard. Check the internet connection and try again.") from exc


def share(run: dict, name: str = "") -> dict:
    """Send one score. Returns e.g. {'rank_this_week': 3, 'rigs_this_week': 41}."""
    if run.get("partial"):
        raise ShareError("This score skipped a test, so it can't be listed. Run PC Score again.")
    if name.strip() and not NAME_OK.fullmatch(name.strip()):
        raise ShareError("Use letters, numbers, spaces and . _ - for the name, up to 24 characters.")
    return _call("/api/scores", payload(run, name))


def top(days: int = 7, limit: int = 10) -> list[dict]:
    return _call(f"/api/top?days={int(days)}&limit={int(limit)}").get("rigs", [])
