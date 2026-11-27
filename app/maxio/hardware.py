"""Read the rig: GPU, VRAM, CPU, RAM, OS.

Windows first. GPU and VRAM come from the display-adapter class key in the
registry, because WMI's Win32_VideoController.AdapterRAM is a 32-bit field and
reports any card above 4 GB as 4 GB. ``HardwareInformation.qwMemorySize`` is
the 64-bit value the driver writes, so an 8 GB RX 6650 XT reads as 8 GB.

Nothing here leaves the machine.
"""

from __future__ import annotations

import platform
import re
from dataclasses import dataclass, field
from typing import Callable, Iterable, Mapping

import psutil

GiB = 1024**3

# Display adapters class GUID (same on every Windows install).
_DISPLAY_CLASS = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
_CPU_KEY = r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"

_VENDORS = {"1002": "AMD", "1022": "AMD", "10de": "NVIDIA", "8086": "Intel", "5143": "Qualcomm"}

# Adapters that are not a real GPU: remote desktop, virtual displays, fallback driver.
_NOT_A_GPU = ("basic display", "basic render", "remote", "virtual", "parsec", "idd", "meta virtual")


@dataclass(frozen=True)
class Gpu:
    name: str
    vendor: str
    vram_bytes: int
    driver: str = ""

    @property
    def vram_gb(self) -> float:
        return self.vram_bytes / GiB


@dataclass(frozen=True)
class Rig:
    gpus: list[Gpu] = field(default_factory=list)
    cpu_name: str = "Unknown CPU"
    cpu_cores: int = 0
    cpu_threads: int = 0
    cpu_max_mhz: float = 0.0
    ram_bytes: int = 0
    os_name: str = ""

    @property
    def main_gpu(self) -> Gpu | None:
        """The card maxio will run AI on: the one with the most VRAM."""
        return max(self.gpus, key=lambda g: g.vram_bytes, default=None)

    @property
    def ram_gb(self) -> float:
        return self.ram_bytes / GiB


def vendor_from_device_id(device_id: str) -> str:
    """``PCI\\VEN_1002&DEV_73EF...`` -> ``AMD``."""
    low = device_id.lower()
    marker = "ven_"
    i = low.find(marker)
    if i < 0:
        return "Unknown"
    return _VENDORS.get(low[i + len(marker) : i + len(marker) + 4], "Unknown")


def gpu_from_adapter(values: Mapping[str, object]) -> Gpu | None:
    """Turn one adapter registry key's values into a Gpu, or None if it isn't one."""
    name = str(values.get("DriverDesc") or "").strip()
    if not name or any(word in name.lower() for word in _NOT_A_GPU):
        return None

    vram = values.get("HardwareInformation.qwMemorySize")
    if not isinstance(vram, int) or vram <= 0:
        # Older drivers only write the 32-bit value (DWORD or 4 raw bytes).
        legacy = values.get("HardwareInformation.MemorySize")
        if isinstance(legacy, (bytes, bytearray)):
            legacy = int.from_bytes(legacy[:8], "little")
        vram = legacy if isinstance(legacy, int) else 0

    return Gpu(
        name=name,
        vendor=vendor_from_device_id(str(values.get("MatchingDeviceId") or "")),
        vram_bytes=int(vram),
        driver=str(values.get("DriverVersion") or ""),
    )


def _windows_adapters() -> Iterable[dict[str, object]]:
    import winreg

    wanted = (
        "DriverDesc",
        "MatchingDeviceId",
        "DriverVersion",
        "HardwareInformation.qwMemorySize",
        "HardwareInformation.MemorySize",
    )
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, _DISPLAY_CLASS) as root:
        i = 0
        while True:
            try:
                sub = winreg.EnumKey(root, i)
            except OSError:
                return
            i += 1
            if not sub.isdigit():  # skip "Configuration", "Properties"
                continue
            try:
                with winreg.OpenKey(root, sub) as key:
                    values: dict[str, object] = {}
                    for n in wanted:
                        try:
                            values[n] = winreg.QueryValueEx(key, n)[0]
                        except OSError:
                            pass
                    yield values
            except OSError:
                continue


def _windows_cpu_name() -> str:
    import winreg

    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, _CPU_KEY) as key:
        return str(winreg.QueryValueEx(key, "ProcessorNameString")[0]).strip()


def read_gpus(adapters: Callable[[], Iterable[Mapping[str, object]]] | None = None) -> list[Gpu]:
    if adapters is None:
        if platform.system() != "Windows":
            return []
        adapters = _windows_adapters
    seen: set[tuple[str, int]] = set()
    gpus = []
    for values in adapters():
        gpu = gpu_from_adapter(values)
        if gpu and (gpu.name, gpu.vram_bytes) not in seen:
            seen.add((gpu.name, gpu.vram_bytes))
            gpus.append(gpu)
    return gpus


def tidy_cpu_name(raw: str) -> str:
    """``12th Gen Intel(R) Core(TM) i5-12400`` -> ``Intel Core i5-12400``."""

    name = re.sub(r"\((R|TM|C)\)|®|™", "", raw, flags=re.IGNORECASE)
    name = re.sub(r"^\d+(st|nd|rd|th) Gen\s+", "", name.strip(), flags=re.IGNORECASE)
    name = re.sub(r"\s+(CPU\s+)?@.*$", "", name)  # "... CPU @ 3.60GHz"
    name = re.sub(r"\s+\d+-Core Processor$", "", name, flags=re.IGNORECASE)  # AMD suffix
    return " ".join(name.split()) or raw


def read_cpu_name() -> str:
    try:
        if platform.system() == "Windows":
            return tidy_cpu_name(_windows_cpu_name())
    except OSError:
        pass
    return platform.processor() or "Unknown CPU"


def os_label() -> str:
    if platform.system() == "Windows":
        # Windows 11 still reports release "10"; build 22000+ is 11.
        build = int(platform.version().split(".")[-1] or 0)
        return f"Windows {'11' if build >= 22000 else platform.release()} (build {build})"
    return f"{platform.system()} {platform.release()}"


def read_rig() -> Rig:
    freq = psutil.cpu_freq()
    return Rig(
        gpus=read_gpus(),
        cpu_name=read_cpu_name(),
        cpu_cores=psutil.cpu_count(logical=False) or 0,
        cpu_threads=psutil.cpu_count(logical=True) or 0,
        cpu_max_mhz=(freq.max if freq else 0.0),
        ram_bytes=psutil.virtual_memory().total,
        os_name=os_label(),
    )


if __name__ == "__main__":
    rig = read_rig()
    for g in rig.gpus:
        print(f"GPU  {g.name} ({g.vendor}) {g.vram_gb:.1f} GB VRAM, driver {g.driver}")
    print(f"CPU  {rig.cpu_name}, {rig.cpu_cores} cores / {rig.cpu_threads} threads")
    print(f"RAM  {rig.ram_gb:.1f} GB")
    print(f"OS   {rig.os_name}")
