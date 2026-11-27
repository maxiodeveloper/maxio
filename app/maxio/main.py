"""maxio desktop window.

M1 "Hello rig": a branded window that shows the rig.
M2 "AI lokal hidup": a Private AI page running llama.cpp (Vulkan) on the GPU.
M3 "PC Score": a 60-second benchmark, the apps this rig can run, a shareable card.
"""

from __future__ import annotations

import argparse
import os
import sys
import threading
from datetime import datetime
from html import escape
from pathlib import Path

from fastapi.responses import HTMLResponse
from nicegui import app, ui
from nicegui import run as ng_run  # this module has its own run()

from . import __version__
from .ai import pdf
from .ai.catalog import pick_model
from .ai.server import installed
from .ai.service import AiService
from .brand import LOCKUP_CSS, lockup_html
from .hardware import Rig, read_rig
from .home import ai_label, greeting, name_from_memories, rig_line, score_label, short_gpu
from .telemetry import Telemetry
from .score import store as score_store
from .score.bench import Measurements, run_all
from .score.card import card_page, export_png, pictures_dir
from .score.scoring import apps_for, score
from .tiers import tier_for

PORT = {"value": 8765}  # set in run(); the card export calls back into this app

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"
# brand/tokens.css is the single source of truth for colours and type, shared with the website.
TOKENS = HERE.parents[1] / "brand" / "tokens.css"

RIG: Rig = read_rig()
AI = AiService(vram_gb=RIG.main_gpu.vram_gb if RIG.main_gpu else 0.0)
TELEMETRY = Telemetry()

