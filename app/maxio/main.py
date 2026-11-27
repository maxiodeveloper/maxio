"""maxio desktop window. M1 "Hello rig": open a branded window and show the rig."""

from __future__ import annotations

import argparse
from html import escape
from pathlib import Path

from nicegui import app, ui

from . import __version__
from .hardware import Rig, read_rig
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
  padding: 18px 32px; border-bottom: 1px solid var(--mx-line); }
.mx-bar img { height: 22px; display: block; }
.mx-bar .meta { display: flex; gap: 20px; align-items: center; color: var(--mx-muted);
  font-size: var(--mx-step--1); letter-spacing: .02em; }
.mx-dot { display: inline-block; width: 7px; height: 7px; border-radius: 50%;
  background: var(--mx-up); margin-right: 8px; vertical-align: 1px; }
.mx-main { flex: 1; display: grid; grid-template-columns: 1.35fr 1fr; gap: 0; }
.mx-hero { padding: 44px 40px 36px 32px; border-right: 1px solid var(--mx-line);
  display: flex; flex-direction: column; gap: 18px; position: relative; overflow: hidden; }
.mx-eyebrow { color: var(--mx-muted); font-size: var(--mx-step--1); letter-spacing: .16em;
  text-transform: uppercase; font-stretch: var(--mx-width-max); font-weight: 600; }
.mx-gpu { font-size: var(--mx-step-4); line-height: 1.02; font-weight: 800;
  font-stretch: var(--mx-width-max); letter-spacing: -.01em; margin: 0; }
.mx-sub { color: var(--mx-muted); font-size: var(--mx-step-0); }
.mx-vram { display: flex; align-items: baseline; gap: 12px; margin-top: 10px; }
.mx-vram b { font-size: var(--mx-step-5); font-weight: 800; font-stretch: var(--mx-width-max);
  line-height: 1; background: var(--mx-heat-gradient); -webkit-background-clip: text;
  background-clip: text; color: transparent; }
.mx-vram span { color: var(--mx-muted); font-size: var(--mx-step-1); font-stretch: var(--mx-width-idle); }
.mx-gauge { height: 10px; background: var(--mx-surface-2); border-radius: var(--mx-radius-pill);
  overflow: hidden; border: 1px solid var(--mx-line); }
.mx-gauge i { display: block; height: 100%; background: var(--mx-heat-gradient);
  background-size: calc(100% / var(--fit)) 100%; }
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
  border-top: 1px solid var(--mx-line); color: var(--mx-faint); font-size: var(--mx-step--1); }
.mx-foot b { color: var(--mx-text); font-weight: 700; font-stretch: var(--mx-width-max); }
"""


def _gb(value: float) -> str:
    """Marketing-style size: 7.98 GiB -> '8', 31.8 GiB -> '32', 0.13 -> '0.1'."""
    return f"{round(value)}" if value >= 1 else f"{value:.1f}"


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
  <header class="mx-bar">
    <img src="/assets/maxio-wordmark.svg" alt="maxio">
    <div class="meta"><span><i class="mx-dot"></i>Read on this PC · 0 bytes sent</span><span>v{__version__}</span></div>
  </header>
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
  <footer class="mx-foot"><b>Max out your machine.</b><span>Next: private AI running on this card.</span></footer>
</div>
"""


def build() -> None:
    tokens = TOKENS.read_text(encoding="utf-8") if TOKENS.exists() else ""
    ui.add_head_html(f"<style>{tokens}\n{STYLE}</style>")
    ui.html(render(read_rig()), sanitize=False).classes("w-full")


def run(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="maxio")
    parser.add_argument("--browser", action="store_true", help="open in a browser tab instead of a window (dev)")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args(argv)

    app.add_static_files("/assets", ASSETS)
    ui.run(
        build,
        title="maxio",
        favicon=ASSETS / "maxio-mark.svg",
        dark=True,
        native=not args.browser,
        show=not args.browser,
        window_size=(1180, 740),
        port=args.port,
        reload=False,
        show_welcome_message=False,
    )
