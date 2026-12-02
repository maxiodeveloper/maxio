"""The apps as the pet shows them: a few lines of free text and one or two things to do.

A panel is {"title", "big", "text" (light Markdown), "actions": [{"id", "label", "pick"}]}.
An action id is handled by `do`; "open:/path" opens the full screen in a normal window;
`pick` ("audio" or "pdf") tells the page to ask the shell for a file first.
"""

from __future__ import annotations

import time
from datetime import datetime
from pathlib import Path

from ..ai import pdf
from ..ai.server import installed
from ..desk import chart
from ..desk import store as desk_store
from ..desk.brief import TONE_WORDS
from ..home import stamp
from ..score import store as score_store
from .. import __version__, settings
from . import router
from ..guard import approvals as guard_approvals
from ..guard import chains as guard_chains
from ..guard import store as guard_store
from ..guard import tx as guard_tx
from ..guard import words as guard_words
from ..state import AI, DESK, GUARD, IMAGES, SCORE, STUDIO, UPDATE, UPSCALE
from ..studio import images, speech, upscale
from ..points.ledger import EARN, LEDGER

PICTURE_SYSTEM = ("You look at a picture the user shared and answer their question about it in a few short "
                  "paragraphs. Say only what you can see or read in it. If it is a price chart, describe the trend "
                  "and the levels that stand out, and end with: Not financial advice.")
IMAGE_COMMAND = "/image"
CHART_COMMAND = "/chart"
SCREEN_KEEP = 180.0  # seconds a remembered screenshot stays usable
_screen = {"png": b"", "at": 0.0}  # in memory only, replaced each time the pet is called
MAX_PDF_BYTES = 60_000_000


def _when(iso: str) -> str:
    return stamp(iso, datetime.now().astimezone())


def score_panel() -> dict:
    latest = score_store.latest()
    actions = [{"id": "score.run", "label": "Measure again" if latest else "Measure this rig"},
               {"id": "open:/score", "label": "Details"}]
    if SCORE.busy:
        return {"title": "PC Score", "big": "", "actions": [],
                "text": "Measuring. About 45 seconds; the core beats with the GPU."}
    if not latest:
        return {"title": "PC Score", "big": "", "actions": actions,
                "text": "Not measured yet. It takes about 45 seconds and runs offline."}
    parts, rig = latest.get("parts") or {}, latest["rig"]
    text = (f"Measured {_when(latest['at']).lower()}"
            + (" · one test was skipped" if latest.get("partial") else "") + "\n\n"
            f"**GPU running AI** {parts.get('gpu_ai') or 0:,}\n**Processor** {parts.get('cpu') or 0:,}\n"
            f"**Memory** {parts.get('memory') or 0:,}\n\n{rig['gpu']} · {rig['vram_gb']} GB · {rig['ram_gb']} GB RAM")
    m = latest.get("measurements") or {}
    extras = [f"**Video upscaling** {m['video_fps']:.0f} frames/s" if m.get("video_fps") else "",
              f"**A 1024 px picture** {m['image_seconds']:.0f} s" if m.get("image_seconds") else "",
              f"**Transcripts** {m['transcribe_x']:.0f}x real time" if m.get("transcribe_x") else ""]
    extras = [line for line in extras if line]
    if extras:  # PC Score v2: the newer apps, measured on this rig
        text += "\n\n" + "\n".join(extras)
    return {"title": "PC Score", "big": f"{latest['score']:,}", "text": text, "actions": actions}


def desk_panel() -> dict:
    brief = desk_store.latest()
    today = datetime.now().astimezone().date().isoformat()
    again = bool(brief) and brief["date"] == today
    actions = [{"id": "desk.run", "label": "Make it again" if again else "Make today's brief"},
               {"id": "open:/desk", "label": "Details"}]
    hint = "\n\nPaste a chart screenshot (Ctrl + V) and I will read it."
    if DESK.busy:
        return {"title": "Trading desk", "big": "", "actions": [],
                "text": "Reading the last 24 hours of crypto news and writing your brief."}
    if not brief:
        return {"title": "Trading desk", "big": "", "actions": actions,
                "text": "No morning brief yet. I read official news feeds and sum up your coins." + hint}
    lines = [f"Morning brief · {_when(brief['generated_at']).lower()} · {brief.get('headlines', 0)} headlines", ""]
    lines += [f"- {p}" for p in brief.get("overview", [])[:3]]
    for coin in brief["coins"]:
        tone = f"{coin['tone']:+d}" if coin["tone"] else "0"
        lines += ["", f"**{coin['symbol']}** · news tone {tone}, {TONE_WORDS[coin['tone']].lower()}"]
        lines += [f"- {p}" for p in coin["points"][:2]]
    return {"title": "Trading desk", "big": "", "text": "\n".join(lines) + hint, "actions": actions}