STYLE = """
@font-face {
  font-family: "Archivo"; font-style: normal; font-weight: 100 900; font-stretch: 62% 125%;
  src: url("/assets/fonts/archivo-latin.woff2") format("woff2");
}
html, body { background: var(--mx-void); color: var(--mx-text); font-family: var(--mx-font); }
.nicegui-content { padding: 0 !important; gap: 0 !important; }
.mx { min-height: 100vh; display: flex; flex-direction: column; width: 100%; }
.mx-bar { display: flex; align-items: center; justify-content: space-between;
  padding: 0 32px; height: 60px; border-bottom: 1px solid var(--mx-line); width: 100%; }
.mx-bar .left { display: flex; align-items: center; gap: 36px; height: 100%; }
.mx-bar .mx-lockup { font-size: 22px; }
.mx-nav { display: flex; gap: 26px; height: 100%; }
.mx-nav a { color: var(--mx-muted); text-decoration: none; font-size: var(--mx-step--1); font-weight: 600;
  letter-spacing: .12em; text-transform: uppercase; font-stretch: var(--mx-width-max);
  display: flex; align-items: center; border-bottom: 2px solid transparent; }
.mx-nav a.on { color: var(--mx-text); border-bottom-color: var(--mx-accent); }
.mx-nav a:hover { color: var(--mx-text); }
.mx-bar .meta { display: flex; gap: 20px; align-items: center; color: var(--mx-muted);
  font-size: var(--mx-step--1); letter-spacing: .02em; }
.mx-dot { display: inline-block; width: 7px; height: 7px; border-radius: 50%;
  background: var(--mx-up); margin-right: 8px; vertical-align: 1px; }
.mx-dot.warm { background: var(--mx-accent); }
.mx-dot.bad { background: var(--mx-down); }
.mx-main { flex: 1; display: grid; grid-template-columns: 1.35fr 1fr; gap: 0; }
.mx-hero { padding: 44px 40px 36px 32px; border-right: 1px solid var(--mx-line);
  display: flex; flex-direction: column; gap: 18px; position: relative; overflow: hidden; }
.mx-eyebrow { color: var(--mx-muted); font-size: var(--mx-step--1); letter-spacing: .16em;
  text-transform: uppercase; font-stretch: var(--mx-width-max); font-weight: 600; }
.mx-gpu { font-size: var(--mx-step-4); line-height: 1.02; font-weight: 800;
  font-stretch: var(--mx-width-max); letter-spacing: -.01em; margin: 0; }
.mx-sub { color: var(--mx-muted); font-size: var(--mx-step-0); }
.mx-vram { display: flex; align-items: baseline; gap: 12px; margin-top: 10px; }
.mx-vram b, .mx-speed b { font-size: var(--mx-step-5); font-weight: 800; font-stretch: var(--mx-width-max);
  line-height: 1; background: var(--mx-heat-gradient); -webkit-background-clip: text;
  background-clip: text; color: transparent; }
.mx-vram span { color: var(--mx-muted); font-size: var(--mx-step-1); font-stretch: var(--mx-width-idle); }
.mx-gauge { height: 10px; background: var(--mx-surface-2); border-radius: var(--mx-radius-pill);
  overflow: hidden; border: 1px solid var(--mx-line); }
.mx-gauge i { display: block; height: 100%; background: var(--mx-heat-gradient);
  background-size: calc(100% / var(--fit)) 100%; transition: width .3s var(--mx-ease-out); }
.mx-tier { display: flex; flex-direction: column; gap: 6px; max-width: 560px; }
.mx-tier strong { font-size: var(--mx-step-1); font-weight: 700; }
.mx-tier p { margin: 0; color: var(--mx-muted); line-height: 1.5; }
.mx-fins { position: absolute; right: 40px; bottom: 0; display: flex; align-items: flex-end;
  gap: 6px; height: 120px; opacity: .55; pointer-events: none; }
.mx-fins i { width: 6px; border-radius: 2px 2px 0 0; background: var(--mx-line); }
.mx-side { display: flex; flex-direction: column; }
.mx-card { padding: 26px 32px; border-bottom: 1px solid var(--mx-line); display: flex;
  flex-direction: column; gap: 6px; }
.mx-card:last-child { border-bottom: 0; }
.mx-card h3 { margin: 0; color: var(--mx-muted); font-size: var(--mx-step--1); font-weight: 600;
  letter-spacing: .16em; text-transform: uppercase; font-stretch: var(--mx-width-max); }
.mx-card .v { font-size: var(--mx-step-2); font-weight: 700; line-height: 1.15; }
.mx-card .d { color: var(--mx-muted); font-size: var(--mx-step--1); }
.mx-foot { display: flex; justify-content: space-between; align-items: center; padding: 16px 32px;
  border-top: 1px solid var(--mx-line); color: var(--mx-faint); font-size: var(--mx-step--1); width: 100%; }
.mx-foot b { color: var(--mx-text); font-weight: 700; font-stretch: var(--mx-width-max); }

/* Private AI */
.mx-ai { flex: 1; display: grid; grid-template-columns: 230px 1fr 290px; width: 100%; min-height: 0; }
.mx-side-list { border-right: 1px solid var(--mx-line); padding: 18px 14px; display: flex; flex-direction: column;
  gap: 4px; max-height: calc(100vh - 60px - 49px); overflow-y: auto; }
.mx-side-list .mx-btn { width: 100%; margin-bottom: 12px; }
.mx-chat-row { display: flex; align-items: center; gap: 6px; padding: 8px 10px; border-radius: var(--mx-radius-s);
  cursor: pointer; color: var(--mx-muted); font-size: var(--mx-step--1); line-height: 1.35; }
.mx-chat-row:hover { background: var(--mx-surface); color: var(--mx-text); }
.mx-chat-row.on { background: var(--mx-surface-2); color: var(--mx-text); }
.mx-chat-row .t { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.mx-x { opacity: 0; color: var(--mx-faint) !important; min-height: 0 !important; padding: 0 4px !important; }
.mx-chat-row:hover .mx-x, .mx-mem:hover .mx-x { opacity: 1; }
.mx-topbar { display: flex; align-items: center; gap: 10px; padding: 12px 32px; border-bottom: 1px solid var(--mx-line);
  flex-wrap: wrap; min-height: 57px; }
.mx-topbar .title { font-weight: 700; margin-right: auto; overflow: hidden; text-overflow: ellipsis;
  white-space: nowrap; max-width: 45%; }
.mx-chip { display: inline-flex; align-items: center; gap: 6px; padding: 4px 6px 4px 10px; border-radius: var(--mx-radius-pill);
  border: 1px solid var(--mx-line); background: var(--mx-surface); font-size: var(--mx-step--1); color: var(--mx-text); }
.mx-chip small { color: var(--mx-muted); }
.mx-phase { color: var(--mx-accent); font-size: var(--mx-step--1); letter-spacing: .04em; margin-top: 6px; }
.mx-mem { display: flex; gap: 6px; align-items: flex-start; padding: 6px 0; border-bottom: 1px solid var(--mx-line);
  color: var(--mx-muted); font-size: var(--mx-step--1); line-height: 1.45; }
.mx-mem:last-child { border-bottom: 0; }
.mx-mem span { flex: 1; }
.mx-new-mem { color: var(--mx-up); font-size: var(--mx-step--1); margin-top: 6px; }
.mx-chat { display: flex; flex-direction: column; border-right: 1px solid var(--mx-line); min-height: 0; }
.mx-log { flex: 1; overflow-y: auto; padding: 28px 32px; display: flex; flex-direction: column; gap: 22px;
  max-height: calc(100vh - 60px - 49px - 88px - 57px); }
.mx-msg { max-width: 760px; line-height: 1.6; }
.mx-msg.you { align-self: flex-end; background: var(--mx-surface-2); border: 1px solid var(--mx-line);
  padding: 10px 14px; border-radius: var(--mx-radius-m); }
.mx-msg.bot .who, .mx-msg.you .who { color: var(--mx-muted); font-size: var(--mx-step--1); font-weight: 600;
  letter-spacing: .12em; text-transform: uppercase; font-stretch: var(--mx-width-max); margin-bottom: 4px; }
.mx-msg.bot .nicegui-markdown p { margin: 0 0 .6em; }
.mx-msg.bot .nicegui-markdown :is(ul, ol) { margin: 0 0 .6em 1.2em; }
.mx-msg .meta { color: var(--mx-faint); font-size: var(--mx-step--1); margin-top: 6px; }
.mx-msg .meta b { color: var(--mx-accent); font-weight: 700; }
.mx-empty { margin: auto; text-align: center; color: var(--mx-muted); max-width: 440px; line-height: 1.6; }
.mx-empty h2 { color: var(--mx-text); font-size: var(--mx-step-2); font-weight: 800;
  font-stretch: var(--mx-width-max); margin: 0 0 8px; }
.mx-ask { display: flex; gap: 10px; padding: 18px 32px; border-top: 1px solid var(--mx-line); align-items: center; }
.mx-ask .q-field { flex: 1; }
.mx-ask .q-field__control { background: var(--mx-surface) !important; border: 1px solid var(--mx-line);
  border-radius: var(--mx-radius-m); padding: 0 14px; }
.mx-ask .q-field__native { color: var(--mx-text) !important; font-family: var(--mx-font); }
.mx-btn { background: var(--mx-accent) !important; color: var(--mx-void) !important; font-weight: 800;
  font-stretch: var(--mx-width-max); letter-spacing: .06em; border-radius: var(--mx-radius-s);
  box-shadow: none !important; min-height: 44px; padding: 0 22px; font-family: var(--mx-font); }
.mx-btn-ghost { color: var(--mx-text) !important; font-weight: 700; font-stretch: var(--mx-width-max);
  letter-spacing: .06em; border-radius: var(--mx-radius-s); font-family: var(--mx-font); }
.mx-btn-ghost:before { border-color: var(--mx-line) !important; }
.mx-panel { padding: 28px 26px; display: flex; flex-direction: column; gap: 22px; }
.mx-panel .row + .row { margin-top: 24px; }
.mx-panel .row { display: flex; flex-direction: column; gap: 4px; }
.mx-panel .k { color: var(--mx-muted); font-size: var(--mx-step--1); font-weight: 600; letter-spacing: .14em;
  text-transform: uppercase; font-stretch: var(--mx-width-max); }
.mx-panel .v { font-size: var(--mx-step-0); font-weight: 700; }
.mx-panel .d { color: var(--mx-muted); font-size: var(--mx-step--1); line-height: 1.5; }
.mx-speed { display: flex; align-items: baseline; gap: 8px; }
.mx-speed b { font-size: var(--mx-step-4); }
.mx-speed span { color: var(--mx-muted); font-stretch: var(--mx-width-idle); }
"""


