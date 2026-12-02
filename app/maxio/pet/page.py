"""What the pet shows: one bare page (no app chrome) and the small API it talks to.

The page is drawn in a frameless, transparent window owned by pet/shell.py. It polls
/pet/state a few times a second: light enough to leave running all day, and it lets
the core's heartbeat follow what the GPU is doing.
"""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import Request
from fastapi.responses import HTMLResponse, JSONResponse
from nicegui import app

from ..ai.catalog import pick_model
from ..ai.server import installed
from ..state import AI, DESK, GUARD, IMAGES, SCORE, STUDIO, TELEMETRY, UPDATE, UPSCALE
from . import apps, router, voice
from .context import Context
from .. import settings
from ..points.ledger import LEDGER
from ..desk import store as desk_store

CHAT_TITLE = "From the core"  # the one chat that holds what was asked through the pet
CONTEXT = Context()  # the tool the window in front calls for, in memory only

# Apps on the core's axes, in the positions of the home screen. `path` opens the app's
# screen in a normal window for now; apps without one are drawn faint.
APPS = [
    {"key": "ai", "label": "Private AI", "hint": "Chats, memory, PDFs", "path": "/ai", "at": [1, 0]},
    {"key": "score", "label": "PC Score", "hint": "Measure this rig", "path": "/score", "at": [-1, 0]},
    {"key": "desk", "label": "Trading desk", "hint": "Brief and charts", "path": "/desk", "at": [0, -1]},
    {"key": "studio", "label": "Creative studio", "hint": "Transcripts and images", "path": "/studio", "at": [0, 1]},
    {"key": "guard", "label": "On-chain guard", "hint": "Approvals, signing", "path": "pet", "at": [1.75, 0]},
    {"key": "earn", "label": "Earn mode", "hint": "Later", "path": "", "at": [-1.75, 0]},
]

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>maxio</title>
<link rel="stylesheet" href="/assets/ui/ui.css">
<style>
html, body { margin: 0; height: 100%; background: transparent !important; overflow: hidden; user-select: none;
  font-family: var(--ui-font); color: var(--ui-text); }
#dim { position: fixed; inset: 0; opacity: 0; transition: opacity .45s ease; pointer-events: none;
  background: radial-gradient(ellipse at center, rgba(5,7,11,.88) 0%, rgba(5,7,11,.84) 45%, rgba(5,7,11,.72) 100%); }
body.open #dim { opacity: 1; }
canvas#core { position: fixed; inset: 0; width: 100%; height: 100%; display: block; cursor: pointer; }
.ring { position: fixed; inset: 0; pointer-events: none; opacity: 0; transition: opacity .35s ease; }
body.open .ring { opacity: 1; transition-delay: .3s; }
body.open .ring > * { pointer-events: auto; }
.app { position: absolute; transform: translate(-50%, -50%); text-align: center; cursor: pointer; white-space: nowrap;
  color: var(--ui-text); font-size: 15px; font-weight: 600; text-shadow: 0 0 18px rgba(5,7,11,.95), 0 0 6px rgba(5,7,11,.9); }
.app small { display: block; font-size: 12px; font-weight: 400; color: var(--ui-muted); margin-top: 3px; }
.app:hover { color: var(--ui-heat-4); }
#ring .app { display: none; }  /* one input: nobody has to pick a feature first */
.app.soon, .app.soon:hover { color: var(--ui-faint); cursor: default; font-weight: 500; }
#ask { position: absolute; transform: translateX(-50%); width: min(560px, 60vw); text-align: center; }
#ask input { width: 100%; box-sizing: border-box; background: transparent; border: 0; outline: 0; text-align: center;
  border-bottom: 1px solid rgba(230,235,242,.28); color: var(--ui-text); font: 18px var(--ui-font); padding: 10px 6px;
  text-shadow: 0 0 14px rgba(5,7,11,.9); }
#ask input::placeholder { color: var(--ui-muted); }
#ask input:focus { border-bottom-color: var(--ui-accent); }
#phase { font: 12px var(--ui-mono); color: var(--ui-accent); margin-top: 10px; min-height: 16px; }
#setup { display: none; margin-top: 10px; font-size: 14px; line-height: 1.5; color: var(--ui-text);
  text-shadow: 0 0 12px rgba(5,7,11,.95); max-width: 400px; }
#setup .get { color: var(--ui-heat-4); cursor: pointer; font-weight: 600; white-space: nowrap; }
#setup .get:hover { text-decoration: underline; }
#mic { display: inline-block; margin-top: 8px; font-size: 12px; color: var(--ui-muted); cursor: pointer;
  text-shadow: 0 0 10px rgba(5,7,11,.95); }
