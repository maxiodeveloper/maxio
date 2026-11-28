"""What the pet shows: one bare page (no app chrome) and the small API it talks to.

The page is drawn in a frameless, transparent window owned by pet/shell.py. It polls
/pet/state a few times a second: light enough to leave running all day, and it lets
the core's heartbeat follow what the GPU is doing.
"""

from __future__ import annotations

import json

from fastapi import Request
from fastapi.responses import HTMLResponse, JSONResponse
from nicegui import app

from ..ai.server import installed
from ..state import AI, DESK, IMAGES, SCORE, STUDIO

CHAT_TITLE = "From the core"  # the one chat that holds what was asked through the pet

# Apps on the core's axes, in the positions of the home screen. `path` opens the app's
# screen in a normal window for now; apps without one are drawn faint.
APPS = [
    {"key": "ai", "label": "Private AI", "hint": "Chats, memory, PDFs", "path": "/ai", "at": [1, 0]},
    {"key": "score", "label": "PC Score", "hint": "Measure this rig", "path": "/score", "at": [-1, 0]},
    {"key": "desk", "label": "Trading desk", "hint": "Brief and charts", "path": "/desk", "at": [0, -1]},
    {"key": "studio", "label": "Creative studio", "hint": "Transcripts and images", "path": "/studio", "at": [0, 1]},
    {"key": "guard", "label": "On-chain guard", "hint": "Soon", "path": "", "at": [1.75, 0]},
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
.app.soon, .app.soon:hover { color: var(--ui-faint); cursor: default; font-weight: 500; }
#ask { position: absolute; transform: translateX(-50%); width: min(560px, 60vw); text-align: center; }
#ask input { width: 100%; box-sizing: border-box; background: transparent; border: 0; outline: 0; text-align: center;
  border-bottom: 1px solid rgba(230,235,242,.28); color: var(--ui-text); font: 18px var(--ui-font); padding: 10px 6px;
  text-shadow: 0 0 14px rgba(5,7,11,.9); }
#ask input::placeholder { color: var(--ui-muted); }
#ask input:focus { border-bottom-color: var(--ui-accent); }
#phase { font: 12px var(--ui-mono); color: var(--ui-accent); margin-top: 10px; min-height: 16px; }
/* The answer is free text: no box, no frame, only a soft dark falloff behind the letters. */
#answer { position: absolute; width: min(520px, 34vw); max-height: 64vh; overflow-y: auto; font-size: 16px;
  line-height: 1.65; color: #e9edf4; text-shadow: 0 0 16px rgba(5,7,11,1), 0 0 5px rgba(5,7,11,.95);
  user-select: text; padding-right: 12px; opacity: 0; transition: opacity .3s ease; }
#answer.on { opacity: 1; }
#answer p { margin: 0 0 12px; }
#answer b { color: #fff; font-weight: 600; }
#answer::-webkit-scrollbar { width: 4px; }
#answer::-webkit-scrollbar-thumb { background: rgba(230,235,242,.22); border-radius: 2px; }
#hint { position: fixed; left: 0; right: 0; bottom: 34px; text-align: center; font-size: 12px; color: var(--ui-muted);
  opacity: 0; transition: opacity .4s ease; pointer-events: none; text-shadow: 0 0 10px rgba(5,7,11,.95); }
body.open #hint { opacity: 1; transition-delay: .5s; }
</style></head>
<body>
<div id="dim"></div>
<canvas id="core" aria-label="maxio"></canvas>
<div class="ring" id="ring">
  <div id="ask"><input id="q" type="text" maxlength="2000" autocomplete="off" spellcheck="false"
       placeholder="Ask anything. It stays on this PC."><div id="phase"></div></div>
  <div id="answer"></div>
</div>
<div id="hint">Esc sends maxio back · Ctrl + Space calls it · Not financial advice</div>
<script>window.MAXIO_APPS = __APPS__;</script>
<script src="/assets/pet.js"></script>
</body></html>
"""


def page_html() -> str:
    return PAGE.replace("__APPS__", json.dumps(APPS))


def pet_chat() -> int:
    """The chat that keeps questions asked through the pet (made on first use)."""
    store = AI.store
    for chat in store.chats():
        if chat.title == CHAT_TITLE:
            return chat.id
    return store.new_chat(CHAT_TITLE)


def state() -> dict:
    """What the page needs to behave: whether something is working, and the answer so far."""
    s = AI.snapshot()
    others = [(SCORE.busy, SCORE.phase), (DESK.busy, DESK.phase), (STUDIO.busy, STUDIO.phase),
              (IMAGES.busy, IMAGES.phase)]
    phase = s.phase if s.busy else next((p for busy, p in others if busy), "")
    return {"ready": installed(AI.vram_gb), "stage": s.stage, "busy": bool(s.busy),
            "working": bool(s.busy or any(busy for busy, _ in others)), "phase": phase,
            "partial": s.partial if s.task == "chat" else "", "turn": s.turn, "error": s.error,
            "tps": round(s.last.tokens_per_second, 1) if s.last else 0.0}


@app.get("/pet")
def pet_route() -> HTMLResponse:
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
    if not installed(AI.vram_gb):
        return JSONResponse({"ok": False, "open": "/ai",
                             "error": "Private AI is not set up yet. Open Private AI once to download its model."})
    AI.start()  # does nothing when the engine is already running
    turn = AI.snapshot().turn
    if AI.ask(pet_chat(), question):
        return JSONResponse({"ok": True, "turn": turn})
    snap = AI.snapshot()
    if snap.stage == "error":
        return JSONResponse({"ok": False, "error": snap.error or "The AI engine could not start."})
    # The engine is still loading the model, or finishing another answer: the page asks again shortly.
    return JSONResponse({"ok": False, "wait": True,
                         "error": "Waking up the AI" if snap.stage != "ready" else "Finishing another answer"})
