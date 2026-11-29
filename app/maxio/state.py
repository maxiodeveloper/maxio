"""Objects shared by every screen of the window: the rig, the AI engine, live
GPU telemetry and the PC Score run. One of each for the whole app."""

from __future__ import annotations

import threading
import time
from datetime import datetime

from . import runtime, settings, update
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


class Updater:
    """Looks for a newer maxio in the background. Nothing is downloaded until the user says so:
    ``fetch`` then gets the installer, ready to run.
    Status: idle, checking, current, available, downloading, ready or error."""

    def __init__(self) -> None:
        self.status, self.error = "idle", ""
        self.release: update.Release | None = None
        self.installer = None
        self.done = self.total = 0
        self._lock = threading.Lock()

    def check(self) -> None:
        with self._lock:
            if self.status in ("checking", "downloading"):
                return
            self.status, self.error = "checking", ""
        threading.Thread(target=self._run, daemon=True, name="update").start()

    def _run(self) -> None:
        try:
            release = update.check()
            settings.put("last_update_check", datetime.now().astimezone().isoformat(timespec="seconds"))
            if release is None:
                self.status = "current"
                return
            self.release, self.status = release, "available"
        except OSError as exc:
            self.status, self.error = "error", f"Could not reach the update server ({exc.__class__.__name__}). Try again later."
        except Exception as exc:
            self.status, self.error = "error", str(exc)

    def fetch(self) -> bool:
        """The user chose to update: download the installer (checked against its SHA-256)."""
        with self._lock:
            if self.release is None or self.status in ("checking", "downloading", "ready"):
                return self.status in ("downloading", "ready")
            self.status, self.error, self.done, self.total = "downloading", "", 0, 0
        threading.Thread(target=self._fetch, daemon=True, name="update-fetch").start()
        return True

    def _fetch(self) -> None:
        def progress(done: int, total: int) -> None:
            self.done, self.total = done, total

        try:
            self.installer = update.download(self.release, progress)  # resumes after a dropped connection
            self.status = "ready"
        except OSError as exc:
            self.status, self.error = "error", f"The update could not be downloaded ({exc.__class__.__name__}). Try again later."
        except Exception as exc:
            self.status, self.error = "error", str(exc)

    def offered(self) -> update.Release | None:
        """The newer version to tell the user about, unless they already said "not now" to it."""
        r = self.release
        return r if r is not None and settings.get("update_skipped") != r.version else None

    def start_auto(self, delay: float = 30) -> None:
        """Once per day while maxio runs (the pet stays up for days), unless the user switched it off."""
        def later() -> None:
            time.sleep(delay)
            while True:
                if (self.release is None and settings.get("update_check")
                        and update.due(settings.get("last_update_check"), datetime.now().astimezone())):
                    self.check()
                time.sleep(3600)

        threading.Thread(target=later, daemon=True, name="update-auto").start()

    def install(self) -> str:
        """Start the downloaded installer. Returns '' when the app should now quit, else why not."""
        if self.status != "ready" or not self.installer:
            return "No update is ready"
        if not runtime.frozen():
            return "This copy runs from source code. Updates install into the installed app."
        update.launch_installer(self.installer)
        return ""


UPDATE = Updater()


class StudioRun:
    """One transcript at a time: listen (whisper.cpp on the processor), then let the chat model
    summarise. Both steps report progress for the Creative studio screen."""

    def __init__(self) -> None:
        self.phase, self.progress, self.busy, self.error = "", 0.0, False, ""
        self.result_id = ""  # id of the transcript the last run produced
        self._holder: dict = {}

    def start(self, path: str, model_id: str = "small", translate: bool = False,
              summary_language: str | None = "English") -> bool:
        if self.busy:
            return False
        self.busy, self.phase, self.progress, self.error = True, "Getting ready", 0.0, ""
        self.result_id, self._holder = "", {}
        threading.Thread(target=self._run, args=(path, model_id, translate, summary_language),
                         daemon=True, name="studio").start()
        return True

    def stop(self) -> None:
        self._holder["stopped"] = True
        proc = self._holder.get("proc")
        if proc is not None and proc.poll() is None:
            proc.terminate()

    def _run(self, path: str, model_id: str, translate: bool, summary_language: str | None) -> None:
        from pathlib import Path

        from .studio import speech
        share = 0.75 if summary_language else 1.0  # of the bar, for the listening step
        try:
            model = speech.model_by_id(model_id)

            def status(stage: str, done: int, total: int) -> None:
                what = "the speech engine" if stage == "engine" else f"the {model.label.lower()} speech model"
                size = f" ({done / 1e6:.0f} of {total / 1e6:.0f} MB)" if total else ""
                self.phase = f"Downloading {what}{size}"

            def on_progress(pct: int) -> None:
                self.phase, self.progress = f"Listening · {pct}%", share * pct / 100

            self.phase = "Listening"
            t = speech.transcribe(Path(path), model, translate=translate, on_progress=on_progress,
                                  status=status, holder=self._holder)
            speech.save(t)  # the transcript is safe even if the summary fails
            self.result_id = t.id
            if summary_language and not self._holder.get("stopped"):
                self.phase, self.progress = "Loading the AI model for the summary", share
                with AI.borrow() as server:
                    if server is None:
                        self.error = "The transcript is ready. Set up Private AI to get summaries too."
                        return

                    def chat(messages: list[dict], max_tokens: int, temperature: float) -> str:
                        return server.chat(messages, max_tokens=max_tokens, temperature=temperature).text

                    def summary_progress(phase: str, p: float) -> None:
                        self.phase, self.progress = phase, share + (1 - share) * p

                    t.summary = speech.summarize(chat, t.segments, summary_language, summary_progress)
                speech.save(t)
        except speech.SpeechError as exc:
            self.error = "" if str(exc) == "Stopped" else str(exc)
        except Exception as exc:  # shown in the window
            self.error = f"Transcription failed: {exc}"
        finally:
            self.busy, self.progress = False, 0.0


