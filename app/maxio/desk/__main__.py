"""Make today's morning brief: python -m maxio.desk

Run by the 06:30 scheduled task (if the user switched it on) or by hand. If the maxio
window is open, the brief is handed to it, so only one AI engine uses the GPU.
"""

from __future__ import annotations

import json
import sys
import urllib.request
from datetime import datetime

from ..ai.service import AiService
from ..hardware import read_rig
from . import store
from .brief import TONE_WORDS, build
from .feeds import fetch_all

APP_URL = "http://127.0.0.1:{port}/desk/run"


def hand_to_app(port: int = 8765) -> bool:
    try:
        req = urllib.request.Request(APP_URL.format(port=port), data=b"", method="POST")
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status == 200
    except OSError:
        return False


def main() -> int:
    if hand_to_app():
        print("The open maxio window is making the brief.")
        return 0
    now = datetime.now().astimezone()
    articles, errors = fetch_all()
    if not articles:
        print("No news feed could be reached.", errors)
        return 1
    rig = read_rig()
    ai = AiService(vram_gb=rig.main_gpu.vram_gb if rig.main_gpu else 0.0)
    try:
        with ai.borrow() as server:
            if server is None:
                print("Private AI is not set up yet:", ai.snapshot().error or "no model downloaded")
                return 1

            def chat(messages: list[dict], max_tokens: int, temperature: float) -> str:
                return server.chat(messages, max_tokens=max_tokens, temperature=temperature).text

            brief = build(chat, articles, store.coins(), now,
                          lambda phase, p: print(f"[{p * 100:3.0f}%] {phase}", flush=True),
                          server.model.label, errors)
    finally:
        ai.stop()
    path = store.save(brief)
    print(json.dumps({k: brief[k] for k in ("date", "seconds", "headlines", "sources_failed")}))
    for c in brief["coins"]:
        print(f"\n{c['symbol']}  tone {c['tone']:+d} ({TONE_WORDS[c['tone']]})")
        for p in c["points"]:
            print("  -", p)
    print("\nOverview:", *brief["overview"], sep="\n  - ")
    print("\nsaved", path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
