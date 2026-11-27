from maxio.hardware import GiB, Rig, gpu_from_adapter, read_gpus, vendor_from_device_id

RX6650 = {
    "DriverDesc": "AMD Radeon RX 6650 XT",
    "MatchingDeviceId": "PCI\\VEN_1002&DEV_73EF&SUBSYS_452E1DA2&REV_C1",
    "DriverVersion": "32.0.21045.29003",
    "HardwareInformation.qwMemorySize": 8573157376,
    "HardwareInformation.MemorySize": 4293918720,  # the capped 32-bit value
}


def test_reads_full_vram_not_the_4gb_cap():
    gpu = gpu_from_adapter(RX6650)
    assert gpu is not None
    assert gpu.vendor == "AMD"
    assert round(gpu.vram_gb) == 8


def test_falls_back_to_legacy_bytes_value():
    values = {"DriverDesc": "Old Card", "MatchingDeviceId": "PCI\\VEN_10DE&DEV_1",
              "HardwareInformation.MemorySize": (2 * GiB).to_bytes(4, "little")}
    gpu = gpu_from_adapter(values)
    assert gpu.vendor == "NVIDIA" and gpu.vram_bytes == 2 * GiB


def test_skips_fake_adapters():
    assert gpu_from_adapter({"DriverDesc": "Microsoft Basic Display Adapter"}) is None
    assert gpu_from_adapter({"DriverDesc": "Parsec Virtual Display Adapter"}) is None
    assert gpu_from_adapter({}) is None


def test_dedupes_and_picks_biggest_as_main():
    igpu = {"DriverDesc": "Intel(R) UHD Graphics 730", "MatchingDeviceId": "PCI\\VEN_8086&DEV_4692",
            "HardwareInformation.qwMemorySize": 128 * 1024**2}
    gpus = read_gpus(lambda: [igpu, RX6650, RX6650])
    assert len(gpus) == 2
    assert Rig(gpus=gpus).main_gpu.name == "AMD Radeon RX 6650 XT"


def test_tidy_cpu_names():
    from maxio.hardware import tidy_cpu_name

    assert tidy_cpu_name("12th Gen Intel(R) Core(TM) i5-12400") == "Intel Core i5-12400"
    assert tidy_cpu_name("AMD Ryzen 7 5800X 8-Core Processor") == "AMD Ryzen 7 5800X"
    assert tidy_cpu_name("Intel(R) Core(TM) i7-8700K CPU @ 3.70GHz") == "Intel Core i7-8700K"


def test_vendor_unknown():
    assert vendor_from_device_id("ROOT\\BASICDISPLAY") == "Unknown"
    assert Rig().main_gpu is None
