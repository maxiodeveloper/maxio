"""Error reports that stay on this PC until the user decides to share one.

When something crashes, maxio writes what happened (the error, where in maxio's code, the
app version and the kind of hardware) to the reports folder. Nothing is sent. In Settings
the user can read a report exactly as it would be shared, copy it, or open a pre-filled
GitHub issue in their own browser. Reports never include chats, documents, screenshots or
news; folder names that contain the Windows user name are shortened to "~".
"""

from __future__ import annotations

import json
import re
import sys
import threading
import traceback
import urllib.parse
from datetime import datetime
from pathlib import Path

from . import __version__
from .ai.download import data_dir

KEEP = 20
ISSUES = "https://github.com/maxiodeveloper/maxio/issues/new"
_ID = re.compile(r"\d{8}-\d{6}(-\d+)?")
_USER_DIR = re.compile(r"(?i)([A-Z]:[\\/]+Users[\\/]+)[^\\/\s\"']+")


def scrub(text: str) -> str:
    """Remove the user's name from paths: C:\\Users\\<name>\\... becomes C:\\Users\\~\\..."""
    home = str(Path.home())
    for variant in {home, home.replace("\\", "/"), home.replace("\\", "\\\\")}:
        text = text.replace(variant, "~")
    return _USER_DIR.sub(lambda m: m.group(1) + "~", text)


def _dir() -> Path:
    d = data_dir() / "reports"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _rig() -> dict:
    try:
        from .state import RIG
        gpu = RIG.main_gpu
        return {"gpu": gpu.name if gpu else "none", "vram_gb": round(gpu.vram_gb, 1) if gpu else 0,
                "cpu": RIG.cpu_name, "ram_gb": round(RIG.ram_gb), "os": RIG.os_name}
    except Exception:  # a report must never fail because the rig could not be read
        return {}


def record(exc: BaseException, where: str = "") -> dict | None:
    """Save a report for ``exc``. Returns it, or None if even that failed."""
    try:
        now = datetime.now().astimezone()
        rid = now.strftime("%Y%m%d-%H%M%S")
        n = 1
        while (_dir() / f"{rid}.json").exists():
            n += 1
            rid = f"{now.strftime('%Y%m%d-%H%M%S')}-{n}"
        trace = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
        report = {"id": rid, "at": now.isoformat(timespec="seconds"), "version": __version__, "where": where,
                  "error": scrub(f"{type(exc).__name__}: {exc}")[:600], "traceback": scrub(trace)[-6000:],
                  "rig": _rig()}
        (_dir() / f"{rid}.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        for old in sorted(_dir().glob("*.json"), reverse=True)[KEEP:]:
            old.unlink(missing_ok=True)
        return report
    except Exception:
        return None


def recent(limit: int = KEEP) -> list[dict]:
    out = []
    for path in sorted(_dir().glob("*.json"), reverse=True)[:limit]:
        try:
            out.append(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            continue
    return out


def delete(rid: str) -> None:
    if _ID.fullmatch(rid):
        (_dir() / f"{rid}.json").unlink(missing_ok=True)


def as_text(report: dict) -> str:
    """Exactly what leaves the PC if the user shares this report."""
    rig = report.get("rig") or {}
    rig_line = (f"{rig.get('gpu', '?')} ({rig.get('vram_gb', '?')} GB) · {rig.get('cpu', '?')} · "
                f"{rig.get('ram_gb', '?')} GB RAM · {rig.get('os', '?')}") if rig else "unknown"
    return (f"maxio {report.get('version', '?')} · {report.get('at', '')}\n"
            f"Where: {report.get('where') or 'unknown'}\nRig: {rig_line}\n\n"
            f"{report.get('error', '')}\n\n{report.get('traceback', '')}").strip()


def issue_url(report: dict) -> str:
    """A GitHub "new issue" link with the report filled in; the user reviews and submits it."""
    title = f"[{report.get('version', '?')}] {report.get('error', 'Error')}"[:120]
    body = "What I was doing when this happened:\n\n\n---\n```\n" + as_text(report)[-5000:] + "\n```"
    return ISSUES + "?" + urllib.parse.urlencode({"title": title, "body": body})


def install_hooks() -> None:
    """Catch crashes outside the UI (startup, background threads). Pages report through NiceGUI."""
    previous = sys.excepthook

    def on_error(exc_type, exc, tb) -> None:
        if not issubclass(exc_type, KeyboardInterrupt):
            record(exc, "app")
        previous(exc_type, exc, tb)

    def on_thread_error(args: threading.ExceptHookArgs) -> None:
        if args.exc_value is not None and not isinstance(args.exc_value, SystemExit):
            record(args.exc_value, f"thread {args.thread.name if args.thread else ''}".strip())

    sys.excepthook = on_error
    threading.excepthook = on_thread_error
