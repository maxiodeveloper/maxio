"""A fixed, repeatable speed test: same prompt, same seed, temperature 0.

Every number maxio posts must be reproducible by anyone on the same version,
so the prompt and settings live here and never change silently.
"""

from __future__ import annotations

import json
from datetime import datetime

from ..hardware import read_rig
from .catalog import ENGINE_VERSION
from .download import data_dir
from .server import LlamaServer, ensure_ready

PROMPT = "In about 150 words, explain what a liquidation cascade is in crypto futures markets."
MAX_TOKENS = 256
SEED = 42


def run_bench(server: LlamaServer) -> dict:
    server.chat([{"role": "user", "content": "Say hi."}], max_tokens=8, temperature=0)  # warm-up
    result = server.chat([{"role": "user", "content": PROMPT}], max_tokens=MAX_TOKENS, temperature=0, seed=SEED)
    layers = server.layers
    return {
        "model": server.model.label,
        "device": server.device or "unknown",
        "gpu_layers": f"{layers[0]}/{layers[1]}" if layers else "unknown",
        "engine": ENGINE_VERSION,
        "tokens": result.tokens,
        "tokens_per_second": round(result.tokens_per_second, 1),
        "prompt_tokens_per_second": round(result.prompt_tokens_per_second, 1),
        "answer": result.text,
        "at": datetime.now().astimezone().isoformat(timespec="seconds"),
    }


def main() -> None:
    rig = read_rig()
    vram = rig.main_gpu.vram_gb if rig.main_gpu else 0.0

    def status(stage: str, done: int, total: int) -> None:
        if stage in ("starting", "ready"):
            print(stage, flush=True)

    server = ensure_ready(vram, status)
    try:
        report = run_bench(server)
    finally:
        server.stop()
    (data_dir() / "bench.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "answer"}, indent=2))
    print("\n" + report["answer"])
