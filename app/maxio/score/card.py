"""The PC Score card: a 1200x675 image (Twitter's 16:9) people can post.

The card is plain HTML in the brand style. To save it as a PNG we render that
HTML with Microsoft Edge in headless mode, which ships with every Windows 11
PC, so the export needs no extra dependency and nothing leaves the machine.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from html import escape
from pathlib import Path

from ..brand import LOCKUP_CSS, lockup_html
from .scoring import SCORE_VERSION

W, H = 1200, 675

PART_LABELS = (("gpu_ai", "GPU · AI"), ("cpu", "Processor"), ("memory", "Memory"))

CARD_CSS = """
@font-face { font-family: "Archivo"; font-style: normal; font-weight: 100 900; font-stretch: 62% 125%;
  src: url("/assets/fonts/archivo-latin.woff2") format("woff2"); }
* { box-sizing: border-box; margin: 0; }
html, body { width: 1200px; height: 675px; background: var(--mx-void); color: var(--mx-text);
  font-family: var(--mx-font); overflow: hidden; }
.card { position: relative; width: 1200px; height: 675px; padding: 56px 64px; display: grid;
  grid-template-columns: 1.1fr 1fr; gap: 56px; overflow: hidden;
  background: radial-gradient(120% 90% at 0% 100%, #1a1430 0%, var(--mx-void) 55%); }
.card:after { content: ""; position: absolute; left: 0; right: 0; bottom: 0; height: 6px;
  background: var(--mx-heat-gradient); }
.left { display: flex; flex-direction: column; }
.eyebrow { margin-top: 44px; color: var(--mx-muted); font-size: 15px; font-weight: 600; letter-spacing: .2em;
  text-transform: uppercase; font-stretch: 125%; }
.score { font-size: 168px; line-height: .9; font-weight: 800; font-stretch: 125%; letter-spacing: -.02em;
  margin-top: 14px; background: var(--mx-heat-gradient); -webkit-background-clip: text; background-clip: text;
  color: transparent; font-variant-numeric: tabular-nums; }
.partial { margin-top: 10px; color: var(--mx-warn); font-size: 15px; }
.rig { margin-top: auto; display: flex; flex-direction: column; gap: 6px; }
.rig .gpu { font-size: 30px; font-weight: 800; font-stretch: 112%; line-height: 1.1; }
.rig .rest { color: var(--mx-muted); font-size: 17px; }
.right { display: flex; flex-direction: column; justify-content: center; gap: 26px; }
.part { display: grid; grid-template-columns: 1fr auto; row-gap: 8px; align-items: baseline; }
.part .k { color: var(--mx-muted); font-size: 14px; font-weight: 600; letter-spacing: .16em;
  text-transform: uppercase; font-stretch: 125%; }
.part .v { font-size: 30px; font-weight: 800; font-stretch: 112%; font-variant-numeric: tabular-nums; }
.part .bar { grid-column: 1 / -1; height: 8px; border-radius: 99px; background: var(--mx-surface-2);
  border: 1px solid var(--mx-line); overflow: hidden; }
.part .bar i { display: block; height: 100%; background: var(--mx-heat-gradient); }
.fact { color: var(--mx-muted); font-size: 16px; line-height: 1.5; border-top: 1px solid var(--mx-line);
  padding-top: 18px; }
.fact b { color: var(--mx-text); }
.foot { position: absolute; left: 64px; right: 64px; bottom: 26px; display: flex; justify-content: space-between;
  color: var(--mx-faint); font-size: 14px; }
.foot b { color: var(--mx-text); font-stretch: 125%; font-weight: 700; }
"""


def _bar(value: int | None) -> int:
    """Bar length: 2000 points fills it, so headroom stays visible on fast rigs."""
    return 0 if not value else max(4, min(100, round(value / 20)))


def card_body(run: dict) -> str:
    """The card markup alone (used inside the app and inside the export page)."""
    rig, m, parts = run["rig"], run["measurements"], run["parts"]
    rows = "".join(
        f"<div class='part'><span class='k'>{label}</span>"
        f"<span class='v'>{parts.get(key) if parts.get(key) else '–'}</span>"
        f"<div class='bar'><i style='width:{_bar(parts.get(key))}%'></i></div></div>"
        for key, label in PART_LABELS
    )
    if m.get("ai_tg"):
        fact = (f"<b>{escape(m['model'])}</b> runs at <b>{m['ai_tg']:.0f} tokens/s</b> on this card. "
                "No CUDA, no cloud.")
    else:
        fact = "GPU AI test not run yet. Set up Private AI to complete the score."
    partial = "<div class='partial'>Partial score: GPU test missing</div>" if run.get("partial") else ""
    rest = f"{escape(rig['cpu'])} · {rig['ram_gb']} GB RAM"
    return f"""
<div class="card">
  <div class="left">
    {lockup_html("mx-rise-card", "34px")}
    <div class="eyebrow">PC Score v{run.get("version", SCORE_VERSION)}</div>
    <div class="score">{run["score"]:,}</div>
    {partial}
    <div class="rig"><div class="gpu">{escape(rig["gpu"])} · {rig["vram_gb"]} GB</div><div class="rest">{rest}</div></div>
  </div>
  <div class="right">{rows}<div class="fact">{fact}</div></div>
  <div class="foot"><b>Max out your machine.</b><span>Measured offline with maxio · @maxioservices</span></div>
</div>"""


def card_page(run: dict, tokens_css: str) -> str:
    """A standalone page for export (no NiceGUI, exactly 1200x675)."""
    return (f"<!doctype html><html><head><meta charset='utf-8'><title>maxio PC Score</title>"
            f"<style>{tokens_css}\n{LOCKUP_CSS}\n{CARD_CSS}</style></head><body>{card_body(run)}</body></html>")


def find_edge() -> str | None:
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles")):
        if base:
            p = Path(base) / "Microsoft" / "Edge" / "Application" / "msedge.exe"
            if p.exists():
                return str(p)
    return shutil.which("msedge")


def pictures_dir() -> Path:
    out = Path.home() / "Pictures" / "maxio"
    out.mkdir(parents=True, exist_ok=True)
    return out


def export_png(card_url: str, out: Path, edge: str | None = None) -> Path:
    """Render ``card_url`` (served by this app on 127.0.0.1) to a 2400x1350 PNG."""
    edge = edge or find_edge()
    if not edge:
        raise FileNotFoundError("Microsoft Edge not found; take a screenshot of the card instead")
    profile = tempfile.mkdtemp(prefix="maxio-card-")
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    try:
        subprocess.run(
            [edge, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
             f"--user-data-dir={profile}", f"--window-size={W},{H}", "--force-device-scale-factor=2",
             "--virtual-time-budget=3000", f"--screenshot={out}", card_url],
            capture_output=True, timeout=60, creationflags=flags, check=False,
        )
    finally:
        shutil.rmtree(profile, ignore_errors=True)
    if not out.exists() or out.stat().st_size == 0:
        raise RuntimeError("Edge did not produce the image")
    return out