def studio_panel() -> dict:
    actions = [{"id": "studio.transcribe", "label": "Transcribe a recording", "pick": "audio"},
               {"id": "open:/studio", "label": "Details"}]
    if STUDIO.busy:
        return {"title": "Creative studio", "big": "", "actions": [], "text": "Listening to the recording."}
    if UPSCALE.busy:
        return {"title": "Creative studio", "big": "", "actions": [],
                "text": f"{UPSCALE.phase}. You can send me back; I keep going."}
    if UPSCALE.result and Path(UPSCALE.result).exists():
        made = Path(UPSCALE.result)
        return {"title": "Creative studio", "big": "", "text": f"Sharper and larger: **{made.name}**\n\nSaved next to "
                f"the original, in {made.parent}.", "actions": [{"id": "studio.reveal", "label": "Show it in its folder"},
                                                                 *actions]}
    if IMAGES.busy:
        return {"title": "Creative studio", "big": "", "actions": [], "text": "Painting. About 20 seconds."}
    text = f"Type **{IMAGE_COMMAND}** and a description below to make a picture."
    newest = speech.recent(1)
    t = speech.load(newest[0]["id"]) if newest else None
    if t is not None:
        text += f"\n\nLatest transcript: **{t.name}** · {_when(t.at).lower()}"
        text += f"\n\n{t.summary}" if t.summary else " (no summary)"
    return {"title": "Creative studio", "big": "", "text": text, "actions": actions}


def ai_panel() -> dict:
    text = ("Ask below. I remember what you tell me across chats." if installed(AI.vram_gb) else
            "I need my AI model first. Choose Download now under the ask line.")
    return {"title": "Private AI", "big": "", "text": text,
            "actions": [{"id": "ai.pdf", "label": "Read a PDF", "pick": "pdf"}, {"id": "open:/ai", "label": "Details"}]}


def update_panel() -> dict:
    """A newer maxio: what changed, and the choice to update or not."""
    release = UPDATE.release
    if release is None:
        return {"title": "maxio is up to date", "big": "", "text": f"You have version {__version__}.", "actions": []}
    title = f"maxio {release.version} is here"
    listed = "\n".join(f"- {c}" for c in release.changes) or release.notes or "A newer version is available."
    you = f"You have {__version__}."
    if UPDATE.status == "downloading":
        pct = f" {UPDATE.done / UPDATE.total * 100:.0f}%" if UPDATE.total else ""
        return {"title": title, "big": "", "text": f"Downloading the update{pct}. I restart on my own when it is in.",
                "actions": []}
    if UPDATE.status == "ready":
        return {"title": title, "big": "", "text": "The update is downloaded. Installing takes about half a minute, "
                "then I come back.", "actions": [{"id": "update.install", "label": "Install and restart"}]}
    if settings.get("update_skipped") == release.version:
        return {"title": title, "big": "", "text": f"{you} You chose not to update for now.\n\n{listed}",
                "actions": [{"id": "update.now", "label": "Update now"}]}
    problem = f"\n\n{UPDATE.error}" if UPDATE.status == "error" and UPDATE.error else ""
    return {"title": title, "big": "", "text": f"{you} What is new:\n\n{listed}{problem}",
            "actions": [{"id": "update.now", "label": "Update now"}, {"id": "update.skip", "label": "Not now"}]}


