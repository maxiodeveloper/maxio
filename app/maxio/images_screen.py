"""Creative studio, second tool (/studio/images): make a picture, add meme captions, save it."""

from __future__ import annotations

import io
import os
import sys
import time
from html import escape
from urllib.parse import urlencode

from fastapi.responses import Response
from nicegui import app, ui
from PIL import Image

from .score.card import pictures_dir
from .screens import DESK_CSS, _start_js, head, header, live_html
from .state import IMAGES, TELEMETRY
from .studio import images, meme

TABS = [("transcribe", "Transcribe", "/studio"), ("images", "Images and memes", "/studio/images")]

IMAGES_CSS = """
.im-main { position: absolute; left: 60px; top: 92px; width: 960px; height: 790px; display: flex; flex-direction: column; }
.im-sub { font-size: 14px; color: var(--ui-muted); margin-top: 8px; }
.im-ask { display: flex; gap: 10px; align-items: center; margin-top: 20px; border: 1px solid var(--ui-line-2);
  background: var(--ui-raise); border-radius: 16px; padding: 8px 8px 8px 14px; }
.im-ask .q-field { flex: 1; }
.im-ask .q-field__control { background: transparent !important; height: 36px; min-height: 36px; padding: 0; }
.im-ask .q-field__control:before, .im-ask .q-field__control:after { display: none; }
.im-ask .q-field__native { color: var(--ui-text) !important; font: 14.5px var(--ui-font); }
.im-opts { display: flex; gap: 8px; align-items: center; margin-top: 12px; min-height: 30px; }
.im-chip { font: 500 12px var(--ui-mono); padding: 6px 12px; border-radius: 999px; border: 1px solid var(--ui-line-2);
  color: var(--ui-muted); cursor: pointer; user-select: none; }
.im-chip.on { border-color: var(--ui-accent); color: var(--ui-text); background: rgba(247,128,30,.08); }
.im-state { margin-left: 14px; font-size: 13px; }
.im-body { flex: 1; min-height: 0; display: grid; grid-template-columns: 500px 1fr; gap: 36px; margin-top: 16px; }
.im-view { width: 500px; height: 500px; border: 1px dashed var(--ui-line-2); border-radius: 16px; display: flex;
  align-items: center; justify-content: center; overflow: hidden; background: rgba(255,255,255,.015); }
.im-view img { max-width: 100%; max-height: 100%; display: block; }
.im-hint { text-align: center; color: var(--ui-muted); font-size: 14px; line-height: 1.7; padding: 0 44px; }
.im-right { display: flex; flex-direction: column; gap: 12px; }
.im-field { border: 1px solid var(--ui-line-2); background: var(--ui-raise); border-radius: 12px; padding: 2px 12px; }
.im-field .q-field__control:before, .im-field .q-field__control:after { display: none; }
.im-field .q-field__native { color: var(--ui-text) !important; font: 14px var(--ui-font); }
.im-side { position: absolute; left: 1070px; top: 200px; width: 334px; display: flex; flex-direction: column; gap: 26px; }
.im-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-top: 10px; }
.im-thumb { position: relative; aspect-ratio: 1; border-radius: 10px; overflow: hidden; cursor: pointer;
  border: 1px solid var(--ui-line); background: var(--ui-raise); }
.im-thumb.on { border-color: var(--ui-accent); }
.im-thumb img { width: 100%; height: 100%; object-fit: cover; display: block; }
"""


def tabs_html(active: str) -> str:
    return "<nav class='dk-tabs'>" + "".join(
        f"<a class='{'on' if key == active else ''}' href='{href}'>{label}</a>" for key, label, href in TABS) + "</nav>"


def render_png(iid: str, top: str = "", bottom: str = "", layout: str = "classic", max_side: int = 0) -> bytes | None:
    """The saved picture, optionally with captions and shrunk for the screen."""
    path = images.path_of(iid)
    if path is None:
        return None
    img = Image.open(path)
    if top.strip() or bottom.strip():
        img = meme.caption(img, top[:200], bottom[:200], layout if layout in meme.LAYOUTS else "classic")
    if max_side and max(img.size) > max_side:
        img.thumbnail((max_side, max_side), Image.LANCZOS)
    out = io.BytesIO()
    img.convert("RGB").save(out, "PNG")
    return out.getvalue()


@app.get("/studio/image/{iid}")
def image_route(iid: str, top: str = "", bottom: str = "", layout: str = "classic", w: int = 0):
    data = render_png(iid, top, bottom, layout, min(max(w, 0), 1216))
    if data is None:
        return Response(status_code=404)
    return Response(data, media_type="image/png", headers={"Cache-Control": "no-store"})


