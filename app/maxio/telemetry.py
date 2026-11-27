"""Live GPU load and VRAM use, from Windows performance counters (PDH).

Works for AMD, NVIDIA and Intel alike, no vendor SDK needed. GPU temperature is
not exposed by Windows counters, so it isn't shown. Sampled once a second on a
background thread; nothing leaves the PC.
"""

from __future__ import annotations

import sys
import threading
import time
from dataclasses import dataclass

GiB = 1024**3


@dataclass(frozen=True)
class Load:
    gpu_pct: float = 0.0  # 3D engine utilisation of the main GPU
    vram_used_gb: float = 0.0


def adapter_of(instance: str) -> str:
    """'pid_10832_luid_0x0_0xE291_phys_0_eng_0_engtype_3D' -> 'luid_0x0_0xE291_phys_0'."""
    start = instance.find("luid_")
    if start < 0:
        return ""
    end = instance.find("_eng_", start)
    return instance[start:end if end > 0 else len(instance)]


def summarize(util: list[tuple[str, float]], dedicated: list[tuple[str, float]]) -> Load:
    """Pick the adapter using the most VRAM (the discrete card) and add up its 3D load."""
    if not dedicated:
        return Load()
    main, used = max(dedicated, key=lambda kv: kv[1])
    pct = sum(v for name, v in util if adapter_of(name) == main)
    return Load(gpu_pct=min(100.0, max(0.0, pct)), vram_used_gb=used / GiB)


class _Pdh:
    def __init__(self) -> None:
        import ctypes
        from ctypes import wintypes

        self.ctypes, self.wintypes = ctypes, wintypes
        self.pdh = ctypes.WinDLL("pdh")

        class FMT(ctypes.Structure):
            _fields_ = [("CStatus", wintypes.DWORD), ("pad", wintypes.DWORD), ("value", ctypes.c_double)]

        class ITEM(ctypes.Structure):
            _fields_ = [("name", wintypes.LPWSTR), ("fmt", FMT)]

        self.ITEM = ITEM
        self.query = wintypes.HANDLE()
        if self.pdh.PdhOpenQueryW(None, 0, ctypes.byref(self.query)):
            raise OSError("PdhOpenQuery failed")
        self.util = self._add(r"\GPU Engine(*engtype_3D)\Utilization Percentage")
        self.dedicated = self._add(r"\GPU Adapter Memory(*)\Dedicated Usage")
        self.pdh.PdhCollectQueryData(self.query)

    def _add(self, path: str):
        h = self.wintypes.HANDLE()
        if self.pdh.PdhAddEnglishCounterW(self.query, path, 0, self.ctypes.byref(h)):
            raise OSError(f"counter not available: {path}")
        return h

    def _read(self, counter) -> list[tuple[str, float]]:
        ctypes, wintypes = self.ctypes, self.wintypes
        size, count = wintypes.DWORD(0), wintypes.DWORD(0)
        self.pdh.PdhGetFormattedCounterArrayW(counter, 0x200, ctypes.byref(size), ctypes.byref(count), None)
        if not size.value:
            return []
        buf = (ctypes.c_byte * size.value)()
        if self.pdh.PdhGetFormattedCounterArrayW(counter, 0x200, ctypes.byref(size), ctypes.byref(count), buf):
            return []
        items = ctypes.cast(buf, ctypes.POINTER(self.ITEM))
        return [(items[i].name, items[i].fmt.value) for i in range(count.value)]

    def sample(self) -> Load:
        self.pdh.PdhCollectQueryData(self.query)
        return summarize(self._read(self.util), self._read(self.dedicated))


class Telemetry:
    """Starts lazily; ``latest()`` is None until the first sample or on unsupported systems."""

    def __init__(self, interval: float = 1.0) -> None:
        self.interval = interval
        self._latest: Load | None = None
        self._started = False
        self._lock = threading.Lock()

    def start(self) -> None:
        with self._lock:
            if self._started or sys.platform != "win32":
                return
            self._started = True
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self) -> None:
        try:
            pdh = _Pdh()
        except Exception:
            return  # counters missing (old Windows, no GPU driver): the home screen shows specs only
        while True:
            time.sleep(self.interval)
            try:
                self._latest = pdh.sample()
            except Exception:
                pass

    def latest(self) -> Load | None:
        return self._latest
