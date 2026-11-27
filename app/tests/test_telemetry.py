import sys
import time

import pytest

from maxio.telemetry import GiB, Telemetry, adapter_of, summarize

DISCRETE = "luid_0x00000000_0x0000E291_phys_0"
IGPU = "luid_0x00000000_0x0001089C_phys_0"


def test_adapter_of():
    assert adapter_of(f"pid_10832_{DISCRETE}_eng_0_engtype_3D") == DISCRETE
    assert adapter_of(DISCRETE) == DISCRETE
    assert adapter_of("nothing") == ""


def test_summarize_picks_the_card_with_most_vram_and_sums_its_engines():
    util = [(f"pid_1_{DISCRETE}_eng_0_engtype_3D", 20.0), (f"pid_2_{DISCRETE}_eng_0_engtype_3D", 14.0),
            (f"pid_3_{IGPU}_eng_0_engtype_3D", 50.0)]
    load = summarize(util, [(DISCRETE, 5.1 * GiB), (IGPU, 0.1 * GiB)])
    assert load.gpu_pct == 34.0
    assert round(load.vram_used_gb, 1) == 5.1


def test_summarize_clamps_and_handles_nothing():
    assert summarize([], []).gpu_pct == 0
    many = [(f"pid_{i}_{DISCRETE}_eng_0_engtype_3D", 40.0) for i in range(5)]
    assert summarize(many, [(DISCRETE, GiB)]).gpu_pct == 100.0


@pytest.mark.skipif(sys.platform != "win32", reason="Windows performance counters")
def test_live_sample_on_this_pc():
    t = Telemetry(interval=0.3)
    t.start()
    for _ in range(30):
        if t.latest():
            break
        time.sleep(0.1)
    load = t.latest()
    assert load is not None and 0 <= load.gpu_pct <= 100 and load.vram_used_gb >= 0
