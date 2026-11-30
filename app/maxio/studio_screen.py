"""Creative studio (/studio). First tool: turn a recording into a transcript and a summary."""

from __future__ import annotations

import os
import sys
from datetime import datetime
from html import escape
from pathlib import Path

from nicegui import app, ui

from .home import stamp
from .images_screen import tabs_html
from .screens import DESK_CSS, _start_js, head, header, live_html
from .state import STUDIO, TELEMETRY
from .studio import speech

STUDIO_CSS = """
.cs-main { position: absolute; left: 60px; top: 92px; width: 960px; height: 790px; display: flex; flex-direction: column; }
.cs-sub { font-size: 14px; color: var(--ui-muted); margin-top: 8px; }
.cs-pick { display: flex; gap: 10px; align-items: center; margin-top: 22px; border: 1px solid var(--ui-line-2);
  background: var(--ui-raise); border-radius: 16px; padding: 8px 8px 8px 14px; }
.cs-pick .q-field { flex: 1; }
.cs-pick .q-field__control { background: transparent !important; height: 36px; min-height: 36px; padding: 0; }
.cs-pick .q-field__control:before, .cs-pick .q-field__control:after { display: none; }
.cs-pick .q-field__native { color: var(--ui-text) !important; font: 14.5px var(--ui-font); }
.cs-opts { display: flex; gap: 26px; align-items: center; margin-top: 14px; font-size: 13.5px; color: var(--ui-text-2); }
.cs-opts .q-toggle__label { font-size: 13.5px; color: var(--ui-text-2); }
.cs-opts .q-field__native, .cs-opts .q-field__marginal { color: var(--ui-text-2) !important; font-size: 13.5px; }
.cs-chip { font: 500 12px var(--ui-mono); padding: 6px 12px; border-radius: 999px; border: 1px solid var(--ui-line-2);
  color: var(--ui-muted); cursor: pointer; user-select: none; }
.cs-chip.on { border-color: var(--ui-accent); color: var(--ui-text); background: rgba(247,128,30,.08); }
.cs-state { margin-top: 18px; min-height: 44px; }
.cs-result { flex: 1; min-height: 0; display: grid; grid-template-columns: 1fr 1fr; gap: 36px; margin-top: 8px; }
.cs-col { min-height: 0; display: flex; flex-direction: column; }
.cs-scroll { flex: 1; min-height: 0; overflow-y: auto; padding-right: 10px; font-size: 14px; line-height: 1.65; color: #d6dce6; }
.cs-scroll .nicegui-markdown p { margin: 0 0 12px; }
.cs-scroll .nicegui-markdown :is(ul, ol) { margin: 0 0 12px 1.2em; }
.cs-scroll .nicegui-markdown strong { color: var(--ui-text); font-weight: 600; }
.cs-para { margin: 0 0 14px; }
.cs-para small { font: 11px var(--ui-mono); color: var(--ui-accent); margin-right: 8px; }
.cs-side { position: absolute; left: 1070px; top: 200px; width: 334px; display: flex; flex-direction: column; gap: 26px; }
.cs-hist { display: flex; flex-direction: column; margin-top: 6px; max-height: 330px; overflow-y: auto; }
.cs-row { display: flex; gap: 8px; align-items: flex-start; padding: 10px 0; border-bottom: 1px solid var(--ui-line); cursor: pointer; }
.cs-row:last-child { border-bottom: 0; }
.cs-row .t { flex: 1; min-width: 0; font-size: 13px; color: var(--ui-text-2); line-height: 1.4; overflow: hidden;
  text-overflow: ellipsis; white-space: nowrap; }
.cs-row .t small { display: block; font: 11px var(--ui-mono); color: var(--ui-faint); margin-bottom: 2px; }
.cs-row:hover .t, .cs-row.on .t { color: var(--ui-text); }
.cs-row:hover .xbtn { opacity: 1; }
"""

SUMMARY_LANGUAGES = ["English", "Spanish", "Portuguese", "French", "German", "Italian", "Dutch", "Russian", "Turkish",
                     "Arabic", "Hindi", "Chinese", "Japanese", "Korean", "Vietnamese", "Thai", "Indonesian"]
SUMMARY_CHOICES = {**{name: f"Summary in {name}" for name in SUMMARY_LANGUAGES}, "": "No summary"}


def documents_dir() -> Path:
    out = Path.home() / "Documents" / "maxio"
    out.mkdir(parents=True, exist_ok=True)
    return out


