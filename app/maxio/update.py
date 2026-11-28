"""Find, download and start a newer maxio installer.

The check downloads one small public file (release/latest.json in the maxio repository)
and compares version numbers. Nothing about the user or the PC is sent: it is a plain GET
with no parameters, at most once a day, and it can be switched off in Settings. The
installer itself must match the SHA-256 in that file and come from the maxio releases page.
"""

from __future__ import annotations

import json
import re
import subprocess
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable

from . import __version__
from .ai.catalog import Download
from .ai.download import USER_AGENT, Progress, data_dir, fetch

MANIFEST_URL = "https://raw.githubusercontent.com/maxiodeveloper/maxio/main/release/latest.json"
RELEASES = "https://github.com/maxiodeveloper/maxio/releases/download/"  # installers may only come from here
CHECK_EVERY = timedelta(hours=24)


@dataclass(frozen=True)
class Release:
    version: str
    url: str
    sha256: str
    size: int = 0
    notes: str = ""
    changes: tuple[str, ...] = ()  # the change log, one plain sentence per change


def parse_version(text: str) -> tuple[int, ...]:
    """'0.7.1' -> (0, 7, 1). Anything after the numbers ('-alpha') is ignored."""
    m = re.match(r"\s*v?(\d+(?:\.\d+)*)", text or "")
    if not m:
        raise ValueError(f"not a version: {text!r}")
    return tuple(int(p) for p in m.group(1).split("."))


def newer(candidate: str, current: str = __version__) -> bool:
    a, b = parse_version(candidate), parse_version(current)
    n = max(len(a), len(b))
    return a + (0,) * (n - len(a)) > b + (0,) * (n - len(b))


def parse_manifest(text: str) -> Release | None:
    """The release described by latest.json, or None if it is incomplete or points elsewhere."""
    try:
        data = json.loads(text)
        version, url, sha = str(data["version"]), str(data["url"]), str(data["sha256"]).lower()
        parse_version(version)
    except (ValueError, KeyError, TypeError):
        return None
    if not url.startswith(RELEASES) or not url.endswith(".exe") or not re.fullmatch(r"[0-9a-f]{64}", sha):
        return None
    listed = data.get("changes")
    changes = tuple(str(c)[:400] for c in listed[:12]) if isinstance(listed, list) else ()
    return Release(version, url, sha, int(data.get("size") or 0), str(data.get("notes") or "")[:600], changes)


def check(current: str = __version__,
          opener: Callable[..., object] = urllib.request.urlopen) -> Release | None:
    """The newer release, or None when this version is current. Raises OSError without a network."""
    req = urllib.request.Request(MANIFEST_URL, headers={"User-Agent": USER_AGENT})
    with opener(req, timeout=10) as resp:  # type: ignore[attr-defined]
        release = parse_manifest(resp.read(65536).decode("utf-8", "replace"))
    return release if release and newer(release.version, current) else None


def due(last_check: str, now: datetime) -> bool:
    try:
        return now - datetime.fromisoformat(last_check) >= CHECK_EVERY
    except (ValueError, TypeError):
        return True


def installer_path(release: Release) -> Path:
    return data_dir() / "updates" / f"maxio-setup-{release.version}.exe"


def download(release: Release, progress: Progress | None = None) -> Path:
    """Resumable and checksum-verified, like the model downloads."""
    item = Download(f"maxio {release.version}", release.url, release.sha256, release.size)
    return fetch(item, installer_path(release), progress)


def launch_installer(path: Path) -> None:
    """Start the installer without questions; it closes with maxio reopened in the new version.
    The caller must quit the app right after, so its files can be replaced."""
    subprocess.Popen([str(path), "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART"], close_fds=True,
                     creationflags=getattr(subprocess, "DETACHED_PROCESS", 0))