def _gb(value: float) -> str:
    """Marketing-style size: 7.98 GiB -> '8', 31.8 GiB -> '32', 0.13 -> '0.1'."""
    return f"{round(value)}" if value >= 1 else f"{value:.1f}"


def header_html(active: str) -> str:
    def link(href: str, label: str, key: str) -> str:
        return f'<a href="{href}" class="{"on" if key == active else ""}">{label}</a>'

    return f"""
<header class="mx-bar">
  <div class="left">{lockup_html()}
    <nav class="mx-nav">{link("/", "Home", "home")}{link("/score", "PC Score", "score")}{link("/ai", "Private AI", "ai")}{link("/rig", "Rig", "rig")}</nav></div>
  <div class="meta"><span><i class="mx-dot"></i>Runs on this PC · 0 bytes sent</span><span>v{__version__}</span></div>
</header>"""


def render(rig: Rig) -> str:
    gpu = rig.main_gpu
    if gpu:
        tier = tier_for(gpu.vram_gb)
        gpu_name = escape(gpu.name)
        gpu_sub = escape(f"{gpu.vendor} · driver {gpu.driver}" if gpu.driver else gpu.vendor)
        vram = _gb(gpu.vram_gb)
    else:
        tier = tier_for(0)
        gpu_name, gpu_sub, vram = "No graphics card found", "maxio will run on the CPU", "0"

    others = [g for g in rig.gpus if g is not gpu]
    others_html = ""
    if others:
        rows = "".join(f"<div class='d'>{escape(g.name)} · {_gb(g.vram_gb)} GB</div>" for g in others)
        others_html = f"<div class='mx-card'><h3>Other graphics</h3>{rows}</div>"

    # On Windows psutil reports the base clock, not boost, so label it as base.
    ghz = f" · base {rig.cpu_max_mhz / 1000:.1f} GHz" if rig.cpu_max_mhz else ""
    fins = "".join(f"<i style='height:{h}%'></i>" for h in (30, 55, 42, 70, 48, 88, 62, 100, 74, 52, 66, 38))

    return f"""
<div class="mx">
  {header_html("rig")}
  <main class="mx-main">
    <section class="mx-hero">
      <div class="mx-eyebrow">Your rig</div>
      <h1 class="mx-gpu">{gpu_name}</h1>
      <div class="mx-sub">{gpu_sub}</div>
      <div class="mx-vram"><b>{vram} GB</b><span>VRAM</span></div>
      <div class="mx-gauge" title="How much of maxio this card unlocks"><i style="width:{tier.fit * 100:.0f}%;--fit:{tier.fit}"></i></div>
      <div class="mx-tier"><strong>{escape(tier.level)}</strong><p>{escape(tier.text)}</p></div>
      <div class="mx-fins" aria-hidden="true">{fins}</div>
    </section>
    <aside class="mx-side">
      <div class="mx-card"><h3>Processor</h3><div class="v">{escape(rig.cpu_name)}</div>
        <div class="d">{rig.cpu_cores} cores · {rig.cpu_threads} threads{ghz}</div></div>
      <div class="mx-card"><h3>Memory</h3><div class="v">{_gb(rig.ram_gb)} GB RAM</div></div>
      <div class="mx-card"><h3>System</h3><div class="v">{escape(rig.os_name)}</div></div>
      {others_html}
    </aside>
  </main>
  <footer class="mx-foot"><b>Max out your machine.</b><span>Next: measure it in the PC Score tab.</span></footer>
</div>
"""


def _tokens() -> str:
    return TOKENS.read_text(encoding="utf-8") if TOKENS.exists() else ""


FONT_OVERRIDE = """
/* "Light core" redesign: Geist for UI text, Geist Mono for numbers (assets/ui/ui.css).
   The maxio wordmark keeps Archivo, it is a brand asset. */
:root { --mx-font: var(--ui-font); --mx-mono: var(--ui-mono); }
html, body { font-family: var(--ui-font); }
"""


def _head() -> None:
    ui.add_head_html("<link rel='stylesheet' href='/assets/ui/ui.css'><script src='/assets/ui/core.js'></script>")
    ui.add_head_html(f"<style>{_tokens()}\n{LOCKUP_CSS}\n{STYLE}\n{SCORE_STYLE}\n{FONT_OVERRIDE}</style>")
    # Quasar paints buttons with its "primary" colour; make that the brand accent (heat-3).
    ui.colors(primary="#f7801e", dark="#0b1018")


