"""The rig detail screen (/rig) in the "light core" design.

The core itself is the PC: drawn large on the left, with the graphics card, its VRAM tier
and live load beside it, and the processor, memory, system and what the rig can run on the
right. Same 1440x900 stage and header as the other screens.
"""

from __future__ import annotations

from html import escape

from nicegui import ui

from .ai.catalog import pick_model, pick_vision_model
from .score import store as score_store
from .score.bench import Measurements
from .score.scoring import apps_for
from .screens import STATUS_LOOK, _start_js, head, header, live_html
from .state import RIG, TELEMETRY
from .tiers import tier_for

RIG_CSS = """
.rg-block { position: absolute; left: 600px; top: 150px; width: 420px; }
.rg-block .t-h1 { margin-top: 12px; line-height: 1.15; }
.rg-sub { font-size: 13px; color: var(--ui-muted); margin-top: 8px; }
.rg-vram { display: flex; align-items: baseline; gap: 12px; margin-top: 26px; }
.rg-vram .t-display { line-height: 1; }
.rg-vram span { font-size: 14px; color: var(--ui-muted); }
.rg-tier { margin-top: 18px; }
.rg-tier b { font-size: 15px; font-weight: 600; }
.rg-tier p { font-size: 14px; color: var(--ui-text-2); line-height: 1.55; margin: 8px 0 0; }
.rg-live { position: absolute; left: 600px; top: 560px; width: 420px; }
.rg-note { position: absolute; left: 600px; top: 780px; width: 420px; font-size: 12px; color: var(--ui-faint);
  line-height: 1.5; }
.rg-aside { position: absolute; left: 1070px; top: 120px; width: 334px; display: flex; flex-direction: column; gap: 30px; }
.rg-aside .sc-row span:last-child { text-align: right; }
.rg-aside a.cta { color: var(--ui-accent); font-size: 13px; text-decoration: none; }
.rg-aside a.cta:hover { color: var(--ui-text); }
"""


def gb(value: float) -> str:
    """Marketing-style size: 7.98 GiB -> '8', 31.8 GiB -> '32', 0.13 -> '0.1'."""
    return f"{round(value)}" if value >= 1 else f"{value:.1f}"


def gpu_block() -> str:
    gpu = RIG.main_gpu
    if gpu:
        tier = tier_for(gpu.vram_gb)
        name, vram = gpu.name, gb(gpu.vram_gb)
        sub = f"{gpu.vendor} · driver {gpu.driver}" if gpu.driver else gpu.vendor
    else:
        tier = tier_for(0)
        name, sub, vram = "No graphics card found", "maxio runs on the processor instead, slower", "0"
    return (f"<div class='t-label'>Your rig · graphics</div><div class='t-h1'>{escape(name)}</div>"
            f"<div class='rg-sub'>{escape(sub)}</div>"
            f"<div class='rg-vram'><div class='t-display heat-text'>{vram} GB</div><span>VRAM</span></div>"
            f"<div class='sc-progress' title='How much of maxio this card unlocks'>"
            f"<i style='width:{tier.fit * 100:.0f}%'></i></div>"
            f"<div class='rg-tier'><b>{escape(tier.level)}</b><p>{escape(tier.text)}</p></div>")


def live_rows() -> str:
    load = TELEMETRY.latest()
    vram = RIG.main_gpu.vram_gb if RIG.main_gpu else 0.0
    rows = [("GPU load now", f"{load.gpu_pct:.0f}%" if load else "–"),
            ("VRAM in use", f"{load.vram_used_gb:.1f} of {gb(vram)} GB" if load and vram else "–"),
            ("Chat model for this card", pick_model(vram).label),
            ("Chart reading model", pick_vision_model(vram).label)]
    return ("<div class='t-label' style='margin-bottom:4px'>Right now</div>" +
            "".join(f"<div class='sc-row'><span>{escape(k)}</span><span class='num'>{escape(v)}</span></div>"
                    for k, v in rows))


def parts_html() -> str:
    ghz = f" · base {RIG.cpu_max_mhz / 1000:.1f} GHz" if RIG.cpu_max_mhz else ""  # Windows reports base, not boost
    rows = [("Processor", RIG.cpu_name), ("Cores", f"{RIG.cpu_cores} cores · {RIG.cpu_threads} threads{ghz}"),
            ("Memory", f"{gb(RIG.ram_gb)} GB RAM"), ("System", RIG.os_name)]
    rows += [("Other graphics", f"{g.name} · {gb(g.vram_gb)} GB") for g in RIG.gpus if g is not RIG.main_gpu]
    return ("<div class='t-label' style='margin-bottom:4px'>The rest of the rig</div>" +
            "".join(f"<div class='sc-row'><span>{escape(k)}</span><span>{escape(v)}</span></div>" for k, v in rows))


def fits_html() -> str:
    latest = score_store.latest()
    m = Measurements(**latest["measurements"]) if latest else Measurements()
    vram = RIG.main_gpu.vram_gb if RIG.main_gpu else 0.0
    rows = "".join(f"<div class='sc-row'><span>{escape(a.name)}</span><span class='{STATUS_LOOK[a.status][1]}'>"
                   f"{STATUS_LOOK[a.status][0]}</span></div>" for a in apps_for(vram, m))
    cta = (f"<a class='cta' href='/score'>PC Score {latest['score']:,} · see the details →</a>" if latest else
           "<a class='cta' href='/score'>Measure it with PC Score →</a>")
    return (f"<div class='t-label' style='margin-bottom:4px'>What this rig can run</div>{rows}"
            f"<div style='margin-top:12px'>{cta}</div>")


@ui.page("/rig")
def rig_page() -> None:
    head()
    ui.add_head_html(f"<style>{RIG_CSS}</style>")
    TELEMETRY.start()
    with ui.element("div").classes("mx-shell"):
        with ui.element("div").classes("mx-stage"):
            ui.html("<canvas id='mx-art' class='art' aria-hidden='true'></canvas>", sanitize=False)
            live = header("rig")
            ui.html(gpu_block(), sanitize=False).classes("rg-block")
            now = ui.html(live_rows(), sanitize=False).classes("rg-live")
            ui.html("<div class='rg-note'>Read on this PC: the graphics card and its memory from the Windows "
                    "registry, load from performance counters. Nothing about your rig is sent anywhere.</div>",
                    sanitize=False)
            with ui.element("div").classes("rg-aside"):
                ui.html(parts_html(), sanitize=False)
                ui.html(fits_html(), sanitize=False)

    def tick() -> None:
        live.set_content(live_html())
        now.set_content(live_rows())

    ui.timer(1.0, tick)
    ui.timer(0.05, lambda: ui.run_javascript(_start_js("rig")), once=True)