def guard_panel() -> dict:
    """On-chain guard: the last verdict, and what the watched addresses looked like last time."""
    data = guard_store.load()
    parts = [GUARD.note] if GUARD.note else []
    if GUARD.busy:
        parts.append(f"{GUARD.phase}… This reads the whole history of the address and takes up to a minute.")
    for address in data["addresses"]:
        seen = data["last"].get(address)
        if seen:
            parts.append(f"**{guard_words.short(address)}** · checked {_when(seen['at']).lower()}\n\n{seen['text']}")
        elif not GUARD.busy:
            parts.append(f"**{guard_words.short(address)}** · not checked yet")
    if GUARD.error:
        parts.append(GUARD.error)
    actions = []
    if data["addresses"] and not GUARD.busy:
        actions = [{"id": "guard.scan", "label": "Scan again"}, {"id": "guard.forget", "label": "Forget this address"}]
    if not data["addresses"]:
        parts.append(guard_words.INTRO)
    return {"title": "On-chain guard", "big": "", "text": "\n\n".join(parts), "actions": actions}


def guard_input(question: str) -> dict | None:
    """Text typed into the ask line that is meant for the guard, not for the AI: a wallet address,
    something a wallet asks to sign, or (never to be kept) a secret. None for anything else."""
    q = question.strip()
    if guard_words.looks_secret(q):
        GUARD.note = "**STOP.** " + guard_words.SECRET
        return {"ok": True, "panel": "guard"}
    if guard_approvals.is_address(q):
        address = guard_store.watch(q)
        if not GUARD.scan(address):
            return {"ok": False, "error": "A scan is already running. Give it a moment."}
        LEDGER.earn("guard")
        return {"ok": True, "panel": "guard"}
    named = ":" in q[:13] and "0x" in q and guard_chains.find(q.split(":")[0]) is not None
    if q[:2].lower() == "0x" or (q.startswith("{") and "primaryType" in q) or named:
        try:
            GUARD.check(q)
        except guard_tx.Unreadable as exc:
            return {"ok": False, "error": str(exc)}
        except Exception:
            return {"ok": False, "error": "The chain could not be reached. Check the internet connection."}
        LEDGER.earn("guard")
        return {"ok": True, "panel": "guard"}
    return None


def help_panel() -> dict:
    return {"title": "What I understand", "big": "", "text": router.help_text(), "actions": []}


PANELS = {"help": help_panel, "guard": guard_panel, "score": score_panel, "desk": desk_panel, "studio": studio_panel,
          "ai": ai_panel, "update": update_panel}


def panel(key: str) -> dict | None:
    build = points_panel if key == "points" else PANELS.get(key)
    return build() if build else None


def remember_screen(png: bytes) -> None:
    """The screen just before the pet opened, so "read this chart" has a chart to read."""
    _screen["png"], _screen["at"] = png, time.monotonic()


def remembered_screen() -> bytes:
    fresh = _screen["png"] and time.monotonic() - _screen["at"] <= SCREEN_KEEP
    return _screen["png"] if fresh else b""


def is_chart_command(text: str) -> str | None:
    """'/chart is this a breakout?' -> 'is this a breakout?'; anything else -> None."""
    stripped = text.strip()
    if stripped.lower() == CHART_COMMAND or stripped.lower().startswith(CHART_COMMAND + " "):
        return stripped[len(CHART_COMMAND):].strip()
    return None


def is_image_command(text: str) -> str | None:
    """'/image a red fox' -> 'a red fox'; anything else -> None."""
    stripped = text.strip()
    if stripped.lower() == IMAGE_COMMAND or stripped.lower().startswith(IMAGE_COMMAND + " "):
        return stripped[len(IMAGE_COMMAND):].strip()
    return None


PICTURES = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}


def action_for_file(name: str) -> str:
    """What a dropped file is for: '' if the pet has no use for it."""
    ext = Path(name).suffix.lower()
    if ext == ".pdf":
        return "ai.pdf"
    if ext in PICTURES:
        return "chart.file"
    if ext in speech.NATIVE or ext in speech.CONVERT:
        return "studio.transcribe"
    return ""


def _busy_elsewhere() -> str:
    if AI.snapshot().busy or SCORE.busy or DESK.busy or STUDIO.busy or IMAGES.busy:
        return "The GPU is busy with another task. Try again in a moment."
    return ""