#mic:hover, #mic.on { color: var(--ui-heat-4); }
/* The answer is free text: no box, no frame, only a soft dark falloff behind the letters. */
#answer { position: absolute; width: min(520px, 34vw); max-height: 64vh; overflow-y: auto; font-size: 16px;
  line-height: 1.65; color: #e9edf4; text-shadow: 0 0 16px rgba(5,7,11,1), 0 0 5px rgba(5,7,11,.95);
  user-select: text; padding-right: 12px; opacity: 0; transition: opacity .3s ease; }
#answer.on { opacity: 1; }
#answer p { margin: 0 0 12px; }
#answer b { color: #fff; font-weight: 600; }
#answer i { font-style: normal; font-size: 13px; color: var(--ui-muted); }
#answer .title { font: 500 11px var(--ui-mono); letter-spacing: .08em; text-transform: uppercase; color: var(--ui-muted); margin-bottom: 10px; }
#answer .big { font: 250 96px/1 var(--ui-font); letter-spacing: -0.045em; margin: 0 0 14px;
  background: linear-gradient(90deg, #e2445c, #f7801e 45%, #ffd25a 80%, #fff4d4); -webkit-background-clip: text;
  background-clip: text; color: transparent; text-shadow: none; filter: drop-shadow(0 0 14px rgba(5,7,11,.9)); }
#answer .acts { display: flex; flex-wrap: wrap; gap: 18px; margin-top: 16px; }
#answer .act { color: var(--ui-accent); cursor: pointer; font-size: 14px; font-weight: 500; }
#answer .act:hover { color: #fff; }
#answer img { display: block; max-width: 100%; max-height: 56vh; border-radius: 14px; margin-bottom: 12px;
  box-shadow: 0 0 60px rgba(5,7,11,.9); }
#answer::-webkit-scrollbar { width: 4px; }
#answer::-webkit-scrollbar-thumb { background: rgba(230,235,242,.22); border-radius: 2px; }
#hint { position: fixed; left: 0; right: 0; bottom: 34px; text-align: center; font-size: 12px; color: var(--ui-muted);
  opacity: 0; transition: opacity .4s ease; pointer-events: none; text-shadow: 0 0 10px rgba(5,7,11,.95); }
body.open #hint { opacity: 1; transition-delay: .5s; }
/* An offer from the window in front ("Read this chart?"), under the idle core and under the open input. */
#offer { position: fixed; left: 0; right: 0; bottom: 6px; text-align: center; font: 600 12px var(--ui-font);
  color: var(--ui-heat-4); text-shadow: 0 0 8px rgba(5,7,11,1), 0 0 3px rgba(5,7,11,1); display: none; }
#offer span, #offerchip span { cursor: pointer; }
#offer span:hover, #offerchip span:hover { color: #fff; }
#offer .x, #offerchip .x { color: var(--ui-muted); font-weight: 400; margin-left: 6px; }
body.open #offer { display: none !important; }
#offerchip { display: none; margin-top: 8px; font-size: 13px; color: var(--ui-heat-4); text-shadow: 0 0 10px rgba(5,7,11,.95); }
</style></head>
<body>
<div id="dim"></div>
<canvas id="core" aria-label="maxio"></canvas>
<div id="offer"><span class="go"></span><span class="x" title="Not for this window">×</span></div>
<div class="ring" id="ring">
  <div id="ask"><input id="q" type="text" maxlength="2000" autocomplete="off" spellcheck="false"
       placeholder="Ask, paste or drop anything. / for commands"><div id="phase"></div>
       <div id="setup"></div>
       <div id="offerchip"><span class="go"></span><span class="x" title="Not for this window">×</span></div>
       <div id="mic" title="The microphone is on only while you speak">Speak · F2</div></div>
  <div id="answer"></div>