SCORE_STYLE = """
.mx-score { flex: 1; display: grid; grid-template-columns: 1fr 340px; width: 100%; }
.mx-score-main { padding: 28px 32px; display: flex; flex-direction: column; gap: 22px;
  border-right: 1px solid var(--mx-line); }
.mx-frame { width: 744px; height: 418.5px; overflow: hidden; border: 1px solid var(--mx-line);
  border-radius: var(--mx-radius-m); }
.mx-frame iframe { width: 1200px; height: 675px; border: 0; transform: scale(.62); transform-origin: 0 0; }
.mx-intro h1 { font-size: var(--mx-step-3); font-weight: 800; font-stretch: var(--mx-width-max); margin: 0 0 8px; }
.mx-intro p { color: var(--mx-muted); margin: 0; max-width: 620px; line-height: 1.55; }
.mx-run { display: flex; flex-direction: column; gap: 10px; max-width: 744px; }
.mx-run .phase { color: var(--mx-muted); font-size: var(--mx-step--1); letter-spacing: .12em;
  text-transform: uppercase; font-stretch: var(--mx-width-max); font-weight: 600; }
.mx-apps { display: flex; flex-direction: column; }
.mx-app { display: grid; grid-template-columns: 10px 1fr; column-gap: 12px; padding: 12px 0;
  border-bottom: 1px solid var(--mx-line); }
.mx-app:last-child { border-bottom: 0; }
.mx-app i { width: 8px; height: 8px; border-radius: 50%; margin-top: 7px; background: var(--mx-faint); }
.mx-app i.ready { background: var(--mx-up); }
.mx-app i.qualifies { background: var(--mx-accent); }
.mx-app i.limited { background: var(--mx-warn); }
.mx-app b { font-weight: 700; }
.mx-app span { grid-column: 2; color: var(--mx-muted); font-size: var(--mx-step--1); line-height: 1.45; }
.mx-runs { color: var(--mx-muted); font-size: var(--mx-step--1); line-height: 1.7; }
.mx-runs b { color: var(--mx-text); font-variant-numeric: tabular-nums; }
.mx-note { color: var(--mx-warn); font-size: var(--mx-step--1); line-height: 1.5; }
.mx-saved { color: var(--mx-muted); font-size: var(--mx-step--1); word-break: break-all; }
"""

APP_STATUS = {"ready": "Ready", "qualifies": "Your rig qualifies", "limited": "Limited", "setup": "Needs setup"}


def apps_html(apps) -> str:
    return "<div class='mx-apps'>" + "".join(
        f"<div class='mx-app'><i class='{a.status}'></i><b>{escape(a.name)} · "
        f"<span style='display:inline;color:inherit;font-size:inherit'>{APP_STATUS[a.status]}</span></b>"
        f"<span>{escape(a.note)}</span></div>"
        for a in apps) + "</div>"


def runs_html(runs: list[dict]) -> str:
    """Last few runs and how far apart they are (the M3 bar: under 5%)."""
    full = [r for r in runs if not r.get("partial")] or runs
    recent = full[-3:]
    if not recent:
        return "<div class='mx-runs'>No runs yet.</div>"
    scores = [r["score"] for r in recent]
    lines = "".join(f"<div><b>{r['score']:,}</b> · {escape(r['at'][:16].replace('T', ' '))}"
                    f"{' · partial' if r.get('partial') else ''}</div>" for r in reversed(recent))
    spread = ""
    if len(scores) >= 2:
        pct = (max(scores) - min(scores)) / (sum(scores) / len(scores)) * 100
        spread = f"<div>Spread across these runs: <b>{pct:.1f}%</b></div>"
    return f"<div class='mx-runs'>{lines}{spread}</div>"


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
            s = score(m)
            self.result = score_store.save(RIG, m, s)
        except Exception as exc:  # shown in the window
            self.error = str(exc)
        finally:
            self.busy = False


SCORE = ScoreRun()


@app.get("/card/{run_id}")
def card_route(run_id: str):
    """The bare 1200x675 card: shown in the app (scaled) and rendered to PNG by Edge."""
    run = score_store.get(run_id)
    if not run:
        return HTMLResponse("not found", status_code=404)
    return HTMLResponse(card_page(run, _tokens()))


