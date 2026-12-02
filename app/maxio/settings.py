"""The user's few app-wide choices, kept in settings.json next to the other maxio data."""

from __future__ import annotations

import json
from pathlib import Path

from .ai.download import data_dir

DEFAULTS: dict = {
    "update_check": True,  # once a day, download one small file to see if a new version exists
    "last_update_check": "",  # ISO time of the last successful check
    "update_skipped": "",  # a version the user said "not now" to: the pet does not bring it up again
    "context_offers": True,  # read the title of the window in front to offer the right tool
}


def _path() -> Path:
    return data_dir() / "settings.json"


def load() -> dict:
    try:
        saved = json.loads(_path().read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        saved = {}
    return {**DEFAULTS, **{k: v for k, v in saved.items() if k in DEFAULTS}}


def get(key: str):
    return load()[key]


def put(key: str, value) -> None:
    if key not in DEFAULTS:
        raise KeyError(key)
    data = load()
    data[key] = value
    tmp = _path().with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    tmp.replace(_path())  # a power cut mid-write must not leave half a file
