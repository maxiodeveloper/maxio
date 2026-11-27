"""maxio desktop window.

M1 "Hello rig": a branded window that shows the rig.
M2 "AI lokal hidup": a Private AI page running llama.cpp (Vulkan) on the GPU.
"""

from __future__ import annotations

import argparse
from html import escape
from pathlib import Path

from nicegui import app, ui

from . import __version__
from .ai.catalog import pick_model
from .ai.server import installed
from .ai.service import AiService
from .hardware import Rig, read_rig
from .tiers import tier_for

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"
# brand/tokens.css is the single source of truth for colours and type, shared with the website.
TOKENS = HERE.parents[1] / "brand" / "tokens.css"

RIG: Rig = read_rig()
AI = AiService(vram_gb=RIG.main_gpu.vram_gb if RIG.main_gpu else 0.0)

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
.mx-bar img { height: 22px; display: block; }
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
.mx-ai { flex: 1; display: grid; grid-template-columns: 1fr 300px; width: 100%; min-height: 0; }
.mx-chat { display: flex; flex-direction: column; border-right: 1px solid var(--mx-line); min-height: 0; }
.mx-log { flex: 1; overflow-y: auto; padding: 28px 32px; display: flex; flex-direction: column; gap: 22px;
  max-height: calc(100vh - 60px - 49px - 88px); }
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
  <div class="left"><img src="/assets/maxio-wordmark.svg" alt="maxio">
    <nav class="mx-nav">{link("/", "Rig", "rig")}{link("/ai", "Private AI", "ai")}</nav></div>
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
  <footer class="mx-foot"><b>Max out your machine.</b><span>Private AI is ready to try in the next tab.</span></footer>
</div>
"""


def _head() -> None:
    tokens = TOKENS.read_text(encoding="utf-8") if TOKENS.exists() else ""
    ui.add_head_html(f"<style>{tokens}\n{STYLE}</style>")
    # Quasar paints buttons with its "primary" colour; make that the brand accent (heat-3).
    ui.colors(primary="#f7801e", dark="#0b1018")


@ui.page("/")
def rig_page() -> None:
    _head()
    ui.html(render(RIG), sanitize=False).classes("w-full")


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


@ui.page("/ai")
def ai_page() -> None:
    _head()
    model = pick_model(AI.vram_gb)
    if installed(AI.vram_gb):
        AI.start()  # nothing to download, so warm up straight away

    with ui.element("div").classes("mx"):
        ui.html(header_html("ai"), sanitize=False).classes("w-full")
        with ui.element("div").classes("mx-ai"):
            with ui.element("div").classes("mx-chat"):
                log = ui.element("div").classes("mx-log")
                with ui.element("div").classes("mx-ask"):
                    question = ui.input(placeholder="Ask anything. It stays on this PC.").props("borderless")
                    ask_btn = ui.button("ASK").classes("mx-btn")
            with ui.element("div").classes("mx-panel"):
                panel = ui.html("", sanitize=False)
                setup_btn = ui.button(f"DOWNLOAD {model.file.size / 1e9:.1f} GB AND START",
                                      on_click=AI.start).classes("mx-btn")
                new_btn = ui.button("NEW CHAT").props("outline").classes("mx-btn-ghost")
        ui.html("<footer class='mx-foot'><b>Max out your machine.</b>"
                "<span>Not financial advice. maxio explains, it never tells you to buy or sell.</span></footer>",
                sanitize=False).classes("w-full")

    state = {"turn": AI.snapshot().turn, "answer": None, "meta": None, "empty": None}

    def show_empty() -> None:
        with log:
            state["empty"] = ui.html(
                "<div class='mx-empty'><h2>Ask your GPU.</h2>Questions and answers never leave this PC. "
                "Try: <i>“Explain funding rates like I’m new to perps.”</i></div>", sanitize=False)

    show_empty()

    def send() -> None:
        text = (question.value or "").strip()
        turn_before = AI.snapshot().turn  # the answer is done when turn moves past this
        if not text or not AI.ask(text):
            return
        state["turn"] = turn_before
        if state["empty"] is not None:
            state["empty"].delete()
            state["empty"] = None
        question.value = ""
        with log:
            with ui.element("div").classes("mx-msg you"):
                ui.html("<div class='who'>You</div>", sanitize=False)
                ui.label(text)
            with ui.element("div").classes("mx-msg bot"):
                ui.html("<div class='who'>maxio</div>", sanitize=False)
                state["answer"] = ui.markdown("…")
                state["meta"] = ui.html("", sanitize=False)

    def new_chat() -> None:
        if AI.snapshot().busy:
            return
        AI.reset()
        state["answer"] = None
        log.clear()
        show_empty()

    ask_btn.on_click(send)
    new_btn.on_click(new_chat)
    question.on("keydown.enter", send)

    def tick() -> None:
        s = AI.snapshot()
        panel.set_content(status_html(s, model.label, model.file.size / 1e9))
        setup_btn.set_visibility(s.stage in ("idle", "error"))
        new_btn.set_visibility(s.stage == "ready")
        new_btn.set_enabled(not s.busy)
        setup_btn.set_text("TRY AGAIN" if s.stage == "error" else f"DOWNLOAD {model.file.size / 1e9:.1f} GB AND START")
        ready = s.stage == "ready" and not s.busy
        ask_btn.set_enabled(ready)
        if state["answer"] is not None:
            state["answer"].set_content(s.partial or "…")
            if s.turn != state["turn"]:
                state["turn"] = s.turn
                if s.last and not s.error:
                    state["meta"].set_content(
                        f"<div class='meta'><b>{s.last.tokens_per_second:.1f} tokens/s</b> · {s.last.tokens} tokens · "
                        f"{escape(s.model)} on {escape(s.device)} · offline</div>")
                state["answer"] = None
            ui.run_javascript("document.querySelector('.mx-log')?.scrollTo(0, 1e9)")

    ui.timer(0.2, tick)


def run(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="maxio")
    parser.add_argument("--browser", action="store_true", help="open in a browser tab instead of a window (dev)")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args(argv)

    app.add_static_files("/assets", ASSETS)
    app.on_shutdown(AI.stop)  # never leave llama-server running after the window closes
    ui.run(
        title="maxio",
        favicon=ASSETS / "maxio-mark.svg",
        dark=True,
        native=not args.browser,
        show=not args.browser,
        window_size=(1180, 760),
        port=args.port,
        reload=False,
        show_welcome_message=False,
    )
