"""Where maxio runs from: a source checkout (developers) or the installed app (PyInstaller).

The installed app is one windowless exe, so paths to bundled files and the command line
that starts maxio again (scheduled task, restart after an update) differ from a checkout.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent


def frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def bundle_root() -> Path:
    """Folder that holds `brand/`: the PyInstaller bundle, or the repository in a checkout."""
    if frozen():
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return PACKAGE.parents[1]


def tokens_css() -> Path:
    """brand/tokens.css, the single source of truth for colours and type (shared with the website)."""
    return bundle_root() / "brand" / "tokens.css"


def self_command(*args: str) -> list[str]:
    """Command line that starts maxio itself with ``args``, without a console window."""
    if frozen():
        return [sys.executable, *args]
    exe = Path(sys.executable)
    windowless = exe.with_name("pythonw.exe")
    return [str(windowless if windowless.exists() else exe), "-m", "maxio", *args]


def quiet_stdio() -> None:
    """A windowless exe has no stdout or stderr; give logging something to write to."""
    for name in ("stdout", "stderr"):
        if getattr(sys, name) is None:
            setattr(sys, name, open(os.devnull, "w", encoding="utf-8"))
