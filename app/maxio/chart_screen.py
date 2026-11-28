"""Trading desk, part 2: the chart reader screen (/desk/chart).

Paste a screenshot (Ctrl+V), drop an image or pick a file, and the vision model on this
PC explains the chart. Images travel from the page to the app over a localhost POST, not
the websocket, which caps messages at 1 MB; screenshots are shrunk in the page first.
"""

from __future__ import annotations

import base64
import time
from datetime import datetime
from html import escape

from fastapi import Request
from fastapi.responses import JSONResponse
from nicegui import Client, app, ui
from nicegui import run as ng_run

from .desk import chart
from .home import stamp
from .screens import DESK_CSS, _start_js, desk_tabs, head, header, live_html
from .state import AI, TELEMETRY

PENDING: dict[str, bytes] = {}  # client id -> the image its page just sent

CHART_CSS = """
.ch-head .t-h1 { margin-top: 8px; }
.ch-sub { font-size: 14px; color: var(--ui-muted); margin-top: 8px; }
.ch-body { flex: 1; min-height: 0; display: grid; grid-template-columns: 520px 1fr; gap: 36px; margin-top: 26px; }
.ch-left { display: flex; flex-direction: column; gap: 14px; }
.ch-drop { width: 520px; height: 340px; border: 1px dashed var(--ui-line-2); border-radius: 16px; display: flex;
  align-items: center; justify-content: center; overflow: hidden; cursor: pointer; background: rgba(255,255,255,.015);
  transition: border-color .15s, background .15s; }
.ch-drop:hover, .ch-drop.over { border-color: var(--ui-accent); background: rgba(247,128,30,.04); }
.ch-drop img { max-width: 100%; max-height: 100%; display: block; }
.ch-hint { text-align: center; color: var(--ui-muted); font-size: 14px; line-height: 1.8; padding: 0 40px; }
.ch-hint b { color: var(--ui-text); font-weight: 500; }
.ch-hint kbd { font: 12px var(--ui-mono); border: 1px solid var(--ui-line-2); border-radius: 6px; padding: 1px 6px;
  color: var(--ui-text-2); }
.ch-ask { display: flex; gap: 10px; align-items: center; border: 1px solid var(--ui-line-2); background: var(--ui-raise);
  border-radius: 16px; padding: 8px 8px 8px 14px; }
.ch-ask .q-field { flex: 1; }
.ch-ask .q-field__control { background: transparent !important; height: 36px; min-height: 36px; padding: 0; }
.ch-ask .q-field__control:before, .ch-ask .q-field__control:after { display: none; }
.ch-ask .q-field__native { color: var(--ui-text) !important; font: 14.5px var(--ui-font); }
.ch-answer { min-height: 0; overflow-y: auto; padding-right: 10px; font-size: 14.5px; line-height: 1.65; color: #d6dce6; }
.ch-answer .nicegui-markdown p { margin: 0 0 12px; }
.ch-answer .nicegui-markdown strong { color: var(--ui-text); font-weight: 600; }
.ch-answer .nicegui-markdown em { color: var(--ui-faint); font-size: 12.5px; font-style: normal; }
.ch-empty { color: var(--ui-faint); font-size: 14px; line-height: 1.7; }
.ch-hist { display: flex; flex-direction: column; margin-top: 6px; max-height: 300px; overflow-y: auto; }
.ch-row { display: flex; gap: 8px; align-items: flex-start; padding: 10px 0; border-bottom: 1px solid var(--ui-line);
  cursor: pointer; }
.ch-row:last-child { border-bottom: 0; }
.ch-row .t { flex: 1; min-width: 0; font-size: 13px; color: var(--ui-text-2); line-height: 1.4; }
.ch-row .t small { display: block; font: 11px var(--ui-mono); color: var(--ui-faint); margin-bottom: 2px; }
.ch-row:hover .t, .ch-row.on .t { color: var(--ui-text); }
.ch-row:hover .xbtn { opacity: 1; }
"""