@ui.page("/score")
def score_page() -> None:
    _head()
    vram = RIG.main_gpu.vram_gb if RIG.main_gpu else 0.0
    with ui.element("div").classes("mx"):
        ui.html(header_html("score"), sanitize=False).classes("w-full")
        with ui.element("div").classes("mx-score"):
            with ui.element("div").classes("mx-score-main"):
                ui.html("<div class='mx-intro'><h1>PC Score</h1><p>About 60 seconds. Measures the processor, "
                        "memory and the graphics card running real AI, then shows what maxio can do on this rig. "
                        "Measured offline, saved only on this PC.</p></div>", sanitize=False)
                with ui.element("div").classes("mx-run"):
                    run_btn = ui.button("RUN PC SCORE").classes("mx-btn").style("align-self:flex-start")
                    phase = ui.html("", sanitize=False)
                    bar = ui.html("", sanitize=False)
                frame = ui.html("", sanitize=False)
                with ui.row().classes("items-center gap-3"):
                    save_btn = ui.button("SAVE CARD AS IMAGE").props("outline").classes("mx-btn-ghost")
                    saved = ui.html("", sanitize=False)
            with ui.element("div").classes("mx-panel"):
                ui.html("<div class='row'><span class='k'>What this rig can run</span></div>", sanitize=False)
                apps = ui.html("", sanitize=False)
                ui.html("<div class='row'><span class='k'>Recent runs</span></div>", sanitize=False)
                runs = ui.html("", sanitize=False)
                note = ui.html("", sanitize=False)
        ui.html("<footer class='mx-foot'><b>Max out your machine.</b>"
                "<span>PC Score v1. Same version, same test, so scores can be compared.</span></footer>",
                sanitize=False).classes("w-full")

    shown = {"id": None, "busy": None}

    async def save_card() -> None:
        latest = score_store.latest()
        if not latest:
            return
        out = pictures_dir() / f"maxio-score-{latest['id']}.png"
        save_btn.set_enabled(False)
        saved.set_content("<span class='mx-saved'>Saving…</span>")
        try:
            # Edge takes a few seconds; keep the window responsive meanwhile.
            await ng_run.io_bound(export_png, f"http://127.0.0.1:{PORT['value']}/card/{latest['id']}", out)
        except Exception as exc:
            saved.set_content(f"<span class='mx-note'>{escape(str(exc))}</span>")
            return
        finally:
            save_btn.set_enabled(True)
        saved.set_content(f"<span class='mx-saved'>Saved to {escape(str(out))}</span>")
        if sys.platform == "win32":
            os.startfile(out.parent)  # open the folder so it's one drag into X

    run_btn.on_click(lambda: SCORE.start())
    save_btn.on_click(save_card)

    def tick() -> None:
        run_btn.set_enabled(not SCORE.busy)
        run_btn.set_text("RUNNING…" if SCORE.busy else ("RUN AGAIN" if score_store.latest() else "RUN PC SCORE"))
        if SCORE.busy:
            phase.set_content(f"<span class='phase'>{escape(SCORE.phase)}</span>")
            bar.set_content(f"<div class='mx-gauge'><i style='width:{SCORE.progress * 100:.0f}%;"
                            f"--fit:{max(SCORE.progress, .01)}'></i></div>")
        else:
            phase.set_content(f"<span class='mx-note'>{escape(SCORE.error)}</span>" if SCORE.error else "")
            bar.set_content("")
        latest = score_store.latest()
        if latest and (latest["id"], SCORE.busy) != (shown["id"], shown["busy"]):
            shown["id"], shown["busy"] = latest["id"], SCORE.busy
            frame.set_content(f"<div class='mx-frame'><iframe src='/card/{latest['id']}' "
                              f"title='PC Score card'></iframe></div>")
            m = Measurements(**latest["measurements"])
            apps.set_content(apps_html(apps_for(vram, m)))
            runs.set_content(runs_html(score_store.load_all()))
            gpu_note = m.gpu_note
            if gpu_note and AI.snapshot().error:
                gpu_note += ". The AI engine could not start on this PC (see Private AI tab)."
            note.set_content(f"<div class='mx-note'>{escape(gpu_note)}</div>" if gpu_note else "")
        save_btn.set_visibility(latest is not None)
        if latest is None and not SCORE.busy:
            apps.set_content(apps_html(apps_for(vram, Measurements())))
            runs.set_content(runs_html([]))

    ui.timer(0.3, tick)


@ui.page("/rig")
def rig_page() -> None:
    _head()
    ui.html(render(RIG), sanitize=False).classes("w-full")


HOME_STYLE = """
html, body { overflow: hidden; background: #05070b !important; }
.mx-home { position: fixed; inset: 0; background: #05070b; }
.mx-stage { position: absolute; width: 1440px; height: 900px; transform-origin: 0 0; color: var(--mx-text);
  font-family: var(--mx-font); }
.mx-stage canvas { position: absolute; inset: 0; width: 1440px; height: 900px; }
.mx-stage .num { font-family: var(--mx-mono); }
.mx-top { position: absolute; left: 0; top: 0; right: 0; height: 64px; display: flex; align-items: center;
  justify-content: space-between; padding: 0 36px; }
.mx-top .meta { display: flex; align-items: center; gap: 18px; font-size: 13px; color: var(--mx-muted); }
.mx-hello { position: absolute; left: 36px; top: 96px; width: 300px; }
.mx-hello h1 { font-size: 26px; font-weight: 600; letter-spacing: -0.02em; margin: 0; line-height: 1.2; }
.mx-hello p { font-size: 14px; color: var(--ui-muted); line-height: 1.55; margin: 6px 0 0; }
.mx-rigbox { position: absolute; right: 36px; top: 96px; text-align: right; text-decoration: none; color: inherit; }
.mx-rigbox .k { font: 500 11px var(--ui-mono); letter-spacing: .08em; text-transform: uppercase; color: var(--ui-faint); }
.mx-rigbox .v { font-size: 20px; font-weight: 600; letter-spacing: -0.01em; margin-top: 4px; }
.mx-rigbox .num { font-size: 12px; color: var(--ui-text-2); margin-top: 5px; min-height: 15px; }
.mx-rigbox:hover .v { color: var(--mx-heat-4); }
.mx-lab { position: absolute; width: 220px; margin-left: -110px; text-align: center; display: flex;
  flex-direction: column; gap: 3px; font-size: 15px; font-weight: 600; text-decoration: none; color: var(--mx-text); }
.mx-lab small { font-size: 12px; font-weight: 400; color: var(--mx-muted); }
.mx-lab.dim { color: var(--mx-muted); font-weight: 500; cursor: default; }
.mx-lab.dim small { color: #6f7b90; }
.mx-lab.row { flex-direction: row; justify-content: center; gap: 8px; align-items: baseline; width: 260px; margin-left: -130px; }
a.mx-lab:hover { color: var(--mx-heat-5); }
a.mx-lab:hover small { color: var(--mx-heat-4); }
.mx-hit { position: absolute; width: 120px; height: 120px; margin: -60px 0 0 -60px; border-radius: 50%; }
.mx-hit:hover { box-shadow: 0 0 60px rgba(247,128,30,.18); }
.mx-legend { position: absolute; left: 36px; bottom: 30px; display: flex; gap: 26px; font-size: 13px; color: #a3aec0;
  align-items: center; }
.mx-legend span { display: flex; align-items: center; gap: 8px; }
.mx-legend .lit { width: 12px; height: 12px; border-radius: 50%;
  background: radial-gradient(circle, #fff4d4, #f7801e 50%, transparent 75%); }
.mx-legend .faint { width: 12px; height: 12px; border-radius: 50%; border: 1px dashed #6f7b90; }
.mx-disclaimer { position: absolute; right: 36px; bottom: 30px; font-size: 12px; color: #6f7b90; }
"""