# Actions that earn Maxio Points when they really start (see points/ledger.py for amounts and daily caps).
EARNS = {"score.run": "score", "chart": "chart", "chart.file": "chart", "image": "image", "studio.upscale": "upscale",
         "studio.transcribe": "transcribe", "ai.pdf": "pdf", "guard.scan": "guard"}


def do(action: str, pet_chat: int, path: str = "", text: str = "") -> dict:
    """Run one action. Returns {"ok", "error"?, "turn"? (an answer is coming), "wait"?, "earned"?}."""
    reply = _do(action, pet_chat, path, text)
    if reply.get("ok") and action in EARNS:
        earned = LEDGER.earn(EARNS[action])
        if earned:
            reply["earned"] = earned.amount
    return reply


def points_panel() -> dict:
    """Maxio Points: the balance, what earns them today, and the last few entries."""
    entries = LEDGER.entries()
    lines = ["Earned by using maxio on this PC. Each one counts a few times a day.", ""]
    for reason, rule in EARN.items():
        done = LEDGER.today(reason)
        lines.append(f"- {rule.label}: **+{rule.points}** ({done} of {rule.per_day} today)")
    if entries:
        lines += ["", "**Latest**"]
        for e in reversed(entries[-5:]):
            what = EARN[e.reason].label if e.reason in EARN else ("Top-up with $MAXIO" if e.kind == "topup" else e.reason)
            local = datetime.fromisoformat(e.at.replace("Z", "+00:00")).astimezone().isoformat()
            lines.append(f"- {e.amount:+d} · {what} · {_when(local).lower()}")
    lines += ["", "Spending points opens in the next version. Top-ups with $MAXIO open when the token is live."]
    if entries and not LEDGER.verify():
        lines += ["", "The points file on this PC was changed outside maxio, so this balance cannot be trusted."]
    return {"title": "Maxio Points", "big": f"{LEDGER.balance():,}", "text": "\n".join(lines), "actions": []}


def _do(action: str, pet_chat: int, path: str = "", text: str = "") -> dict:
    if action == "update.now":  # the user said yes: download, then the page asks to install
        if UPDATE.release is None:
            return {"ok": False, "error": "There is no newer version right now."}
        settings.put("update_skipped", "")
        return {"ok": True} if UPDATE.fetch() else {"ok": False, "error": UPDATE.error or "The download did not start."}
    if action == "update.skip":
        if UPDATE.release is not None:
            settings.put("update_skipped", UPDATE.release.version)
        return {"ok": True}
    if action == "update.install":
        problem = UPDATE.install()
        return {"ok": False, "error": problem} if problem else {"ok": True, "quit": True}
    if action in ("guard.scan", "guard.forget"):
        watched = guard_store.load()["addresses"]
        if not watched:
            return {"ok": False, "error": "No address is being watched."}
        if action == "guard.forget":
            guard_store.forget(watched[0])
            return {"ok": True}
        return {"ok": True} if GUARD.scan(watched[0]) else {"ok": False, "error": "A scan is already running."}
    if action == "ai.setup":  # download the AI model (once) and start the engine
        AI.start()
        return {"ok": True}
    if action == "score.run":
        return {"ok": True} if SCORE.start() else {"ok": False, "error": "A measurement is already running."}
    if action == "desk.run":
        return {"ok": True} if DESK.start() else {"ok": False, "error": "A brief is already being written."}
    if action == "chart":  # the chart that was on screen when the pet was called
        png = remembered_screen()
        if not png:
            return {"ok": False, "error": "I have no recent look at your screen. Send me back, show the chart, "
                                          "call me again and ask, or paste a screenshot with Ctrl + V."}
        return read_chart(png, text)
    if action == "drop":  # a file dropped on the core: do what its kind is for
        kind = action_for_file(path)
        if upscale.kind_of(path) and router.wants_upscale(text):  # "upscale this" typed before dropping the file
            kind = "studio.upscale"
        if not kind:
            return {"ok": False, "error": "I can read PDFs, recordings and chart screenshots."}
        return {**do(kind, pet_chat, path, text), "did": kind}
    if action == "chart.file":
        file = Path(path)
        if not path or not file.is_file() or file.stat().st_size > chart.MAX_BYTES:
            return {"ok": False, "error": "That picture was not found or is larger than 25 MB."}
        return read_chart(file.read_bytes(), text)
    if action == "image":
        wanted = images.clean_prompt(text)
        if not wanted:
            return {"ok": False, "error": "Describe the picture after /image."}
        return {"ok": True} if IMAGES.start(wanted, "square") else {"ok": False, "error": _busy_elsewhere() or "Busy."}
    if action == "studio.upscale":
        file = Path(path)
        if not path or not file.is_file() or not upscale.kind_of(file.name):
            return {"ok": False, "error": "Choose a video or a picture to upscale."}
        return {"ok": True} if UPSCALE.start(str(file)) else             {"ok": False, "error": _busy_elsewhere() or "Something is already being upscaled."}
    if action == "studio.reveal":
        return {"ok": True, "reveal": UPSCALE.result} if UPSCALE.result else {"ok": False, "error": "Nothing to show."}
    if action == "studio.transcribe":
        file = Path(path)
        if not path or not file.is_file():
            return {"ok": False, "error": "That file was not found."}
        problem = speech.can_read(file.name)
        if problem:
            return {"ok": False, "error": problem}
        return {"ok": True} if STUDIO.start(str(file), "small", False, "English") else \
            {"ok": False, "error": "A recording is already being transcribed."}
    if action == "ai.pdf":
        file = Path(path)
        if not path or not file.is_file() or file.suffix.lower() != ".pdf":
            return {"ok": False, "error": "Choose a PDF file."}
        if file.stat().st_size > MAX_PDF_BYTES:
            return {"ok": False, "error": "That PDF is larger than 60 MB."}
        if not installed(AI.vram_gb):
            return {"ok": False, "error": "I need my AI model first. Call me and choose Download now."}
        try:
            pages = pdf.extract_pages(file.read_bytes())
        except pdf.ScannedPdf:
            return read_scan(file, pet_chat)
        except ValueError as exc:
            return {"ok": False, "error": f"{file.name}: {exc}"}
        AI.start()
        turn = AI.snapshot().turn
        AI.store.add_document(pet_chat, file.name, len(pages), pdf.chunk_pages(pages))
        if AI.ask(pet_chat, f"Summarize {file.name}."):
            return {"ok": True, "turn": turn}
        return {"ok": False, "error": "The PDF is attached. Ask about it in a few seconds, when the AI is awake."}
    return {"ok": False, "error": "Unknown action."}


