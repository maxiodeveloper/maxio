"""The addresses the user asked maxio to watch, and what the last look at each one found.

One small file in the data folder of maxio. Addresses are public information, but which ones
belong to this user is not, so the file never leaves this PC.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from ..ai import download
from .keccak import checksum

MAX_ADDRESSES = 8


def _path() -> Path:
    return download.data_dir() / "guard.json"


def load() -> dict:
    """{"addresses": [...], "last": {address: {"at", "high", "medium", "low", "text"}}}"""
    try:
        data = json.loads(_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    addresses = [a for a in data.get("addresses", []) if isinstance(a, str)]
    last = data.get("last") if isinstance(data.get("last"), dict) else {}
    return {"addresses": addresses[:MAX_ADDRESSES], "last": {a: last[a] for a in addresses if a in last}}


def _save(data: dict) -> None:
    _path().write_text(json.dumps(data, indent=2), encoding="utf-8")


def watch(address: str) -> str:
    """Add an address (newest first). Returns it in checksum form."""
    address = checksum(address.strip())
    data = load()
    data["addresses"] = [address] + [a for a in data["addresses"] if a != address]
    data["addresses"] = data["addresses"][:MAX_ADDRESSES]
    _save(data)
    return address


def forget(address: str) -> None:
    data = load()
    data["addresses"] = [a for a in data["addresses"] if a.lower() != address.strip().lower()]
    data["last"] = {a: v for a, v in data["last"].items() if a in data["addresses"]}
    _save(data)


def remember(address: str, counts: dict, text: str) -> None:
    """Keep the result of a scan, so the panel can show it without scanning again."""
    data = load()
    if address in data["addresses"]:
        data["last"][address] = {"at": datetime.now().astimezone().isoformat(timespec="seconds"), **counts, "text": text}
        _save(data)