@ui.page("/")
def home_page() -> None:
    """The core: maxio at the centre of the PC, every app on its X and Y axes."""
    _head()
    TELEMETRY.start()
    ui.add_head_html(f"<style>{HOME_STYLE}</style><script src='/assets/home.js'></script>")
    now = datetime.now().astimezone()
    model = pick_model(AI.vram_gb)
    ai_ready = installed(AI.vram_gb)
    latest = score_store.latest()
    tps = (latest or {}).get("measurements", {}).get("ai_tg", 0.0) if ai_ready else 0.0
    name = name_from_memories([m.text for m in AI.store.memories()]) if ai_ready else None
    gpu = RIG.main_gpu
    vram = gpu.vram_gb if gpu else 0.0

    with ui.element("div").classes("mx-home"):
        with ui.element("div").classes("mx-stage"):
            ui.html("<canvas id='mx-core' aria-hidden='true'></canvas>", sanitize=False)
            ui.html(f"""
<div class="mx-top">{lockup_html("mx-rise-home", "21px")}
  <div class="meta"><span><i class="mx-dot"></i>Offline · 0 bytes sent</span><span>v{__version__}</span></div></div>
<div class="mx-hello"><h1>{escape(greeting(now, name))}</h1>
  <p>maxio sits at the centre of your PC. Every app is linked to it. Open one to start.</p></div>
<div class="mx-lab dim" style="left:1290px;top:516px">On-chain guard<small>Release 2</small></div>
<div class="mx-lab dim" style="left:150px;top:516px">Earn mode<small>Later</small></div>
<div class="mx-lab dim" style="left:760px;top:150px;margin-left:0;text-align:left">Trading desk<small>Release 1</small></div>
<div class="mx-lab dim row" style="left:720px;top:804px">Creative studio<small>Release 2</small></div>
<a class="mx-hit" href="/score" style="left:380px;top:470px" aria-label="Open PC Score"></a>
<a class="mx-hit" href="/ai" style="left:1060px;top:470px" aria-label="Open Private AI"></a>
<div class="mx-legend"><span><i class="lit"></i>Linked and glowing: ready</span>
  <span><i class="faint"></i>Faint, not linked yet: coming soon</span></div>
<div class="mx-disclaimer">Not financial advice. maxio explains, it never tells you to buy or sell.</div>
""", sanitize=False)
            ui.html(f"""<a class="mx-lab" href="/score" style="left:380px;top:528px">PC Score
  <small>{escape(score_label(latest, now))}</small></a>""", sanitize=False)
            ui.html(f"""<a class="mx-lab" href="/ai" style="left:1060px;top:528px">Private AI
  <small>{escape(ai_label(ai_ready, model.label, tps, model.file.size / 1e9))}</small></a>""", sanitize=False)
            rigbox = ui.html("", sanitize=False)

    gpu_name = escape(short_gpu(gpu.name)) if gpu else "No graphics card"

    def refresh_rig() -> None:
        line = escape(rig_line(TELEMETRY.latest(), vram))
        rigbox.set_content(f"<a class='mx-rigbox' href='/rig' title='Rig details'><div class='k'>Your rig</div>"
                           f"<div class='v'>{gpu_name}</div><div class='num'>{line}</div></a>")

    refresh_rig()
    ui.timer(1.0, refresh_rig)
    # Both apps on the X axis are released, so both glow and are linked to the core.
    ui.timer(0.05, lambda: ui.run_javascript("maxioHome.start({score: true, ai: true});"), once=True)


