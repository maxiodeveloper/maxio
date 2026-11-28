"""Objects shared by every screen of the window: the rig, the AI engine, live
GPU telemetry and the PC Score run. One of each for the whole app."""

from __future__ import annotations

import threading
import time
from datetime import datetime

from .ai.server import installed
from .ai.service import AiService
from .desk import store as desk_store
from .desk.brief import build as build_brief
from .desk.feeds import fetch_all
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


class DeskRun:
    """The morning brief: fetch headlines, then let the local model write it. One at a time."""

    def __init__(self) -> None:
        self.phase, self.progress, self.busy = "", 0.0, False
        self.error = ""

    def start(self) -> bool:
        if self.busy:
            return False
        self.busy, self.phase, self.progress, self.error = True, "Fetching headlines", 0.0, ""
        threading.Thread(target=self._run, daemon=True).start()
        return True

    def _progress(self, phase: str, p: float) -> None:
        self.phase, self.progress = phase, 0.1 + 0.9 * p

    def _run(self) -> None:
        try:
            articles, errors = fetch_all()
            if not articles:
                self.error = "Could not reach any news feed. Check the internet connection and try again."
                return
            self._progress("Loading the AI model", 0.0)
            with AI.borrow() as server:
                if server is None:
                    self.error = "Set up Private AI first: the brief is written by the local model."
                    return

                def chat(messages: list[dict], max_tokens: int, temperature: float) -> str:
                    return server.chat(messages, max_tokens=max_tokens, temperature=temperature).text

                brief = build_brief(chat, articles, desk_store.coins(), datetime.now().astimezone(),
                                    self._progress, server.model.label, errors)
                desk_store.save(brief)
        except Exception as exc:  # shown in the window
            self.error = f"Brief failed: {exc}"
        finally:
            self.busy = False


DESK = DeskRun()


def start_auto_brief(check_every: float = 300) -> None:
    """While the window is open: after 06:00, make today's brief once if it is missing."""
    def loop() -> None:
        while True:
            now = datetime.now().astimezone()
            if (now.hour >= 6 and not desk_store.has_today(now.date()) and installed(AI.vram_gb)
                    and not DESK.busy and not SCORE.busy):
                DESK.start()
            time.sleep(check_every)

    threading.Thread(target=loop, daemon=True).start()