# Paste, drop and pick all end in send(): shrink in the page, POST to the app, then tell the
# page's Python side that an image is waiting. Text pasted into the question box is left alone.
CHART_JS = """
<script>
window.maxioChart = (function () {
  const MAX = %(max)d;
  function send(file) {
    if (!file || !file.type || !file.type.startsWith('image/')) return;
    const url = URL.createObjectURL(file), img = new Image();
    img.onload = () => {
      const s = Math.min(1, MAX / Math.max(img.width, img.height));
      const c = document.createElement('canvas');
      c.width = Math.round(img.width * s); c.height = Math.round(img.height * s);
      c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
      URL.revokeObjectURL(url);
      c.toBlob(blob => fetch('/desk/chart/image/%(client)s', {method: 'POST', body: blob,
        headers: {'Content-Type': 'application/octet-stream'}})
        .then(r => { if (r.ok) emitEvent('chart_image'); }), 'image/png');
    };
    img.onerror = () => { URL.revokeObjectURL(url); emitEvent('chart_bad'); };
    img.src = url;
  }
  const zone = () => document.querySelector('.ch-drop');
  document.addEventListener('paste', e => {
    for (const it of (e.clipboardData && e.clipboardData.items) || []) {
      if (it.type.startsWith('image/')) { e.preventDefault(); send(it.getAsFile()); return; }
    }
  });
  document.addEventListener('dragover', e => { e.preventDefault(); zone() && zone().classList.add('over'); });
  document.addEventListener('dragleave', () => zone() && zone().classList.remove('over'));
  document.addEventListener('drop', e => {
    e.preventDefault(); zone() && zone().classList.remove('over');
    send(e.dataTransfer && e.dataTransfer.files[0]);
  });
  function pick() {
    const i = document.createElement('input');
    i.type = 'file'; i.accept = 'image/png,image/jpeg,image/webp';
    i.onchange = () => send(i.files[0]);
    i.click();
  }
  return {pick, send};
})();
</script>
"""


@app.post("/desk/chart/image/{client_id}")
async def receive_image(client_id: str, request: Request) -> JSONResponse:
    """A page's image arrives here. Only an open window of this app knows its client id, and
    the octet-stream body makes browsers ask first (CORS preflight), which nothing grants."""
    if client_id not in Client.instances:
        return JSONResponse({"ok": False}, status_code=404)
    body = await request.body()
    if not body or len(body) > chart.MAX_BYTES:
        return JSONResponse({"ok": False}, status_code=413)
    PENDING[client_id] = body
    return JSONResponse({"ok": True})


def first_line(answer: str) -> str:
    """A short label for the history list: the Pattern paragraph, else the first line."""
    lines = [ln for ln in answer.splitlines() if ln.strip()]
    pick = next((ln for ln in lines if ln.lower().lstrip("*# ").startswith("pattern")), lines[0] if lines else "")
    text = pick.replace("**", "").strip()
    if text.lower().startswith("pattern"):
        text = text.split(":", 1)[-1].strip()
    return text[:78].rstrip() + ("…" if len(text) > 78 else "")