def status_html(s, model_label: str, model_gb: float) -> str:
    """Right-hand panel: what the engine is doing right now."""
    if s.stage == "idle":
        return (f"<div class='row'><span class='k'>Private AI</span><span class='v'>Not set up yet</span>"
                f"<span class='d'>One-time download: the llama.cpp engine and {escape(model_label)} "
                f"({model_gb:.1f} GB). After that it answers with Wi-Fi off.</span></div>")
    if s.stage in ("engine", "model"):
        what = "engine" if s.stage == "engine" else escape(model_label)
        fit = (s.done / s.total) if s.total else 0
        size = f"{s.done / 1e9:.2f} of {s.total / 1e9:.2f} GB" if s.total else f"{s.done / 1e6:.0f} MB"
        return (f"<div class='row'><span class='k'><i class='mx-dot warm'></i>Downloading {what}</span>"
                f"<span class='v'>{size}</span><div class='mx-gauge'><i style='width:{fit * 100:.1f}%;--fit:{max(fit, .01)}'></i></div>"
                f"<span class='d'>Checked against a SHA-256 checksum before use.</span></div>")
    if s.stage == "starting":
        return (f"<div class='row'><span class='k'><i class='mx-dot warm'></i>Loading</span>"
                f"<span class='v'>{escape(model_label)} onto your GPU…</span></div>")
    if s.stage == "error":
        return (f"<div class='row'><span class='k'><i class='mx-dot bad'></i>Something broke</span>"
                f"<span class='d'>{escape(s.error[-400:])}</span></div>")
    speed = ""
    if s.last:
        speed = (f"<div class='row'><span class='k'>Last answer</span><div class='mx-speed'>"
                 f"<b>{s.last.tokens_per_second:.1f}</b><span>tokens/s</span></div>"
                 f"<span class='d'>{s.last.tokens} tokens generated on the GPU</span></div>")
    layers = f"<span class='d'>{escape(s.layers)} layers on the GPU</span>" if s.layers else ""
    return (f"<div class='row'><span class='k'><i class='mx-dot'></i>Running offline</span>"
            f"<span class='v'>{escape(s.model)}</span><span class='d'>on {escape(s.device)}</span>{layers}</div>"
            f"{speed}<div class='row'><span class='k'>Engine</span><span class='d'>llama.cpp, Vulkan. "
            f"No CUDA needed, no cloud.</span></div>")


EMPTY_CHAT = ("<div class='mx-empty'><h2>Ask your GPU.</h2>Questions, answers and PDFs never leave this PC. "
              "Try: <i>“Explain funding rates like I’m new to perps”</i>, or attach a whitepaper and ask "
              "<i>“summarize this”</i>.</div>")


def _meta_html(tps: float, tokens: int, extra: str = "") -> str:
    return (f"<div class='meta'><b>{tps:.1f} tokens/s</b> · {tokens} tokens{extra} · offline</div>"
            if tps else "")