def export_text(t: speech.Transcript) -> str:
    lines = [t.name, f"{speech.clock(t.audio_seconds)} · language {t.language} · {t.model} · "
                     "transcribed on this PC by maxio"]
    if t.summary:
        lines += ["", "SUMMARY", "", t.summary]
    return "\n".join(lines + ["", "TRANSCRIPT", "", speech.as_text(t.segments), ""])


def duration_label(seconds: float) -> str:
    m = round(seconds / 60)
    return f"{m // 60} h {m % 60} min" if m >= 60 else f"{max(m, 1)} min"


@ui.page("/studio")
def studio_page() -> None:
    head()
    ui.add_head_html(f"<style>{DESK_CSS}{STUDIO_CSS}</style>")
    TELEMETRY.start()
    state = {"model": "small", "open": None, "key": None, "seen": (STUDIO.result_id, STUDIO.busy)}

    with ui.element("div").classes("mx-shell"):
        with ui.element("div").classes("mx-stage"):
            ui.html("<canvas id='mx-art' class='art' aria-hidden='true'></canvas>", sanitize=False)
            live = header("creative")
            with ui.element("div").classes("cs-main"):
                ui.html(tabs_html("transcribe"), sanitize=False)
                ui.html("<div class='t-label'>Creative studio · transcribe</div>"
                        "<div class='t-h1' style='margin-top:8px'>Turn a recording into text.</div>"
                        "<div class='cs-sub'>A Space, a podcast, a call: maxio listens on this PC, writes the "
                        "transcript and sums it up. The recording never leaves it.</div>", sanitize=False)
                with ui.element("div").classes("cs-pick"):
                    path = ui.input(placeholder="Path of a recording: MP3, WAV, M4A, MP4…").props("borderless")
                    browse_btn = ui.button("Browse", color=None).props("flat no-caps").classes("mxq ghost")
                    go_btn = ui.button("Transcribe", color=None).props("flat no-caps").classes("mxq hot")
                with ui.element("div").classes("cs-opts"):
                    with ui.row().classes("gap-[8px] no-wrap items-center"):
                        chips = {m.id: ui.label(m.label).classes("cs-chip").tooltip(m.note) for m in speech.MODELS}
                    translate = ui.switch("Write it in English").props("color=orange-8 dense")
                    summary = ui.select(SUMMARY_CHOICES, value="English") \
                        .props("dense borderless options-dense dark").style("min-width:190px")
                status = ui.html("", sanitize=False).classes("cs-state")
                with ui.element("div").classes("cs-result") as result:
                    with ui.element("div").classes("cs-col"):
                        ui.html("<div class='t-label' style='margin-bottom:10px'>Summary</div>", sanitize=False)
                        with ui.element("div").classes("cs-scroll"):
                            summary_md = ui.markdown("")
                    with ui.element("div").classes("cs-col"):
                        with ui.row().classes("justify-between items-baseline w-full no-wrap") \
                                .style("margin-bottom:10px"):
                            meta = ui.html("<span class='t-label'>Transcript</span>", sanitize=False)
                            with ui.row().classes("gap-[14px] no-wrap"):
                                copy_link = ui.label("Copy").classes("sc-link")
                                save_link = ui.label("Save as text").classes("sc-link")
                        text_box = ui.html("", sanitize=False).classes("cs-scroll")
            with ui.element("div").classes("cs-side"):
                ui.html("<div><div class='t-label' style='margin-bottom:8px'>How it works</div>"
                        "<div style='font-size:13.5px;color:var(--ui-text-2);line-height:1.6'>Listening runs on the "
                        "processor, about 9 times faster than real time, so a 2-hour Space takes about 13 minutes. "
                        "The summary is written by your Private AI model on the graphics card.</div></div>",
                        sanitize=False)
                with ui.element("div"):
                    ui.html("<div class='t-label'>Recent transcripts</div>", sanitize=False)
                    hist = ui.element("div").classes("cs-hist")
                ui.html("<div style='font-size:12px;color:var(--ui-faint);line-height:1.5'>Transcripts stay on this "
                        "PC. Speech recognition mishears names and numbers; check anything important against the "
                        "recording. Not financial advice.</div>", sanitize=False)

    # ---- rendering -------------------------------------------------------------
    def render_chips() -> None:
        for mid, chip in chips.items():
            if mid == state["model"]:
                chip.classes(add="on")
            else:
                chip.classes(remove="on")

    def render_hist() -> None:
        now = datetime.now().astimezone()
        hist.clear()
        with hist:
            items = speech.recent(10)
            if not items:
                ui.html("<div class='faint' style='font-size:13px;padding:10px 0'>Nothing yet.</div>", sanitize=False)
            for e in items:
                with ui.element("div").classes("cs-row" + (" on" if e["id"] == state["open"] else "")) as row:
                    ui.html(f"<div class='t'><small>{escape(stamp(e['at'], now))} · "
                            f"{duration_label(e['audio_seconds'] or 0)}</small>{escape(e['name'] or '')}</div>",
                            sanitize=False)
                    x = ui.button("×", color=None).props("flat dense").classes("xbtn")
                    x.on("click.stop", lambda _, tid=e["id"]: remove(tid))
                row.on("click", lambda _, tid=e["id"]: open_transcript(tid))

    def open_transcript(tid: str) -> None:
        t = speech.load(tid)
        if t is None:
            return
        state["open"] = tid
        result.set_visibility(True)
        summary_md.set_content(t.summary or "*No summary for this transcript.*")
        speed = f" · {t.audio_seconds / t.seconds:.0f}x real time" if t.seconds else ""
        meta.set_content(f"<span class='t-label'>Transcript · {escape(duration_label(t.audio_seconds))} in "
                         f"{t.seconds:.0f} s{escape(speed)}</span>")
        text_box.set_content("".join(f"<p class='cs-para'><small>{speech.clock(at)}</small>{escape(text)}</p>"
                                     for at, text in speech.paragraphs(t.segments)))
        render_hist()

    def render_status() -> None:
        if STUDIO.busy:
            status.set_content(f"<div class='phase'>{escape(STUDIO.phase)}…</div><div class='sc-progress' "
                               f"style='width:100%'><i style='width:{STUDIO.progress * 100:.0f}%'></i></div>")
        elif STUDIO.error:
            status.set_content(f"<div class='warn' style='font-size:13px'>{escape(STUDIO.error)}</div>")
        else:
            status.set_content("")
        go_btn.set_text("Stop" if STUDIO.busy else "Transcribe")
        if STUDIO.busy:
            go_btn.classes(add="ghost", remove="hot")
        else:
            go_btn.classes(add="hot", remove="ghost")

    # ---- actions --------------------------------------------------------------
    def pick_model(mid: str) -> None:
        state["model"] = mid
        render_chips()

    def remove(tid: str) -> None:
        speech.delete(tid)
        if state["open"] == tid:
            state["open"] = None
            result.set_visibility(False)
        render_hist()

    def go() -> None:
        if STUDIO.busy:
            STUDIO.stop()
            return
        chosen = (path.value or "").strip().strip('"')
        if not chosen:
            ui.notify("Choose a recording first.")
            return
        if not Path(chosen).is_file():
            ui.notify("That file was not found.")
            return
        problem = speech.can_read(chosen)
        if problem:
            ui.notify(problem)
            return
        STUDIO.start(chosen, state["model"], bool(translate.value), summary.value or None)
        render_status()

    async def browse() -> None:
        window = getattr(app.native, "main_window", None)
        if window is None:
            ui.notify("Paste the path of the recording into the box (Browse works in the maxio window).")
            return
        files = await window.create_file_dialog(allow_multiple=False)
        if files:
            path.value = files[0]

    def copy_text() -> None:
        t = speech.load(state["open"] or "")
        if t:
            ui.clipboard.write(speech.as_text(t.segments))
            ui.notify("Transcript copied.")

    def save_text() -> None:
        t = speech.load(state["open"] or "")
        if not t:
            return
        out = documents_dir() / f"{Path(t.name).stem}-{t.id}.txt"
        out.write_text(export_text(t), encoding="utf-8")
        ui.notify(f"Saved to {out}")
        if sys.platform == "win32":
            os.startfile(out.parent)

    for mid, chip in chips.items():
        chip.on("click", lambda _, m=mid: pick_model(m))
    go_btn.on_click(go)
    browse_btn.on_click(browse)
    path.on("keydown.enter", go)
    copy_link.on("click", copy_text)
    save_link.on("click", save_text)
    result.set_visibility(False)
    render_chips()
    render_hist()
    render_status()
    latest = speech.recent(1)
    if latest and not STUDIO.busy:
        open_transcript(latest[0]["id"])

    def tick() -> None:
        live.set_content(live_html())
        key = (STUDIO.busy, STUDIO.phase, round(STUDIO.progress, 2), STUDIO.error)
        if key != state["key"]:
            state["key"] = key
            render_status()
        seen = (STUDIO.result_id, STUDIO.busy)  # the transcript first, then again when its summary lands
        if STUDIO.result_id and seen != state["seen"]:
            state["seen"] = seen
            open_transcript(STUDIO.result_id)

    ui.timer(0.4, tick)
    ui.timer(0.05, lambda: ui.run_javascript(_start_js("creative")), once=True)