</div>
<div id="hint">Esc sends maxio back · Ctrl + Space calls it · Not financial advice</div>
<script>window.MAXIO_APPS = __APPS__; window.MAXIO_COMMANDS = __COMMANDS__;</script>
<script src="/assets/pet.js"></script>
</body></html>
"""


def page_html() -> str:
    # The script's address changes whenever the file does, so an updated maxio never runs a cached copy.
    script = Path(__file__).resolve().parents[1] / "assets" / "pet.js"
    stamp = int(script.stat().st_mtime) if script.exists() else 0
    commands = [[name, what] for name, _, what in router.COMMANDS]
    return (PAGE.replace("__APPS__", json.dumps(APPS)).replace("__COMMANDS__", json.dumps(commands))
            .replace('src="/assets/pet.js"', f'src="/assets/pet.js?v={stamp}"'))


def pet_chat() -> int:
    """The chat that keeps questions asked through the pet (made on first use)."""
    store = AI.store
    for chat in store.chats():
        if chat.title == CHAT_TITLE:
            return chat.id
    return store.new_chat(CHAT_TITLE)


_calls = {"n": 0}


def state() -> dict:
    """What the page needs to behave: whether something is working, and the answer so far."""
    s = AI.snapshot()
    others = [(GUARD.busy, GUARD.phase), (SCORE.busy, SCORE.phase), (DESK.busy, DESK.phase), (STUDIO.busy, STUDIO.phase),
              (IMAGES.busy, IMAGES.phase), (UPSCALE.busy, UPSCALE.phase)]
    phase = s.phase if s.busy else next((p for busy, p in others if busy), "")
    fetching = s.stage in ("engine", "model")  # the one-time download of the AI engine and model
    offered = UPDATE.offered()
    pct = int(100 * s.done / s.total) if s.total else 0
    load = TELEMETRY.latest()
    failed = SCORE.error or DESK.error or STUDIO.error or IMAGES.error or UPSCALE.error
    return {"ready": installed(AI.vram_gb), "stage": s.stage, "busy": bool(s.busy),
            "working": bool(s.busy or fetching or any(busy for busy, _ in others)), "phase": phase,
            "fetching": fetching, "pct": pct, "need_gb": round(pick_model(AI.vram_gb).file.size / 1e9, 1),
            "setup_error": s.error if s.stage == "error" else "",
            # how hard the graphics card is working right now, 0 to 1: the heartbeat follows it
            "gpu": round(min(max((load.gpu_pct if load else 0.0) / 100, 0.0), 1.0), 2),
            "partial": s.partial, "turn": s.turn, "error": s.error, "failed": failed,
            # a brief nobody has opened yet: the idle core ripples gold until the desk is looked at
            "news": "" if DESK.busy else desk_store.unread(),
            # a newer maxio the user has not answered yet: the pet brings it up with its change log
            "update": offered.version if offered else "", "update_status": UPDATE.status if UPDATE.release else "",
            "call": _calls["n"],  # goes up when maxio is started again while the pet is already here
            # the tool the window in front calls for ("Read this chart?"), shown under the idle core
            "offer": _offer(),
            "image": IMAGES.result_id, "tps": round(s.last.tokens_per_second, 1) if s.last else 0.0}


def _offer() -> dict | None:
    offer = CONTEXT.current()
    return {"kind": offer.kind, "say": offer.say, "command": offer.command} if offer else None


@app.post("/pet/context")
async def pet_context_route(request: Request) -> JSONResponse:
    """The shell says which window is in front. JSON only, so an ordinary web page cannot post here."""
    if request.headers.get("content-type", "").split(";")[0].strip() != "application/json":
        return JSONResponse({"ok": False}, status_code=415)
    try:
        body = await request.json()
        title, exe = str(body.get("title", "")), str(body.get("exe", ""))
    except (ValueError, AttributeError):
        return JSONResponse({"ok": False}, status_code=400)
    CONTEXT.enabled = bool(settings.get("context_offers"))
    CONTEXT.report(title, exe)
    return JSONResponse({"ok": True, "offer": _offer()})


@app.post("/pet/offer")
def pet_offer_route() -> JSONResponse:
    """The user took the offer or waved it away: not again for this window."""
    CONTEXT.settle()
    return JSONResponse({"ok": True})


@app.get("/pet")
def pet_route() -> HTMLResponse:
    TELEMETRY.start()  # GPU load for the heartbeat
    return HTMLResponse(page_html(), headers={"Cache-Control": "no-store"})


@app.get("/pet/state")
def pet_state_route() -> JSONResponse:
    return JSONResponse(state(), headers={"Cache-Control": "no-store"})


@app.post("/pet/ask")
async def pet_ask_route(request: Request) -> JSONResponse:
    try:
        question = str((await request.json()).get("question", "")).strip()[:2000]
    except (ValueError, AttributeError):
        question = ""
    if not question:
        return JSONResponse({"ok": False, "error": "Type a question first."}, status_code=400)
    guarded = apps.guard_input(question)  # an address, something to sign, or a secret: never goes to the AI
    if guarded is not None:
        return JSONResponse(guarded)
    return JSONResponse(dispatch(question))


def _sort_with_ai(prompt: str) -> str | None:
    """One word from the chat model, but only when it is awake and free: working out what a
    sentence is for must never make anyone wait for a model to load."""
    snap = AI.snapshot()
    if snap.stage != "ready" or snap.busy:
        return None
    with AI.borrow(timeout=3) as server:
        if server is None:
            return None
        try:
            return server.chat([{"role": "user", "content": prompt}], max_tokens=3, temperature=0).text
        except Exception:
            return None


def dispatch(question: str) -> dict:
    """The one input: a /command, or a sentence the router (and, when unsure, the AI) sorts."""
    cmd = router.command(question)
    if cmd and cmd[0] == "?":
        return {"ok": False, "error": f"I do not know {cmd[1][:20]}. Type /help to see what I understand."}
    kind, words = (cmd[0][1:], cmd[1]) if cmd else router.route(question, _sort_with_ai)
    chat = pet_chat()
    if kind == "pdf" and not cmd and AI.store.chunks(chat):
        kind = "chat"  # a PDF is already attached to this chat: the sentence is about that one
    if kind == "help":
        return {"ok": True, "panel": "help"}
    if kind == "update":
        UPDATE.check()
        return {"ok": True, "panel": "update"}
    if kind == "guard" and words:
        return apps.guard_input(words) or {"ok": True, "panel": "guard"}
    if kind in ("brief", "score", "guard", "points"):
        return {"ok": True, "panel": {"brief": "desk"}.get(kind, kind)}
    if kind in ("pdf", "transcribe", "upscale"):  # the page opens the file dialog, then sends the file on
        pick, action = {"pdf": ("pdf", "ai.pdf"), "transcribe": ("audio", "studio.transcribe"),
                        "upscale": ("media", "studio.upscale")}[kind]
        return {"ok": True, "pick": pick, "do": action}
    if kind == "chart":  # the chart that was on screen when the pet was called
        return apps.do("chart", chat, text=words)
    if kind == "image":
        if not words:
            return {"ok": False, "error": "Say what to paint, for example: /image a red fox in the snow"}
        before = IMAGES.result_id  # the page shows the picture once this id changes
        return {**apps.do("image", chat, text=words), "painting": True, "before": before}
    if not installed(AI.vram_gb):
        return {"ok": False, "error": "I need my AI model first. Choose Download now below."}
    AI.start()  # does nothing when the engine is already running
    turn = AI.snapshot().turn
    if AI.ask(chat, question):
        return {"ok": True, "turn": turn}
    snap = AI.snapshot()
    if snap.stage == "error":
        return {"ok": False, "error": snap.error or "The AI engine could not start."}
    # The engine is still loading the model, or finishing another answer: the page asks again shortly.
    return {"ok": False, "wait": True,
            "error": "Waking up the AI" if snap.stage != "ready" else "Finishing another answer"}


@app.get("/pet/app/{key}")
def pet_app_route(key: str) -> JSONResponse:
    panel = apps.panel(key)
    if panel is None:
        return JSONResponse({"error": "No such app"}, status_code=404)
    if key == "desk" and not DESK.busy:
        if desk_store.unread():
            LEDGER.earn("brief")  # reading a fresh brief earns points, once a day
        desk_store.mark_seen()
    return JSONResponse(panel, headers={"Cache-Control": "no-store"})


@app.post("/pet/do")
async def pet_do_route(request: Request) -> JSONResponse:
    try:
        body = await request.json()
        action, path, text = str(body.get("id", "")), str(body.get("path", "")), str(body.get("text", ""))
        if action == "update.install":  # the installer replaces the files, so maxio has to close
            reply = apps.do(action, pet_chat())
            if reply.get("quit"):
                import threading
                threading.Timer(1.0, app.shutdown).start()
            return JSONResponse(reply)
    except (ValueError, AttributeError):
        return JSONResponse({"ok": False, "error": "Bad request"}, status_code=400)
    return JSONResponse(apps.do(action, pet_chat(), path, text))


@app.post("/pet/chart")
async def pet_chart_route(request: Request, q: str = "") -> JSONResponse:
    """A screenshot pasted onto the pet. The octet-stream body keeps other web pages from posting here."""
    data = await request.body()
    if not data or len(data) > 25_000_000:
        return JSONResponse({"ok": False, "error": "That image is missing or larger than 25 MB."}, status_code=413)
    return JSONResponse(apps.read_chart(data, q[:500]))


@app.post("/pet/screen")
async def pet_screen_route(request: Request) -> JSONResponse:
    """The shell sends the screen as it looked just before the pet opened. Kept in memory for 3 minutes."""
    data = await request.body()
    if not data or len(data) > 40_000_000:
        return JSONResponse({"ok": False}, status_code=413)
    apps.remember_screen(data)
    return JSONResponse({"ok": True})


@app.post("/pet/listen")
def pet_listen_route() -> JSONResponse:
    """Open the microphone for one sentence (the user pressed Speak) and say what it asks for."""
    return JSONResponse(voice.listen())


@app.post("/pet/call")
def pet_call_route() -> JSONResponse:
    """maxio was started a second time: the pet that is already here comes out instead."""
    _calls["n"] += 1
    return JSONResponse({"ok": True})