@ui.page("/ai")
def ai_page() -> None:
    _head()
    model = pick_model(AI.vram_gb)
    store = AI.store
    if installed(AI.vram_gb):
        AI.start()  # nothing to download, so warm up straight away

    chats = store.chats()
    state = {"chat": chats[0].id if chats else store.new_chat(), "turn": AI.snapshot().turn,
             "answer": None, "meta": None, "phase": None, "memories": None, "chat_list": None}

    with ui.element("div").classes("mx"):
        ui.html(header_html("ai"), sanitize=False).classes("w-full")
        with ui.element("div").classes("mx-ai"):
            with ui.element("div").classes("mx-side-list"):
                new_btn = ui.button("NEW CHAT").classes("mx-btn")
                chat_list = ui.element("div")
            with ui.element("div").classes("mx-chat"):
                with ui.element("div").classes("mx-topbar"):
                    title = ui.label("").classes("title")
                    docs = ui.element("div").classes("flex gap-2 items-center")
                    # Quasar's uploader UI is hidden; a plain button opens its file picker.
                    upload = ui.upload(auto_upload=True, max_file_size=60_000_000) \
                        .props("accept=.pdf").classes("hidden")
                    attach_btn = ui.button("ATTACH PDF", on_click=lambda: upload.run_method("pickFiles")) \
                        .props("outline").classes("mx-btn-ghost")
                log = ui.element("div").classes("mx-log")
                with ui.element("div").classes("mx-ask"):
                    question = ui.input(placeholder="Ask anything. It stays on this PC.").props("borderless")
                    ask_btn = ui.button("ASK").classes("mx-btn")
            with ui.element("div").classes("mx-panel"):
                panel = ui.html("", sanitize=False)
                setup_btn = ui.button(f"DOWNLOAD {model.file.size / 1e9:.1f} GB AND START",
                                      on_click=AI.start).classes("mx-btn")
                ui.html("<div class='row'><span class='k'>Memory</span><span class='d'>What maxio remembers "
                        "about you across chats. Stored only on this PC.</span></div>", sanitize=False)
                memories = ui.element("div")
        ui.html("<footer class='mx-foot'><b>Max out your machine.</b>"
                "<span>Not financial advice. maxio explains, it never tells you to buy or sell.</span></footer>",
                sanitize=False).classes("w-full")

    # ---- rendering -------------------------------------------------------------
    def render_chats() -> None:
        chat_list.clear()
        with chat_list:
            for c in store.chats():
                row = ui.element("div").classes("mx-chat-row" + (" on" if c.id == state["chat"] else ""))
                with row:
                    ui.label(c.title).classes("t")
                    # click.stop: the row underneath must not reopen the chat being deleted
                    ui.button("×").props("flat dense size=sm").classes("mx-x") \
                        .on("click.stop", lambda _, cid=c.id: delete_chat(cid))
                row.on("click", lambda _, cid=c.id: open_chat(cid))

    def render_docs() -> None:
        docs.clear()
        with docs:
            for d in store.documents(state["chat"]):
                with ui.element("div").classes("mx-chip"):
                    ui.html(f"📄 {escape(d.name)} <small>{d.pages} pages</small>", sanitize=False)
                    ui.button("×", on_click=lambda _, did=d.id: remove_doc(did)).props("flat dense size=sm")

    def render_memories() -> None:
        memories.clear()
        with memories:
            items = store.memories()
            if not items:
                ui.html("<div class='mx-mem'><span>Nothing yet. Tell maxio about how you trade and it "
                        "will remember.</span></div>", sanitize=False)
            for m in items:
                with ui.element("div").classes("mx-mem"):
                    ui.label(m.text)
                    ui.button("×", on_click=lambda _, mid=m.id: (store.delete_memory(mid), render_memories())) \
                        .props("flat dense size=sm").classes("mx-x")

    def add_bubble(role: str, text: str, meta: str = ""):
        with log:
            with ui.element("div").classes(f"mx-msg {'you' if role == 'user' else 'bot'}"):
                ui.html(f"<div class='who'>{'You' if role == 'user' else 'maxio'}</div>", sanitize=False)
                if role == "user":
                    ui.label(text)
                    return None, None, None
                body = ui.markdown(text)
                phase = ui.html("", sanitize=False).classes("mx-phase")
                meta_el = ui.html(meta, sanitize=False)
                return body, phase, meta_el

    def render_log() -> None:
        log.clear()
        state["answer"] = None
        msgs = store.messages(state["chat"])
        if not msgs:
            with log:
                ui.html(EMPTY_CHAT, sanitize=False)
        for m in msgs:
            add_bubble(m.role, m.content, _meta_html(m.tps, m.tokens))
        s = AI.snapshot()
        if s.busy and s.chat_id == state["chat"]:  # came back to a chat that is still answering
            state["answer"], state["phase"], state["meta"] = add_bubble("assistant", s.partial or "…")
        chat = store.chat(state["chat"])
        title.set_text(chat.title if chat else "")
        ui.run_javascript("document.querySelector('.mx-log')?.scrollTo(0, 1e9)")

    def refresh_all() -> None:
        render_chats()
        render_docs()
        render_log()
        render_memories()

    # ---- actions ---------------------------------------------------------------
    def open_chat(chat_id: int) -> None:
        state["chat"] = chat_id
        refresh_all()

    def new_chat() -> None:
        current = store.messages(state["chat"]) or store.documents(state["chat"])
        if current:  # don't stack up empty chats
            state["chat"] = store.new_chat()
        refresh_all()

    def delete_chat(chat_id: int) -> None:
        if AI.snapshot().busy and AI.snapshot().chat_id == chat_id:
            ui.notify("Wait for the answer to finish first")
            return
        store.delete_chat(chat_id)
        if chat_id == state["chat"]:
            remaining = store.chats()
            state["chat"] = remaining[0].id if remaining else store.new_chat()
        refresh_all()

    def remove_doc(doc_id: int) -> None:
        store.delete_document(doc_id)
        render_docs()

    async def on_upload(e) -> None:
        name = e.file.name
        try:
            data = await e.file.read()
            pages = await ng_run.io_bound(pdf.extract_pages, data)
        except ValueError as exc:
            ui.notify(f"{name}: {exc}", type="warning", timeout=8000)
            return
        chunks = pdf.chunk_pages(pages)
        store.add_document(state["chat"], name, len(pages), chunks)
        upload.reset()
        render_docs()
        render_chats()
        ui.notify(f"Read {name}: {len(pages)} pages, on this PC only. Ask about it, or ask for a summary.")

    def send() -> None:
        text = (question.value or "").strip()
        turn_before = AI.snapshot().turn  # the answer is done when turn moves past this
        if not text or not AI.ask(state["chat"], text):
            return
        state["turn"] = turn_before
        question.value = ""
        render_log()  # shows the question (already saved) and the live answer bubble
        render_chats()

    new_btn.on_click(new_chat)
    upload.on_upload(on_upload)
    ask_btn.on_click(send)
    question.on("keydown.enter", send)
    refresh_all()

    def tick() -> None:
        s = AI.snapshot()
        panel.set_content(status_html(s, model.label, model.file.size / 1e9))
        setup_btn.set_visibility(s.stage in ("idle", "error"))
        setup_btn.set_text("TRY AGAIN" if s.stage == "error" else f"DOWNLOAD {model.file.size / 1e9:.1f} GB AND START")
        ask_btn.set_enabled(s.stage == "ready" and not s.busy)
        if state["answer"] is None:
            return
        state["answer"].set_content(s.partial or "…")
        state["phase"].set_content(escape(s.phase) + "…" if s.phase and s.phase != "Writing" else "")
        if s.turn != state["turn"]:
            state["turn"] = s.turn
            if s.last and not s.error:
                took = f" · {s.elapsed:.0f} s" if s.elapsed >= 20 else ""
                note = ""
                if s.new_memories:
                    note = "<div class='mx-new-mem'>Remembered: " + escape("; ".join(s.new_memories)) + "</div>"
                state["meta"].set_content(_meta_html(s.last.tokens_per_second, s.last.tokens, took) + note)
                render_memories()
            elif s.error:
                state["meta"].set_content(f"<div class='mx-note'>{escape(s.error)}</div>")
            state["phase"].set_content("")
            state["answer"] = None
        ui.run_javascript("document.querySelector('.mx-log')?.scrollTo(0, 1e9)")

    ui.timer(0.2, tick)


def run(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="maxio")
    parser.add_argument("--browser", action="store_true", help="open in a browser tab instead of a window (dev)")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args(argv)
    PORT["value"] = args.port

    app.add_static_files("/assets", ASSETS)
    app.on_shutdown(AI.stop)  # never leave llama-server running after the window closes
    ui.run(
        title="maxio",
        favicon=ASSETS / "maxio.ico",  # also the native window's icon (SVG isn't accepted there)
        dark=True,
        native=not args.browser,
        show=not args.browser,
        window_size=(1280, 800),
        port=args.port,
        reload=False,
        show_welcome_message=False,
    )