@ui.page("/studio/images")
def images_page() -> None:
    head()
    ui.add_head_html(f"<style>{DESK_CSS}{IMAGES_CSS}</style>")
    TELEMETRY.start()
    state = {"size": "square", "layout": "classic", "open": None, "key": None, "seen": IMAGES.result_id}
    size_gb = images.DOWNLOAD_BYTES / 1e9

    with ui.element("div").classes("mx-shell"):
        with ui.element("div").classes("mx-stage"):
            ui.html("<canvas id='mx-art' class='art' aria-hidden='true'></canvas>", sanitize=False)
            live = header("creative")
            with ui.element("div").classes("im-main"):
                ui.html(tabs_html("images"), sanitize=False)
                ui.html("<div class='t-label'>Creative studio · images</div>"
                        "<div class='t-h1' style='margin-top:8px'>Describe a picture. Get it in 20 seconds.</div>"
                        "<div class='im-sub'>Made on your graphics card, 1024 pixels. Add a caption and it is a meme. "
                        "Nothing is uploaded.</div>", sanitize=False)
                with ui.element("div").classes("im-ask"):
                    prompt = ui.input(placeholder="A golden retriever astronaut on the moon, cinematic light") \
                        .props("borderless maxlength=600")
                    go_btn = ui.button("Generate", color=None).props("flat no-caps").classes("mxq hot")
                with ui.element("div").classes("im-opts"):
                    size_chips = {k: ui.label(v).classes("im-chip") for k, v in images.SIZE_LABELS.items()}
                    status = ui.html("", sanitize=False).classes("im-state")
                with ui.element("div").classes("im-body"):
                    view = ui.html("", sanitize=False).classes("im-view")
                    with ui.element("div").classes("im-right") as tools:
                        ui.html("<div class='t-label'>Make it a meme</div>", sanitize=False)
                        top = ui.input(placeholder="Top text").props("borderless dense maxlength=200").classes("im-field")
                        bottom = ui.input(placeholder="Bottom text").props("borderless dense maxlength=200") \
                            .classes("im-field")
                        with ui.row().classes("gap-[8px] no-wrap items-center"):
                            layout_chips = {k: ui.label(v).classes("im-chip") for k, v in meme.LAYOUTS.items()}
                        with ui.row().classes("gap-[10px] no-wrap items-center").style("margin-top:8px"):
                            save_btn = ui.button("Save image", color=None).props("flat no-caps").classes("mxq ghost")
                            again_btn = ui.button("Another like this", color=None).props("flat no-caps") \
                                .classes("mxq ghost")
                        info = ui.html("", sanitize=False).style("font-size:12px;color:var(--ui-faint);line-height:1.6;"
                                                               "word-break:break-word")
            with ui.element("div").classes("im-side"):
                with ui.element("div"):
                    ui.html("<div class='t-label' style='margin-bottom:8px'>Image model</div>", sanitize=False)
                    side = ui.html("", sanitize=False)
                with ui.element("div"):
                    ui.html("<div class='t-label'>Your pictures</div>", sanitize=False)
                    grid = ui.element("div").classes("im-grid")
                ui.html("<div style='font-size:12px;color:var(--ui-faint);line-height:1.5'>Pictures stay on this PC. "
                        "You are responsible for what you make and post: no real people without their consent, "
                        "and nothing that misleads investors.</div>", sanitize=False)

    # ---- rendering -------------------------------------------------------------
    def chips(group: dict, chosen: str) -> None:
        for key, chip in group.items():
            if key == chosen:
                chip.classes(add="on")
            else:
                chip.classes(remove="on")

    def picture_url(width: int = 1000) -> str:
        q = {"w": width, "t": int(time.time() * 1000)}
        if (top.value or "").strip() or (bottom.value or "").strip():
            q.update(top=top.value or "", bottom=bottom.value or "", layout=state["layout"])
        return f"/studio/image/{state['open']}?{urlencode(q)}"

    def render_view() -> None:
        if state["open"] and images.path_of(state["open"]):
            view.set_content(f"<img src='{escape(picture_url())}' alt='Generated picture'>")
            tools.set_visibility(True)
        else:
            view.set_content("<div class='im-hint'>Your picture appears here.<br><span class='faint'>Short, concrete "
                             "descriptions work best: the subject, the place, the light, the style.</span></div>")
            tools.set_visibility(False)

    def render_grid() -> None:
        grid.clear()
        entries = images.recent(9)
        with grid:
            for e in entries:
                cell = ui.html(f"<img src='/studio/image/{e['id']}?w=200' alt='' title='{escape(e['prompt'])}'>",
                               sanitize=False).classes("im-thumb" + (" on" if e["id"] == state["open"] else ""))
                cell.on("click", lambda _, entry=e: open_entry(entry))
            if not entries:
                ui.html("<div class='faint' style='font-size:13px;grid-column:1/-1'>Nothing yet.</div>", sanitize=False)

    def render_side() -> None:
        if images.installed():
            side.set_content(f"<div style='font-size:14px'>{images.MODEL_LABEL}</div><div class='dk-meta' "
                             "style='margin-top:4px'>Installed. While it paints, the chat model leaves the GPU and "
                             "comes back on your next question.</div>")
        else:
            side.set_content("<div style='font-size:14px;color:var(--ui-text-2);line-height:1.55'>The first picture "
                             f"downloads the image model, {size_gb:.1f} GB, once. After that it works offline.</div>")

    def render_status() -> None:
        if IMAGES.busy:
            took = f" · {time.monotonic() - IMAGES.started:.0f} s" if IMAGES.phase == "Painting" else ""
            status.set_content(f"<span class='phase'>{escape(IMAGES.phase)}…{took}</span>")
        elif IMAGES.error:
            status.set_content(f"<span class='warn'>{escape(IMAGES.error)}</span>")
        else:
            status.set_content("")
        go_btn.set_text("Stop" if IMAGES.busy else "Generate")

    def open_entry(e: dict) -> None:
        state["open"] = e["id"]
        info.set_content(f"{escape(e['prompt'])}<br>{e['width']} x {e['height']} · seed {e['seed']} · "
                         f"{e['seconds']:.0f} s · {escape(e['model'])} on this PC")
        render_view()
        render_grid()

    # ---- actions --------------------------------------------------------------
    def go(text: str | None = None) -> None:
        if IMAGES.busy:
            IMAGES.stop()
            return
        wanted = images.clean_prompt(text if text is not None else (prompt.value or ""))
        if not wanted:
            ui.notify("Describe the picture first.")
            return
        if not IMAGES.start(wanted, state["size"]):
            ui.notify("The GPU is busy with another task. Try again in a moment.")
        render_status()

    def another() -> None:
        entry = next((e for e in images.recent(30) if e["id"] == state["open"]), None)
        if entry:
            go(entry["prompt"])  # same words, new random seed

    def save() -> None:
        data = render_png(state["open"] or "", top.value or "", bottom.value or "", state["layout"])
        if data is None:
            return
        out = pictures_dir() / f"maxio-image-{state['open']}.png"
        out.write_bytes(data)
        ui.notify(f"Saved to {out}")
        if sys.platform == "win32":
            os.startfile(out.parent)

    def pick_size(key: str) -> None:
        state["size"] = key
        chips(size_chips, key)

    def pick_layout(key: str) -> None:
        state["layout"] = key
        chips(layout_chips, key)
        render_view()

    for key, chip in size_chips.items():
        chip.on("click", lambda _, k=key: pick_size(k))
    for key, chip in layout_chips.items():
        chip.on("click", lambda _, k=key: pick_layout(k))
    go_btn.on_click(lambda: go())
    prompt.on("keydown.enter", lambda: go())
    again_btn.on_click(another)
    save_btn.on_click(save)
    # Redraw the caption a moment after typing stops, not on every key.
    top.on("update:model-value", render_view, throttle=0.7, leading_events=False)
    bottom.on("update:model-value", render_view, throttle=0.7, leading_events=False)
    chips(size_chips, state["size"])
    chips(layout_chips, state["layout"])
    render_side()
    render_status()
    latest = images.recent(1)
    if latest:
        open_entry(latest[0])
    else:
        render_view()
        render_grid()

    def tick() -> None:
        live.set_content(live_html())
        key = (IMAGES.busy, IMAGES.phase, IMAGES.error, int(time.monotonic()) if IMAGES.busy else 0)
        if key != state["key"]:
            state["key"] = key
            render_status()
            render_side()
        if IMAGES.result_id and IMAGES.result_id != state["seen"]:
            state["seen"] = IMAGES.result_id
            entry = next((e for e in images.recent(3) if e["id"] == IMAGES.result_id), None)
            if entry:
                open_entry(entry)

    ui.timer(0.5, tick)
    ui.timer(0.05, lambda: ui.run_javascript(_start_js("creative")), once=True)
