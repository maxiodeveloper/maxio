"""Resumable, checksum-verified downloads. Standard library only."""

from __future__ import annotations

import hashlib
import os
import sys
import urllib.request
from pathlib import Path
from typing import Callable

from .catalog import Download

Progress = Callable[[int, int], None]  # (bytes done, bytes total; 0 if unknown)

CHUNK = 1024 * 1024
USER_AGENT = "maxio"


class ChecksumError(RuntimeError):
    pass


def running_on_store_python(base_prefix: str | None = None) -> bool:
    """Microsoft Store Python silently redirects AppData writes into its own
    package folder. Programs started from there (llama-server.exe) then fail
    to find their DLLs (exit 0xC0000135), so we must not use AppData."""
    return "\\WindowsApps\\" in (base_prefix if base_prefix is not None else sys.base_prefix)


def data_dir() -> Path:
    if os.environ.get("MAXIO_HOME"):
        base = os.environ["MAXIO_HOME"]
    elif running_on_store_python() or not os.environ.get("LOCALAPPDATA"):
        base = str(Path.home() / ".maxio")
    else:
        base = os.path.join(os.environ["LOCALAPPDATA"], "maxio")
    path = Path(base)
    path.mkdir(parents=True, exist_ok=True)
    return path


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(CHUNK), b""):
            h.update(block)
    return h.hexdigest()


def fetch(item: Download, dest: Path, progress: Progress | None = None,
          opener: Callable[[urllib.request.Request], object] = urllib.request.urlopen) -> Path:
    """Download ``item`` to ``dest``. Skips if already there and verified.

    Writes to ``dest.part`` and resumes it with an HTTP Range request, so a
    5 GB model survives a dropped connection. Only a file whose SHA-256 matches
    the catalog is renamed into place.
    """
    dest.parent.mkdir(parents=True, exist_ok=True)
    marker = dest.with_name(dest.name + ".ok")
    if dest.exists() and marker.exists() and marker.read_text().strip() == item.sha256:
        return dest

    part = dest.with_name(dest.name + ".part")
    have = part.stat().st_size if part.exists() else 0
    req = urllib.request.Request(item.url, headers={"User-Agent": USER_AGENT})
    if have:
        req.add_header("Range", f"bytes={have}-")

    with opener(req) as resp:  # type: ignore[attr-defined]
        status = getattr(resp, "status", 200)
        if have and status != 206:  # server ignored Range: start over
            have = 0
        length = int(resp.headers.get("Content-Length") or 0)
        total = (have + length) if length else item.size
        with part.open("ab" if have else "wb") as out:
            done = have
            while True:
                block = resp.read(CHUNK)
                if not block:
                    break
                out.write(block)
                done += len(block)
                if progress:
                    progress(done, total)

    digest = sha256_of(part)
    if digest != item.sha256:
        part.unlink(missing_ok=True)
        raise ChecksumError(f"{item.name}: checksum mismatch, got {digest[:12]}…, download removed")
    os.replace(part, dest)
    marker.write_text(item.sha256)
    return dest