STUDIO = StudioRun()


class ImageRun:
    """One picture at a time. The chat or vision model is unloaded first: an 8 GB card cannot
    hold it together with the image model (it comes back by itself on the next question)."""

    def __init__(self) -> None:
        self.phase, self.busy, self.error = "", False, ""
        self.result_id = ""
        self.started = 0.0
        self._holder: dict = {}

    def start(self, prompt: str, size: str = "square", seed: int | None = None) -> bool:
        if self.busy or AI.snapshot().busy or SCORE.busy or DESK.busy or STUDIO.busy:
            return False
        self.busy, self.phase, self.error, self.result_id = True, "Getting ready", "", ""
        self._holder, self.started = {}, time.monotonic()
        threading.Thread(target=self._run, args=(prompt, size, seed), daemon=True, name="images").start()
        return True

    def stop(self) -> None:
        self._holder["stopped"] = True
        proc = self._holder.get("proc")
        if proc is not None and proc.poll() is None:
            proc.terminate()

    def _run(self, prompt: str, size: str, seed: int | None) -> None:
        from .studio import images
        try:
            def status(what: str, done: int, total: int) -> None:
                amount = f" ({done / 1e9:.1f} of {total / 1e9:.1f} GB)" if total > 5e8 else ""
                self.phase = f"Downloading {what}{amount}"

            if not images.installed():
                self.phase = "Downloading the image engine and model"
                images.ensure(status)
            AI.stop()  # free the VRAM the chat model holds
            self.phase = "Painting"
            self.started = time.monotonic()
            entry = images.generate(prompt, size, seed, holder=self._holder)
            self.result_id = entry["id"]
        except images.ImageError as exc:
            self.error = "" if str(exc) == "Stopped" else str(exc)
        except Exception as exc:  # shown in the window
            self.error = f"Image failed: {exc}"
        finally:
            self.busy = False


IMAGES = ImageRun()


class GuardRun:
    """On-chain guard: one address scan at a time, and the last "check before you sign" verdict.
    Read-only: see maxio/guard/rpc.py for the list of methods that can be sent at all."""

    def __init__(self) -> None:
        self.busy, self.phase, self.error = False, "", ""
        self.note = ""  # the last verdict or warning, shown at the top of the panel
        self._lock = threading.Lock()

    def scan(self, address: str) -> bool:
        with self._lock:
            if self.busy:
                return False
            self.busy, self.phase, self.error, self.note = True, "Looking up this address", "", ""
        threading.Thread(target=self._scan, args=(address,), daemon=True, name="guard-scan").start()
        return True

    def _scan(self, address: str) -> None:
        from .guard import approvals, chains, store, words
        reports, failed = [], []
        try:
            for chain in chains.CHAINS:
                if not chain.history:
                    continue
                try:
                    reports.append(approvals.scan(chain, address, lambda text: setattr(self, "phase", text)))
                except Exception:
                    failed.append(chain.name)
            if not reports:
                self.error = "The chains could not be reached. Check the internet connection and try again."
            counts = {risk: sum(r.count(risk) for r in reports) for risk in approvals.RISKS}
            store.remember(address, counts, words.scan_report(address, reports, failed))
        except Exception as exc:
            self.error = f"The scan failed: {exc}"
        finally:
            self.busy, self.phase = False, ""

    def check(self, text: str) -> None:
        """Judge a pasted transaction or message. Raises guard.tx.Unreadable."""
        from .guard import chains, tx, words
        chain, rest = chains.BY_KEY["ethereum"], text.strip()
        head, colon, tail = rest.partition(":")
        if colon and len(head) <= 12 and chains.find(head):  # "base: 0x... 0x..."
            chain, rest = chains.find(head), tail
        self.note = words.verdict_report(tx.check(rest, chain)) + f"\n\nChecked on {chain.name}."


GUARD = GuardRun()


class UpscaleRun:
    """Creative studio: one video or picture being made sharper and larger at a time."""

    def __init__(self) -> None:
        self.busy, self.phase, self.progress, self.error = False, "", 0.0, ""
        self.result = ""  # path of the last file made
        self._holder: dict = {}

    def start(self, path: str) -> bool:
        if self.busy or AI.snapshot().busy or SCORE.busy or DESK.busy or STUDIO.busy or IMAGES.busy:
            return False
        self.busy, self.phase, self.progress, self.error, self._holder = True, "Getting ready", 0.0, "", {}
        threading.Thread(target=self._run, args=(path,), daemon=True, name="upscale").start()
        return True

    def stop(self) -> None:
        self._holder["stopped"] = True
        proc = self._holder.get("proc")
        if proc is not None and proc.poll() is None:
            proc.terminate()

    def _run(self, path: str) -> None:
        from pathlib import Path

        from .studio import upscale

        def status(text: str, part: float) -> None:
            self.phase, self.progress = text, part

        try:
            AI.stop()  # the graphics card works for one thing at a time
            src = Path(path)
            make = upscale.video if upscale.kind_of(src.name) == "video" else upscale.picture
            self.result = str(make(src, status, self._holder))
        except upscale.UpscaleError as exc:
            self.error = str(exc)
        except Exception as exc:
            self.error = f"Upscaling failed: {exc}"
        finally:
            self.busy, self.phase = False, ""


UPSCALE = UpscaleRun()
