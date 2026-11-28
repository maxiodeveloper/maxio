"""maxio desktop window.

Home (the light core with every app on its axes), the rig overview, and startup.
PC Score and Private AI live in screens.py; shared objects in state.py.
"""

from __future__ import annotations

import argparse
import re
from datetime import datetime
from html import escape
from pathlib import Path

from fastapi.responses import HTMLResponse
from nicegui import app, ui

from . import __version__
from . import chart_screen, screens  # noqa: F401  registers the /score, /ai, /desk and /desk/chart pages
from .ai.catalog import pick_model
from .ai.server import installed
from .brand import LOCKUP_CSS, lockup_html
from .hardware import Rig
from .desk import store as desk_store
from .desk.card import brief_card_page
from .home import ai_label, brief_label, greeting, name_from_memories, rig_line, score_label, short_gpu
from .score import store as score_store
from .score.card import card_page
from .state import AI, DESK, PORT, RIG, TELEMETRY, start_auto_brief
from .tiers import tier_for

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"
# brand/tokens.css is the single source of truth for colours and type, shared with the website.
TOKENS = HERE.parents[1] / "brand" / "tokens.css"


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
    ui.add_head_html(f"<style>{_tokens()}\n{LOCKUP_CSS}\n{STYLE}\n{FONT_OVERRIDE}</style>")
    # Quasar paints buttons with its "primary" colour; make that the brand accent (heat-3).
    ui.colors(primary="#f7801e", dark="#0b1018")


@app.get("/card/{run_id}")
def card_route(run_id: str):
    """The bare 1200x675 card: shown in the app (scaled) and rendered to PNG by Edge."""
    run = score_store.get(run_id)
    if not run:
        return HTMLResponse("not found", status_code=404)
    return HTMLResponse(card_page(run, _tokens()))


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
  <div class="meta"><span><i class="mx-dot"></i>Offline AI · nothing about you is sent</span><span>v{__version__}</span></div></div>
<div class="mx-hello"><h1>{escape(greeting(now, name))}</h1>
  <p>maxio sits at the centre of your PC. Every app is linked to it. Open one to start.</p></div>
<div class="mx-lab dim" style="left:1290px;top:516px">On-chain guard<small>Release 2</small></div>
<div class="mx-lab dim" style="left:150px;top:516px">Earn mode<small>Later</small></div>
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
            ui.html(f"""<a class="mx-lab" href="/desk" style="left:770px;top:146px;margin-left:0;text-align:left">
  Trading desk<small>{escape(brief_label(desk_store.latest(), now))}</small></a>
<a class="mx-hit" href="/desk" style="left:720px;top:166px;width:80px;height:80px;margin:-40px 0 0 -40px"
   aria-label="Open Trading desk"></a>""", sanitize=False)
            rigbox = ui.html("", sanitize=False)

    gpu_name = escape(short_gpu(gpu.name)) if gpu else "No graphics card"

    def refresh_rig() -> None:
        line = escape(rig_line(TELEMETRY.latest(), vram))
        rigbox.set_content(f"<a class='mx-rigbox' href='/rig' title='Rig details'><div class='k'>Your rig</div>"
                           f"<div class='v'>{gpu_name}</div><div class='num'>{line}</div></a>")

    refresh_rig()
    ui.timer(1.0, refresh_rig)
    # Both apps on the X axis are released, so both glow and are linked to the core.
    ui.timer(0.05, lambda: ui.run_javascript("maxioHome.start({score: true, ai: true, desk: true});"), once=True)


@app.get("/desk/card/{day}")
def brief_card_route(day: str):
    """The 1200x675 brief image, rendered to PNG by Edge when the user saves it."""
    brief = desk_store.get(day) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", day) else None
    if not brief:
        return HTMLResponse("not found", status_code=404)
    gpu = short_gpu(RIG.main_gpu.name) if RIG.main_gpu else ""
    return HTMLResponse(brief_card_page(brief, _tokens(), gpu))


@app.post("/desk/run")
def desk_run_route():
    """Lets the 06:30 task hand the brief to the open window, so only one AI engine uses the GPU."""
    return {"started": DESK.start()}


def run(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="maxio")
    parser.add_argument("--browser", action="store_true", help="open in a browser tab instead of a window (dev)")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args(argv)
    PORT["value"] = args.port

    app.add_static_files("/assets", ASSETS)
    app.on_shutdown(AI.stop)  # never leave llama-server running after the window closes
    start_auto_brief()  # today's morning brief, if the window is open after 06:00 and it is missing
    ui.run(
        # Only this PC may connect. NiceGUI's default for browser mode is 0.0.0.0, which
        # would expose chats, PDFs and memory to everyone on the network.
        host="127.0.0.1",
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