@ui.page("/desk/chart")
def chart_page() -> None:
    head()
    ui.add_head_html(f"<style>{DESK_CSS}{CHART_CSS}</style>")
    client = ui.context.client
    ui.add_body_html(CHART_JS % {"max": chart.MAX_SIDE, "client": client.id})
    TELEMETRY.start()
    model = AI.vision_model
    size_gb = (model.file.size + (model.mmproj.size if model.mmproj else 0)) / 1e9
    state = {"png": None, "b64": None, "question": "", "turn": None, "started": 0.0, "id": None,
             "shown": None, "side": None}

    with ui.element("div").classes("mx-shell"):
        with ui.element("div").classes("mx-stage"):
            ui.html("<canvas id='mx-art' class='art' aria-hidden='true'></canvas>", sanitize=False)
            live = header("trading")
            with ui.element("div").classes("dk-main"):
                ui.html(desk_tabs("chart"), sanitize=False)
                ui.html("<div class='ch-head'><div class='t-label'>Chart reader</div>"
                        "<div class='t-h1'>Paste a chart. Get the read.</div>"
                        "<div class='ch-sub'>Trend, pattern, support and resistance, explained by the AI on this "
                        "PC. The screenshot never leaves it.</div></div>", sanitize=False)
                with ui.element("div").classes("ch-body"):
                    with ui.element("div").classes("ch-left"):
                        drop = ui.html("", sanitize=False).classes("ch-drop")
                        with ui.element("div").classes("ch-ask"):
                            question = ui.input(placeholder="Explain this chart, or ask something specific") \
                                .props("borderless")
                            read_btn = ui.button("Read chart", color=None).props("flat no-caps").classes("mxq hot")
                    with ui.element("div").classes("ch-answer"):
                        phase = ui.html("", sanitize=False)
                        answer = ui.markdown("")
                        meta = ui.html("", sanitize=False)
            with ui.element("div").classes("dk-side"):
                with ui.element("div"):
                    ui.html("<div class='t-label' style='margin-bottom:8px'>Vision model</div>", sanitize=False)
                    side = ui.html("", sanitize=False)
                    get_btn = ui.button(f"Download ({size_gb:.1f} GB, once)", color=None) \
                        .props("flat no-caps").classes("mxq hot").style("margin-top:14px")
                with ui.element("div"):
                    ui.html("<div class='t-label'>Recent readings</div>", sanitize=False)
                    hist = ui.element("div").classes("ch-hist")
                ui.html("<div style='font-size:12px;color:var(--ui-faint);line-height:1.5'>Readings stay on this "
                        "PC. Not financial advice: maxio describes the chart, it never tells you to buy or sell, "
                        "and it can misread a chart. Check the levels yourself.</div>", sanitize=False)

    # ---- rendering -------------------------------------------------------------
    def render_drop() -> None:
        if state["b64"]:
            drop.set_content(f"<img src='data:image/png;base64,{state['b64']}' alt='Chart screenshot'>")
        else:
            drop.set_content("<div class='ch-hint'><b>Paste a chart screenshot</b> with <kbd>Ctrl</kbd> + <kbd>V</kbd>"
                             "<br>or drop an image here, or click to choose a file.<br>"
                             "<span class='faint'>PNG, JPG or WebP from any exchange or charting site.</span></div>")

    def render_side() -> None:
        s = AI.snapshot()
        ready = AI.vision_ready()
        if ready:
            html = (f"<div style='font-size:14px'>{escape(model.label)}</div><div class='dk-meta' style='margin-top:4px'>"
                    "Installed. Loads in seconds, then hands the GPU back to chat.</div>")
        elif s.vision_stage == "downloading":
            pct = s.vision_done / s.vision_total * 100 if s.vision_total else 0
            html = (f"<div style='font-size:14px'>Downloading {escape(model.label)}…</div>"
                    f"<div class='dk-meta' style='margin-top:4px'>{s.vision_done / 1e9:.2f} of "
                    f"{(s.vision_total or 0) / 1e9:.2f} GB</div><div class='bar'><i style='width:{pct:.0f}%'></i></div>")
        else:
            html = ("<div style='font-size:14px;color:var(--ui-text-2);line-height:1.55'>Reading charts needs a "
                    f"vision model, {escape(model.label)}. It downloads once, then works offline.</div>")
        if s.vision_stage == "error":
            html += f"<div class='warn' style='font-size:12px;margin-top:8px'>{escape(s.vision_error)}</div>"
        side.set_content(html)
        get_btn.set_visibility(not ready and s.vision_stage != "downloading")
        read_btn.set_enabled(ready and state["b64"] is not None and not s.busy)
        read_btn.set_text("Reading…" if state["turn"] is not None else "Read chart")

    def render_hist() -> None:
        now = datetime.now().astimezone()
        hist.clear()
        entries = chart.recent(12)
        with hist:
            if not entries:
                ui.html("<div class='faint' style='font-size:13px;padding:10px 0'>Nothing yet.</div>", sanitize=False)
            for e in entries:
                with ui.element("div").classes("ch-row" + (" on" if e["id"] == state["id"] else "")) as row:
                    ui.html(f"<div class='t'><small>{escape(stamp(e['at'], now))} · {e['seconds']:.0f} s</small>"
                            f"{escape(first_line(e['answer']))}</div>", sanitize=False)
                    x = ui.button("×", color=None).props("flat dense").classes("xbtn")
                    x.on("click.stop", lambda _, rid=e["id"]: remove(rid))
                row.on("click", lambda _, entry=e: open_entry(entry))

    def render_empty() -> None:
        phase.set_content("" if state["b64"] else
                          "<div class='ch-empty'>The read appears here: what the chart shows, the clearest pattern, "
                          "key support and resistance from the price axis, and what visible indicators say.</div>")

    def meta_for(e: dict) -> str:
        return (f"<div class='meta'><span class='tps'>{e['tps']:.1f} tok/s</span><span>{e['seconds']:.1f} s</span>"
                f"<span>{escape(e['model'])} on this PC</span></div>")

    def open_entry(e: dict) -> None:
        if state["turn"] is not None:
            return
        state.update(id=e["id"], b64=chart.image_b64(e["id"]), png=None, question=e["question"])
        question.value = "" if e["question"] == chart.DEFAULT_QUESTION else e["question"]
        render_drop()
        phase.set_content("")
        answer.set_content(e["answer"])
        meta.set_content(meta_for(e))
        render_hist()
        render_side()

    def remove(rid: str) -> None:
        chart.delete(rid)
        if state["id"] == rid:
            state["id"] = None
        render_hist()

    # ---- actions --------------------------------------------------------------
    async def on_image(_=None) -> None:
        data = PENDING.pop(client.id, None)
        if data is None or state["turn"] is not None:
            return
        try:
            b64, png = await ng_run.io_bound(chart.prepare, data)
        except ValueError as exc:
            ui.notify(str(exc))
            return
        state.update(b64=b64, png=png, id=None)
        render_drop()
        answer.set_content("")
        meta.set_content("")
        render_empty()
        render_hist()
        render_side()
        if AI.vision_ready() and not AI.snapshot().busy:
            read()  # pasting a chart is asking to read it

    def read() -> None:
        if not state["b64"] or state["turn"] is not None:
            return
        q = (question.value or "").strip() or chart.DEFAULT_QUESTION
        turn = AI.snapshot().turn
        if state["png"] is None:  # reading a saved chart again
            state["png"] = base64.b64decode(state["b64"])
        survey, brief = chart.plan(state["png"], q)  # measures the candles, ~20 ms
        if not AI.look(state["b64"], q, chart.SYSTEM, chart.finish, survey, brief):
            ui.notify("The AI is busy with another answer. Try again in a moment.")
            return
        state.update(turn=turn, question=q, started=time.monotonic(), id=None, shown=None)
        answer.set_content("")
        meta.set_content("")
        render_side()

    def on_leave() -> None:
        PENDING.pop(client.id, None)

    drop.on("click", lambda: ui.run_javascript("maxioChart.pick()"))
    ui.on("chart_image", on_image)
    ui.on("chart_bad", lambda: ui.notify("That file is not an image maxio can read (use PNG, JPG or WebP)"))
    read_btn.on_click(read)
    question.on("keydown.enter", read)
    get_btn.on_click(lambda: (AI.install_vision(), render_side()))
    client.on_disconnect(on_leave)
    render_drop()
    render_empty()
    render_hist()
    render_side()

    def tick() -> None:
        s = AI.snapshot()
        live.set_content(live_html())
        side_key = (s.vision_stage, s.vision_done * 200 // s.vision_total if s.vision_total else 0, s.busy,
                    state["turn"], state["b64"] is not None)
        if side_key != state["side"]:
            state["side"] = side_key
            render_side()
        if state["turn"] is None:
            return
        if s.turn == state["turn"]:  # still reading
            shown = (s.phase, len(s.partial))
            if shown != state["shown"]:
                state["shown"] = shown
                label = s.phase if s.phase and s.phase != "Writing" else ("" if s.partial else "Thinking")
                phase.set_content(f"<div class='phase' style='margin:0 0 12px'>{escape(label)}…</div>" if label else "")
                answer.set_content(s.partial)
            return
        state["turn"] = None
        phase.set_content("")
        if s.error:
            answer.set_content("")
            meta.set_content(f"<div class='warn' style='font-size:13px'>{escape(s.error)}</div>")
        else:
            took = time.monotonic() - state["started"]
            tps = s.last.tokens_per_second if s.last else 0.0
            entry = chart.save(state["png"], state["question"], s.partial, model.label, took, tps)
            state["id"] = entry["id"]
            answer.set_content(s.partial)
            meta.set_content(meta_for(entry))
            render_hist()
        render_side()

    ui.timer(0.25, tick)
    ui.timer(0.05, lambda: ui.run_javascript(_start_js("trading")), once=True)
