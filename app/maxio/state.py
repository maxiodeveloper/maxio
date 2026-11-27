"""Objects shared by every screen of the window: the rig, the AI engine, live
GPU telemetry and the PC Score run. One of each for the whole app."""

from __future__ import annotations

import threading

from .ai.service import AiService
from .hardware import Rig, read_rig
from .score import store as score_store
from .score.bench import run_all
from .score.scoring import score
from .telemetry import Telemetry

PORT = {"value": 8765}  # set at startup; the score-card export calls back into this app

RIG: Rig = read_rig()
AI = AiService(vram_gb=RIG.main_gpu.vram_gb if RIG.main_gpu else 0.0)
TELEMETRY = Telemetry()


class ScoreRun:
    """One benchmark at a time for the whole app, run off the UI thread."""

    def __init__(self) -> None:
        self.phase, self.progress, self.busy = "", 0.0, False
        self.result: dict | None = None
        self.error = ""

    def start(self) -> bool:
        if self.busy:
            return False
        self.busy, self.phase, self.progress, self.error = True, "Starting", 0.0, ""
        threading.Thread(target=self._run, daemon=True).start()
        return True

    def _run(self) -> None:
        def progress(phase: str, p: float) -> None:
            self.phase, self.progress = phase, p

        try:
            m = run_all(progress, AI.borrow)
            self.result = score_store.save(RIG, m, score(m))
        except Exception as exc:  # shown in the window
            self.error = str(exc)
        finally:
            self.busy = False


SCORE = ScoreRun()