def read_scan(file: Path, pet_chat: int) -> dict:
    """A PDF made of pictures: the vision model reads its first pages, then the AI sums it up."""
    if not AI.vision_ready():
        AI.install_vision()
        return {"ok": False, "error": "This PDF is a scan. I am fetching the model that reads pictures (about "
                                      "3 GB, once). Drop it again in a few minutes."}
    try:
        pictures, total = pdf.render_pages(file.read_bytes())
    except ValueError as exc:
        return {"ok": False, "error": f"{file.name}: {exc}"}
    turn = AI.snapshot().turn
    asked = f"Summarize {file.name}."
    if total > len(pictures):
        asked += f" (Only the first {len(pictures)} of its {total} pages were read.)"
    if not AI.read_scan(pet_chat, file.name, pictures, asked):
        return {"ok": False, "error": _busy_elsewhere() or "The AI is waking up. Drop it again in a few seconds."}
    return {"ok": True, "turn": turn}


def read_chart(data: bytes, question: str = "") -> dict:
    """A pasted screenshot: measure the candles, then let the vision model explain."""
    if not AI.vision_ready():
        return {"ok": False, "error": "Reading charts needs the vision model. Open Trading desk, Chart reader "
                                      "once to download it."}
    try:
        b64, png = chart.prepare(data)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    turn = AI.snapshot().turn
    if chart.shapes.measure(png) is None:  # no candles in it: look at it as a picture, not as a chart
        started = AI.look(b64, question.strip() or "What is in this picture?", PICTURE_SYSTEM)
    else:
        asked = question.strip() or chart.DEFAULT_QUESTION
        survey, brief = chart.plan(png, asked)
        started = AI.look(b64, asked, chart.SYSTEM, chart.finish, survey, brief)
    if not started:
        return {"ok": False, "error": _busy_elsewhere() or "The AI is waking up. Paste it again in a few seconds."}
    return {"ok": True, "turn": turn}
