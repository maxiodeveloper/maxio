"""Run PC Score from the command line: python -m maxio.score"""

import json

from ..ai.service import AiService
from ..hardware import read_rig
from . import store
from .bench import run_all
from .scoring import apps_for, score


def main() -> None:
    rig = read_rig()
    vram = rig.main_gpu.vram_gb if rig.main_gpu else 0.0
    ai = AiService(vram_gb=vram)
    try:
        m = run_all(lambda phase, p: print(f"[{p * 100:3.0f}%] {phase}", flush=True), ai.borrow)
    finally:
        ai.stop()
    s = score(m)
    entry = store.save(rig, m, s)
    print(json.dumps({"score": s.total, "partial": s.partial, "parts": s.parts, "measurements": m.to_dict()}, indent=2))
    if m.gpu_note:
        print("note:", m.gpu_note, ai.snapshot().error[-300:])
    for a in apps_for(vram, m):
        print(f"  {a.status:<9} {a.name}: {a.note}")
    print("saved run", entry["id"])


if __name__ == "__main__":
    main()
