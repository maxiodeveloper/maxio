"""The morning brief as a 1200x675 image for the daily post on X.

Rendered from this HTML by headless Edge (see score/card.py: export_png), so it uses
the same fonts and colours as the app and never leaves the PC until the user posts it.
"""

from __future__ import annotations

from datetime import date
from html import escape

from ..brand import LOCKUP_CSS, lockup_html
from .brief import TONE_WORDS

CARD_CSS = """
* { box-sizing: border-box; margin: 0; }
html, body { width: 1200px; height: 675px; overflow: hidden; background: #05070b; color: #e6ebf2;
  font-family: "Geist", "Segoe UI", sans-serif; -webkit-font-smoothing: antialiased; }
.card { position: relative; width: 1200px; height: 675px; padding: 44px 56px 0;
  background: radial-gradient(90% 70% at 100% 0%, rgba(247,128,30,.10), transparent 60%), #05070b; }
.card:after { content: ""; position: absolute; left: 0; right: 0; bottom: 0; height: 5px;
  background: linear-gradient(90deg, #241a4d, #8a2a8c, #e2445c, #f7801e, #ffd25a, #fff4d4); }
.top { display: flex; justify-content: space-between; align-items: center; }
.top .date { font: 500 14px "Geist Mono", monospace; letter-spacing: .08em; text-transform: uppercase; color: #8b97aa; }
h1 { font-size: 40px; font-weight: 600; letter-spacing: -0.03em; margin-top: 26px; }
h1 span { background: linear-gradient(90deg, #e2445c, #f7801e 45%, #ffd25a); -webkit-background-clip: text;
  background-clip: text; color: transparent; }
.lead { font-size: 17px; color: #c4ccd8; margin-top: 10px; line-height: 1.45; max-width: 1060px;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.rows { margin-top: 24px; border-top: 1px solid #1a2232; }
.row { display: grid; grid-template-columns: 90px 190px 1fr; gap: 18px; align-items: center; height: 66px;
  border-bottom: 1px solid #1a2232; }
.sym { font: 600 22px "Geist Mono", monospace; letter-spacing: -0.02em; }
.tone { font: 500 13px "Geist Mono", monospace; }
.tone.pos { color: #ffd25a; } .tone.neg { color: #ff8a9b; } .tone.neu { color: #8b97aa; }
.pt { font-size: 15px; color: #d6dce6; line-height: 1.4; display: -webkit-box; -webkit-line-clamp: 2;
  -webkit-box-orient: vertical; overflow: hidden; }
.foot { position: absolute; left: 56px; right: 56px; bottom: 26px; display: flex; justify-content: space-between;
  font-size: 13px; color: #6f7b90; }
.foot b { color: #e6ebf2; font-weight: 600; }
"""


def tone_class(tone: int) -> str:
    return "pos" if tone > 0 else "neg" if tone < 0 else "neu"


def long_date(day: str) -> str:
    d = date.fromisoformat(day)
    return f"{d.strftime('%A')} {d.day} {d.strftime('%b %Y')}"


def brief_card_page(brief: dict, tokens_css: str, gpu: str = "") -> str:
    rows = "".join(
        f"<div class='row'><span class='sym'>{escape(c['symbol'])}</span>"
        f"<span class='tone {tone_class(c['tone'])}'>{c['tone']:+d} · {TONE_WORDS[c['tone']]}</span>"
        f"<span class='pt'>{escape(c['points'][0] if c['points'] else '')}</span></div>"
        for c in brief["coins"][:5])
    lead = escape(brief["overview"][0]) if brief.get("overview") else ""
    where = f" on an {escape(gpu)}" if gpu else ""
    return f"""<!doctype html><html><head><meta charset='utf-8'><title>maxio morning brief</title>
<link rel='stylesheet' href='/assets/ui/ui.css'><style>{tokens_css}\n{LOCKUP_CSS}\n{CARD_CSS}</style></head>
<body><div class="card">
  <div class="top">{lockup_html("mx-rise-brief", "26px")}<span class="date">{escape(long_date(brief['date']))}</span></div>
  <h1>Morning brief, <span>written by a local AI</span></h1>
  <div class="lead">{lead}</div>
  <div class="rows">{rows}</div>
  <div class="foot"><span><b>{brief.get('headlines', 0)} headlines</b> summarised on this PC{where} in {brief.get('seconds', 0):.0f} s.
    News tone, not financial advice.</span><span>@maxioservices</span></div>
</div></body></html>"""
