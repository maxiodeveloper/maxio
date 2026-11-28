"""Opened-app screens in the "light core" design: PC Score and Private AI.

Layout and look follow design/app-redesign/pc-score.html and private-ai.html. Like
the home screen, each page is a 1440x900 stage scaled to the window; the light
drawing is in assets/screens.js (on top of assets/ui/core.js).
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from html import escape

from nicegui import run as ng_run
from nicegui import ui

from .ai import pdf
from .ai.catalog import pick_model
from .ai.context import est_tokens
from .ai.server import installed
from .home import chat_groups, delta_label, rig_line, short_cpu, short_gpu, stamp
from .score import share
from .score import store as score_store
from .score.bench import Measurements
from .score.card import export_png, pictures_dir
from .score.scoring import apps_for
from .state import AI, PORT, RIG, SCORE, TELEMETRY

SCREEN_CSS = """
html, body { overflow: hidden; background: var(--ui-void) !important; }
.nicegui-content { padding: 0 !important; gap: 0 !important; }
.mx-shell { position: fixed; inset: 0; background: var(--ui-void); }
.mx-stage { position: absolute; width: 1440px; height: 900px; transform-origin: 0 0; overflow: hidden;
  color: var(--ui-text); font-family: var(--ui-font); }
.mx-stage canvas.art { position: absolute; left: 0; top: 72px; width: 1440px; height: 828px; pointer-events: none; }
.axishead { position: absolute; left: 0; top: 0; right: 0; height: 72px; border-bottom: 1px solid var(--ui-line); }
.axishead canvas { position: absolute; left: 0; top: 0; width: 1000px; height: 72px; pointer-events: none; }
.axishead .home { position: absolute; left: 20px; top: 4px; width: 64px; height: 64px; border-radius: 50%; }
.axishead .nav { position: absolute; top: 0; height: 72px; display: flex; align-items: center; font-size: 13px;
  color: var(--ui-muted); text-decoration: none; white-space: nowrap; }
.axishead a.nav:hover { color: var(--ui-text); }
.axishead .nav.on { color: var(--ui-text); font-weight: 600; }
.axishead .nav.soon { color: var(--ui-faint); cursor: default; }
.live { position: absolute; right: 28px; top: 0; height: 72px; display: flex; align-items: center; gap: 18px;
  font-size: 12px; color: var(--ui-muted); }
.live .num { color: var(--ui-text-2); }
.live a.gear { color: var(--ui-muted); text-decoration: none; }
.live a.gear:hover { color: var(--ui-text); }
.dot { width: 7px; height: 7px; border-radius: 50%; background: var(--ui-ok); display: inline-block; margin-right: 7px; }
.q-btn.mxq { height: 38px; padding: 0 18px; border-radius: 999px !important; text-transform: none; font: 500 14px var(--ui-font);
  letter-spacing: 0; box-shadow: none !important; min-height: 38px; }
.q-btn.mxq:before { box-shadow: none !important; }
.q-btn.mxq.ghost { border: 1px solid var(--ui-line-2); color: var(--ui-text) !important; background: transparent !important; }
.q-btn.mxq.hot { color: #1a0d03 !important; font-weight: 600;
  background: radial-gradient(circle at 30% 30%, #ffd25a, #f7801e 55%, #e2445c) !important; }

/* PC Score */
.sc-block { position: absolute; left: 560px; top: 200px; width: 460px; }
.sc-meta { display: flex; gap: 16px; align-items: baseline; margin-top: 14px; font-size: 14px; }
.sc-sub { position: absolute; left: 560px; width: 420px; display: flex; justify-content: space-between; font-size: 14px; }
.sc-streams { position: absolute; left: 560px; top: 500px; width: 440px; height: 160px; pointer-events: none; }
.sc-note { position: absolute; left: 560px; top: 690px; width: 460px; font-size: 12px; color: var(--ui-faint); line-height: 1.5; }
.sc-aside { position: absolute; left: 1070px; top: 120px; width: 334px; display: flex; flex-direction: column; gap: 30px; }
.sc-row { display: flex; justify-content: space-between; gap: 12px; padding: 12px 0; border-bottom: 1px solid var(--ui-line);
  font-size: 14px; }
.sc-row:last-child { border-bottom: 0; }
.sc-row span:first-child { color: var(--ui-text-2); }
.sc-link { font-size: 13px; color: var(--ui-accent); cursor: pointer; }
.sc-link:hover { color: var(--ui-text); }
.sc-dialog { background: var(--ui-panel) !important; border: 1px solid var(--ui-line-2); border-radius: 16px !important;
  width: 520px; max-width: 520px !important; padding: 24px !important; color: var(--ui-text); gap: 12px !important; }
.sc-dialog > .nicegui-html { width: 100%; }
.sc-name { width: 100%; border: 1px solid var(--ui-line-2); background: var(--ui-raise); border-radius: 12px; padding: 2px 12px; }
.sc-name .q-field__native { color: var(--ui-text) !important; font: 14px var(--ui-font); }
.sc-progress { width: 420px; height: 2px; background: var(--ui-line); margin-top: 18px; border-radius: 2px; overflow: hidden; }
.sc-progress i { display: block; height: 100%; background: linear-gradient(90deg, #e2445c, #f7801e, #ffd25a); }
.ok { color: var(--ui-ok); } .warn { color: var(--ui-warn); } .muted { color: var(--ui-muted); } .faint { color: var(--ui-faint); }

/* Private AI */
.ai-body { position: absolute; left: 0; top: 73px; width: 1440px; height: 827px; display: flex; }
.ai-list { width: 260px; flex: none; border-right: 1px solid var(--ui-line); padding: 20px 12px; box-sizing: border-box;
  display: flex; flex-direction: column; gap: 2px; overflow-y: auto; }
.ai-list .q-btn.mxq { width: 100%; margin-bottom: 14px; }
.chatrow { display: flex; align-items: center; gap: 6px; padding: 10px 12px; border-radius: 10px; color: var(--ui-muted);
  font-size: 13.5px; line-height: 1.35; cursor: pointer; }
.chatrow:hover { color: var(--ui-text); }
.chatrow.on { background: var(--ui-raise); color: var(--ui-text); }
.chatrow .t { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.xbtn { opacity: 0; color: var(--ui-faint) !important; min-height: 0 !important; padding: 0 4px !important; font-size: 14px; }
.chatrow:hover .xbtn, .memrow.editing .xbtn, .attrow:hover .xbtn { opacity: 1; }
.ai-main { flex: 1; min-width: 0; display: flex; flex-direction: column; }
.ai-title { height: 60px; flex: none; display: flex; align-items: center; padding: 0 40px; border-bottom: 1px solid var(--ui-line);
  overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
.ai-log { flex: 1; min-height: 0; overflow-y: auto; padding: 32px 40px; display: flex; flex-direction: column; gap: 28px; }
.you { align-self: flex-end; max-width: 460px; background: var(--ui-raise); border-radius: 16px 16px 4px 16px; padding: 12px 16px;
  font-size: 15px; line-height: 1.5; white-space: pre-wrap; }
.bot { display: flex; gap: 14px; }
.bot canvas { flex: none; width: 28px; height: 28px; margin-top: 1px; }
.bot .body { flex: 1; min-width: 0; font-size: 15px; line-height: 1.65; color: #d6dce6; }
.bot .body .nicegui-markdown p { margin: 0 0 12px; }
.bot .body .nicegui-markdown :is(ul, ol) { margin: 0 0 12px 1.2em; }
.bot .body .nicegui-markdown :is(h1, h2, h3) { font-size: 15px; font-weight: 600; margin: 8px 0 6px; }
.meta { display: flex; gap: 16px; font: 12px var(--ui-mono); color: var(--ui-faint); margin-top: 2px; flex-wrap: wrap; }
.meta .tps { color: var(--ui-accent); }
.meta .mem { color: var(--ui-ok); font-family: var(--ui-font); }
.phase { font: 12px var(--ui-mono); color: var(--ui-accent); margin-top: 6px; }
.empty { margin: auto; text-align: center; color: var(--ui-muted); max-width: 420px; line-height: 1.6; font-size: 14px; }
.empty h2 { color: var(--ui-text); font-size: 26px; font-weight: 600; letter-spacing: -0.02em; margin: 0 0 8px; }
.composer-wrap { padding: 0 40px 26px; }
.composer { border: 1px solid var(--ui-line-2); background: var(--ui-raise); border-radius: 16px; padding: 10px 10px 10px 14px;
  display: flex; align-items: center; gap: 10px; }
.composer .q-field { flex: 1; }
.composer .q-field__control { background: transparent !important; height: 36px; min-height: 36px; padding: 0; }
.composer .q-field__control:before, .composer .q-field__control:after { display: none; }
.composer .q-field__native { color: var(--ui-text) !important; font: 15px var(--ui-font); }
.iconbtn { width: 36px; height: 36px; border-radius: 10px !important; color: var(--ui-muted) !important; min-height: 36px !important; }
.sendbtn { width: 38px; height: 38px; border-radius: 50% !important; min-height: 38px !important; padding: 0 !important;
  background: radial-gradient(circle at 30% 30%, #ffd25a, #f7801e 55%, #e2445c) !important; color: #1a0d03 !important; }
.disclaimer { text-align: center; font-size: 11.5px; color: var(--ui-faint); margin-top: 10px; }
.ai-aside { width: 300px; flex: none; border-left: 1px solid var(--ui-line); padding: 0 24px 24px; box-sizing: border-box;
  display: flex; flex-direction: column; overflow-y: auto; }
.stats { display: flex; justify-content: center; gap: 18px; margin: 18px 0 26px; font-family: var(--ui-mono); }
.stats > div { text-align: center; }
.stats b { display: block; font-size: 22px; font-weight: 500; }
.stats small { font-size: 11px; color: var(--ui-faint); }
.memrow, .attrow { display: flex; gap: 6px; align-items: flex-start; padding: 10px 0; border-bottom: 1px solid var(--ui-line);
  font-size: 13px; color: var(--ui-text-2); line-height: 1.4; }
.memrow span, .attrow span { flex: 1; }
.setup { text-align: center; display: flex; flex-direction: column; gap: 8px; align-items: center; margin-bottom: 26px; }
.bar { width: 100%; height: 2px; background: var(--ui-line); border-radius: 2px; overflow: hidden; margin-top: 4px; }
.bar i { display: block; height: 100%; background: linear-gradient(90deg, #e2445c, #f7801e, #ffd25a); }
"""

NAV = [("score", "PC Score", 134, "/score"), ("ai", "Private AI", 274, "/ai"), ("trading", "Trading desk", 414, "/desk"),
       ("creative", "Creative studio", 570, "/studio"), ("onchain", "On-chain guard", 740, None), ("earn", "Earn mode", 908, None)]


def head() -> None:
    ui.add_head_html("<link rel='stylesheet' href='/assets/ui/ui.css'>"
                     "<script src='/assets/ui/core.js'></script><script src='/assets/screens.js'></script>"
                     f"<style>{SCREEN_CSS}</style>")
    ui.colors(primary="#f7801e", dark="#05070b")


def header(active: str):
    """The X axis becomes the navigation: mini core = Home, then every app in home-screen order.
    Returns the element that shows live telemetry, for the page's timer to update."""
    links = "".join(
        f'<a class="nav{" on" if key == active else ""}" href="{href}" style="left:{left}px">{label}</a>' if href else
        f'<span class="nav soon" style="left:{left}px" title="Coming later">{label}</span>'
        for key, label, left, href in NAV)
    ui.html(f"""<header class="axishead"><canvas id="mx-head" aria-hidden="true"></canvas>
<a class="home" href="/" aria-label="Home" title="Home"></a>{links}</header>""", sanitize=False)
    return ui.html("", sanitize=False)


def live_html() -> str:
    gpu = RIG.main_gpu
    line = escape(rig_line(TELEMETRY.latest(), gpu.vram_gb if gpu else 0))
    return f"<div class='live'><span class='num'>{line}</span><span title='The AI runs on this PC. Nothing about you is sent.'><i class='dot'></i>Offline AI</span><a href='/settings' class='gear'>Settings</a></div>"


def _start_js(active: str) -> str:
    return f"maxioScreens.start('{active}');"


# ---- PC Score ----------------------------------------------------------------

STATUS_LOOK = {"ready": ("Ready", "ok"), "qualifies": ("Your rig qualifies", "muted"),
               "limited": ("Limited", "warn"), "setup": ("Needs setup", "faint")}


@ui.page("/score")
def score_page() -> None:
    head()
    TELEMETRY.start()
    vram = RIG.main_gpu.vram_gb if RIG.main_gpu else 0.0
    with ui.element("div").classes("mx-shell"):
        with ui.element("div").classes("mx-stage"):
            ui.html("<canvas id='mx-art' class='art' aria-hidden='true'></canvas>", sanitize=False)
            live = header("score")
            block = ui.html("", sanitize=False).classes("sc-block")
            subs = ui.html("", sanitize=False)
            ui.html("<canvas id='mx-streams' class='sc-streams' aria-hidden='true'></canvas>", sanitize=False)
            note = ui.html("", sanitize=False).classes("sc-note")
            with ui.element("div").classes("sc-aside"):
                with ui.row().classes("justify-end gap-[10px] w-full no-wrap"):
                    save_btn = ui.button("Save card", color=None).props("flat no-caps").classes("mxq ghost")
                    run_btn = ui.button("Run PC Score", color=None).props("flat no-caps").classes("mxq hot")
                saved = ui.html("", sanitize=False).style("font-size:12px;color:var(--ui-muted);text-align:right;"
                                                         "margin-top:-18px;word-break:break-all")
                fits = ui.html("", sanitize=False)
                history = ui.html("", sanitize=False)
                with ui.row().classes("gap-[18px] no-wrap").style("margin-top:-14px") as board_links:
                    share_link = ui.label("Share this score").classes("sc-link")
                    top_link = ui.label("Top rigs this week").classes("sc-link")

    # The leaderboard is opt-in: this dialog shows the whole message before anything is sent.
    with ui.dialog() as board_dialog, ui.card().classes("sc-dialog"):
        board_body = ui.html("", sanitize=False)
        board_name = ui.input(placeholder="Display name (optional)").props("borderless dense maxlength=24") \
            .classes("sc-name")
        board_msg = ui.html("", sanitize=False).style("font-size:13px;min-height:18px")
        with ui.row().classes("justify-end gap-[10px] w-full no-wrap"):
            board_close = ui.button("Close", color=None).props("flat no-caps").classes("mxq ghost")
            board_send = ui.button("Share score", color=None).props("flat no-caps").classes("mxq hot")

    shown = {"key": None}

    def render() -> None:
        now = datetime.now().astimezone()
        runs = score_store.load_all()
        latest = runs[-1] if runs else None
        if SCORE.busy:
            last_score = f"{latest['score']:,}" if latest else "0"
            body = (f"<div class='t-label'>PC Score · formula v1</div>"
                    f"<div class='t-display heat-text' style='margin-top:14px;opacity:.35'>{last_score}</div>"
                    f"<div class='sc-meta'><span style='color:var(--ui-accent)'>Running</span>"
                    f"<span class='muted'>{escape(SCORE.phase)}</span></div>"
                    f"<div class='sc-progress'><i style='width:{SCORE.progress * 100:.0f}%'></i></div>")
        elif latest:
            earlier = [r["score"] for r in runs[:-1] if not r.get("partial")]
            prev = earlier[-1] if earlier else None
            delta = delta_label(latest["score"], prev)
            tone = "ok" if prev is None or latest["score"] >= prev else "muted"
            day = stamp(latest["at"], now)  # "Today, 18:42" or "25 Nov, 21:10"
            when_txt, clock = day.rsplit(", ", 1)
            measured = f"Measured {when_txt.lower() if when_txt in ('Today', 'Yesterday') else when_txt} at {clock}"
            rig = latest["rig"]
            body = (f"<div class='t-label'>PC Score · formula v{latest.get('version', 1)}</div>"
                    f"<div class='t-display heat-text' style='margin-top:14px'>{latest['score']:,}</div>"
                    f"<div class='sc-meta'><span class='{tone}'>{escape(delta)}</span>"
                    f"<span class='muted'>{escape(measured)}</span></div>"
                    f"<div class='num' style='font-size:12px;color:var(--ui-faint);margin-top:8px'>"
                    f"{escape(short_gpu(rig['gpu']))} {rig['vram_gb']} GB · {escape(short_cpu(rig['cpu']))} · "
                    f"{rig['ram_gb']} GB RAM</div>")
        else:
            body = ("<div class='t-label'>PC Score · formula v1</div>"
                    "<div class='t-h1' style='margin-top:14px'>Not measured yet</div>"
                    "<div style='font-size:14px;color:var(--ui-muted);line-height:1.55;margin-top:8px;max-width:420px'>"
                    "About 45 seconds. Measures the processor, memory and the graphics card running real AI, "
                    "then shows what maxio can do on this rig. Measured offline, saved only on this PC.</div>")
        if SCORE.error:
            body += f"<div class='warn' style='font-size:13px;margin-top:12px'>{escape(SCORE.error)}</div>"
        block.set_content(body)

        parts = (latest or {}).get("parts") or {}
        values = [parts.get("gpu_ai") or 0, parts.get("cpu") or 0, parts.get("memory") or 0]
        rows = ""
        if latest:
            for top, (label, v) in zip((480, 550, 620), (("GPU · AI", values[0]), ("Processor", values[1]),
                                                          ("Memory", values[2]))):
                rows += (f"<div class='sc-sub' style='top:{top}px'><span>{label}</span>"
                         f"<span class='num'>{f'{v:,}' if v else '–'}</span></div>")
        subs.set_content(rows)
        m = Measurements(**latest["measurements"]) if latest else Measurements()
        lines = []
        if latest:
            lines.append("Each stream is drawn to the length of its part of the score.")
        if latest and m.gpu_note:
            lines.append(f"<span class='warn'>{escape(m.gpu_note)}.</span>")
        note.set_content("<br>".join(lines))
        ui.run_javascript(f"document.fonts.ready.then(() => maxioScreens.drawStreams("
                          f"document.getElementById('mx-streams'), {json.dumps(values if latest else [])}));")

        fit_rows = "".join(
            f"<div class='sc-row'><span>{escape(a.name)}</span><span class='{STATUS_LOOK[a.status][1]}'>"
            f"{STATUS_LOOK[a.status][0]}</span></div>" for a in apps_for(vram, m))
        fits.set_content(f"<div class='t-label' style='margin-bottom:4px'>What this rig can run</div>{fit_rows}")
        recent = list(reversed(runs[-4:]))
        hist = "".join(f"<div class='sc-row'><span>{escape(stamp(r['at'], now))}</span>"
                       f"<span class='num'>{r['score']:,}{' (partial)' if r.get('partial') else ''}</span></div>"
                       for r in recent)
        history.set_content(f"<div class='t-label' style='margin-bottom:4px'>History</div>{hist}" if recent else "")
        run_btn.set_text("Running…" if SCORE.busy else ("Run again" if latest else "Run PC Score"))
        run_btn.set_enabled(not SCORE.busy)
        save_btn.set_visibility(latest is not None and not SCORE.busy)
        board_links.set_visibility(share.enabled())
        share_link.set_visibility(latest is not None and not latest.get("partial") and not SCORE.busy)

    def top_html(rigs: list[dict]) -> str:
        if not rigs:
            return "<div class='faint' style='font-size:13px;padding:10px 0'>No rigs shared this week yet.</div>"
        return "".join(
            f"<div class='sc-row'><span><span class='num faint'>{r['rank']:>2}</span>&nbsp;&nbsp;{escape(r['name'])}"
            f"<span class='faint'> · {escape(short_gpu(r['gpu']))}</span></span>"
            f"<span class='num'>{r['score']:,}</span></div>" for r in rigs)

    async def open_board(sharing: bool) -> None:
        latest = score_store.latest()
        board_msg.set_content("")
        board_name.set_visibility(sharing)
        board_send.set_visibility(sharing)
        if sharing and latest:
            p = share.payload(latest)
            rows = [("Score", f"{p['score']:,} (formula v{p['formula']}, maxio {p['app']})"),
                    ("Parts", f"GPU AI {p['parts']['gpu_ai']:,} · processor {p['parts']['cpu']:,} · "
                              f"memory {p['parts']['memory']:,}"),
                    ("Graphics card", f"{p['gpu']} · {p['vram_gb']} GB"), ("Processor", p["cpu"]),
                    ("Memory", f"{p['ram_gb']} GB RAM")]
            body = "".join(f"<div class='sc-row'><span>{k}</span><span style='text-align:right'>{escape(v)}</span>"
                           "</div>" for k, v in rows)
            board_body.set_content(
                "<div class='t-label'>Share with the public leaderboard</div>"
                "<div style='font-size:13px;color:var(--ui-muted);line-height:1.55;margin:8px 0 6px'>This is "
                "everything that is sent, plus the name below if you type one. No account, nothing else about "
                f"you or this PC. Scores are public.</div>{body}")
        else:
            board_body.set_content("<div class='t-label'>Top rigs this week</div><div class='faint' "
                                   "style='font-size:13px;padding:10px 0'>Loading…</div>")
        board_dialog.open()
        if not sharing:
            try:
                rigs = await ng_run.io_bound(share.top, 7, 10)
                board_body.set_content(f"<div class='t-label'>Top rigs this week</div>{top_html(rigs)}"
                                       "<div class='sc-note' style='position:static;width:auto;margin-top:10px'>"
                                       "Shared by maxio users. Scores are self-reported.</div>")
            except share.ShareError as exc:
                board_body.set_content(f"<div class='t-label'>Top rigs this week</div>"
                                       f"<div class='warn' style='font-size:13px;padding:10px 0'>{escape(str(exc))}</div>")

    async def send_score() -> None:
        latest = score_store.latest()
        if not latest:
            return
        board_send.set_enabled(False)
        try:
            result = await ng_run.io_bound(share.share, latest, board_name.value or "")
        except share.ShareError as exc:
            board_msg.set_content(f"<span class='warn'>{escape(str(exc))}</span>")
            return
        finally:
            board_send.set_enabled(True)
        board_send.set_visibility(False)
        board_name.set_visibility(False)
        rank, total = result.get("rank_this_week"), result.get("rigs_this_week")
        board_msg.set_content(f"<span class='ok'>Shared. Your rig is number {rank} of {total} this week.</span>"
                              if rank else "<span class='ok'>Shared.</span>")

    async def save_card() -> None:
        latest = score_store.latest()
        if not latest:
            return
        out = pictures_dir() / f"maxio-score-{latest['id']}.png"
        save_btn.set_enabled(False)
        saved.set_content("Saving…")
        try:
            await ng_run.io_bound(export_png, f"http://127.0.0.1:{PORT['value']}/card/{latest['id']}", out)
        except Exception as exc:
            saved.set_content(f"<span class='warn'>{escape(str(exc))}</span>")
            return
        finally:
            save_btn.set_enabled(True)
        saved.set_content(f"Saved to {escape(str(out))}")
        if sys.platform == "win32":
            os.startfile(out.parent)  # one drag into X from here

    def start_run() -> None:
        SCORE.start()
        render()

    run_btn.on_click(start_run)
    save_btn.on_click(save_card)
    share_link.on("click", lambda: open_board(True))
    top_link.on("click", lambda: open_board(False))
    board_send.on_click(send_score)
    board_close.on_click(board_dialog.close)

    def tick() -> None:
        live.set_content(live_html())
        latest = score_store.latest()
        key = ((latest or {}).get("id"), SCORE.busy, SCORE.phase if SCORE.busy else "",
               round(SCORE.progress, 2) if SCORE.busy else 0, SCORE.error)
        if key != shown["key"]:
            shown["key"] = key
            render()

    tick()
    ui.timer(0.5, tick)
    ui.timer(0.05, lambda: ui.run_javascript(_start_js("score")), once=True)


# ---- Private AI --------------------------------------------------------------

EMPTY = ("<div class='empty'><h2>Ask your GPU.</h2>Questions, answers and PDFs never leave this PC. "
         "Try “Explain funding rates like I'm new to perps”, or attach a whitepaper and ask for a summary.</div>")
CLIP = ('<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" '
        'aria-hidden="true"><path d="M20 11l-8 8a5 5 0 0 1-7-7l9-9a3.5 3.5 0 0 1 5 5l-9 9a2 2 0 0 1-3-3l8-8"/></svg>')
ARROW = ('<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="#1a0d03" stroke-width="2.2" '
         'aria-hidden="true"><path d="M12 19V5M6 11l6-6 6 6"/></svg>')


def _meta(tps: float, tokens: int, extra: str = "") -> str:
    if not tps:
        return ""
    return f"<div class='meta'><span class='tps'>{tps:.1f} tok/s</span><span>{tokens} tokens</span>{extra}</div>"


def setup_html(s, model_label: str, model_gb: float) -> str:
    """Side panel while the engine is not ready yet."""
    if s.stage == "idle":
        return (f"<div class='t-h2'>Private AI</div><div style='font-size:13px;color:var(--ui-muted);line-height:1.5'>"
                f"One-time download: the llama.cpp engine and {escape(model_label)} ({model_gb:.1f} GB). "
                f"After that it answers with Wi-Fi off.</div>")
    if s.stage in ("engine", "model"):
        what = "engine" if s.stage == "engine" else escape(model_label)
        fit = (s.done / s.total) if s.total else 0
        size = f"{s.done / 1e9:.2f} of {s.total / 1e9:.2f} GB" if s.total else f"{s.done / 1e6:.0f} MB"
        return (f"<div class='t-label'>Downloading {what}</div><div class='num' style='font-size:14px'>{size}</div>"
                f"<div class='bar'><i style='width:{fit * 100:.1f}%'></i></div>"
                f"<div style='font-size:12px;color:var(--ui-faint)'>Checked against a SHA-256 checksum before use.</div>")
    if s.stage == "starting":
        return f"<div class='t-label'>Loading</div><div class='t-h2'>{escape(model_label)} onto your GPU…</div>"
    return (f"<div class='t-label' style='color:var(--ui-warn)'>Something broke</div>"
            f"<div style='font-size:12px;color:var(--ui-muted);line-height:1.5;word-break:break-word'>"
            f"{escape(s.error[-300:])}</div>")


@ui.page("/ai")
def ai_page() -> None:
    head()
    TELEMETRY.start()
    model = pick_model(AI.vram_gb)
    store = AI.store
    if installed(AI.vram_gb):
        AI.start()  # nothing to download, so warm up straight away
    chats = store.chats()
    state = {"chat": chats[0].id if chats else store.new_chat(), "turn": AI.snapshot().turn,
             "answer": None, "meta": None, "phase": None, "editing": False, "stage": None}

    with ui.element("div").classes("mx-shell"):
        with ui.element("div").classes("mx-stage"):
            ui.html("<canvas id='mx-art' class='art' aria-hidden='true'></canvas>", sanitize=False)
            live = header("ai")
            with ui.element("div").classes("ai-body"):
                with ui.element("section").classes("ai-list"):
                    new_btn = ui.button("+ New chat", color=None).props("flat no-caps").classes("mxq ghost")
                    chat_list = ui.element("div")
                with ui.element("main").classes("ai-main"):
                    title = ui.label("").classes("ai-title t-h2")
                    log = ui.element("div").classes("ai-log")
                    with ui.element("div").classes("composer-wrap"):
                        with ui.element("div").classes("composer"):
                            upload = ui.upload(auto_upload=True, max_file_size=60_000_000).props("accept=.pdf") \
                                .classes("hidden")
                            attach = ui.button(color=None).props("flat dense").classes("iconbtn")
                            with attach:
                                ui.html(CLIP, sanitize=False)
                                ui.tooltip("Attach a PDF")
                            question = ui.input(placeholder="Ask anything. It stays on this PC.").props("borderless")
                            send_btn = ui.button(color=None).props("flat dense").classes("sendbtn")
                            with send_btn:
                                ui.html(ARROW, sanitize=False)
                        ui.html("<div class='disclaimer'>Not financial advice. maxio explains, it never tells you "
                                "to buy or sell.</div>", sanitize=False)
                with ui.element("aside").classes("ai-aside"):
                    ui.html("<div style='height:170px'></div>", sanitize=False)
                    engine = ui.html("", sanitize=False)
                    with ui.element("div").classes("setup"):
                        setup = ui.html("", sanitize=False)
                        setup_btn = ui.button("Download and start", on_click=AI.start, color=None) \
                            .props("flat no-caps").classes("mxq hot")
                    with ui.row().classes("justify-between items-baseline w-full no-wrap"):
                        ui.html("<span class='t-label'>Memory</span>", sanitize=False)
                        edit_btn = ui.label("Edit").style("font-size:12px;color:var(--ui-accent);cursor:pointer")
                    memories = ui.element("div")
                    ui.html("<div class='t-label' style='margin-top:22px'>Attached</div>", sanitize=False)
                    docs = ui.element("div")

    # ---- rendering -------------------------------------------------------------
    def render_chats() -> None:
        chat_list.clear()
        with chat_list:
            for label, items in chat_groups(store.chats(), datetime.now().astimezone()):
                ui.html(f"<div class='t-label' style='padding:16px 12px 6px'>{label}</div>", sanitize=False)
                for c in items:
                    row = ui.element("div").classes("chatrow" + (" on" if c.id == state["chat"] else ""))
                    with row:
                        ui.label(c.title).classes("t")
                        # click.stop: the row underneath must not reopen the chat being deleted
                        ui.button("×", color=None).props("flat dense size=sm").classes("xbtn") \
                            .on("click.stop", lambda _, cid=c.id: delete_chat(cid))
                    row.on("click", lambda _, cid=c.id: open_chat(cid))

    def render_memories() -> None:
        memories.clear()
        with memories:
            items = store.memories()
            if not items:
                ui.html("<div class='memrow'><span style='color:var(--ui-faint)'>Nothing yet. Tell maxio how you "
                        "trade and it will remember, on this PC only.</span></div>", sanitize=False)
            for m in items:
                with ui.element("div").classes("memrow" + (" editing" if state["editing"] else "")):
                    ui.label(m.text)
                    ui.button("×", on_click=lambda _, mid=m.id: (store.delete_memory(mid), render_memories()), color=None) \
                        .props("flat dense size=sm").classes("xbtn")
        edit_btn.set_text("Done" if state["editing"] else "Edit")

    def render_docs() -> None:
        docs.clear()
        with docs:
            items = store.documents(state["chat"])
            if not items:
                ui.html("<div class='attrow' style='border:0'><span style='color:var(--ui-faint)'>No files in this "
                        "chat. Use the clip to attach a PDF.</span></div>", sanitize=False)
            for d in items:
                with ui.element("div").classes("attrow").style("border:0"):
                    ui.html(f"<span>{escape(d.name)} <span class='num' style='font-size:11px;color:var(--ui-faint)'>"
                            f"· {d.pages} p</span></span>", sanitize=False)
                    ui.button("×", on_click=lambda _, did=d.id: (store.delete_document(did), render_docs()), color=None) \
                        .props("flat dense size=sm").classes("xbtn")

    def add_bubble(role: str, text: str, meta: str = ""):
        with log:
            if role == "user":
                ui.label(text).classes("you")
                return None, None, None
            with ui.element("div").classes("bot"):
                ui.html("<canvas class='mx-av' aria-hidden='true'></canvas>", sanitize=False)
                with ui.element("div").classes("body"):
                    body = ui.markdown(text)
                    phase = ui.html("", sanitize=False)
                    meta_el = ui.html(meta, sanitize=False)
        return body, phase, meta_el

    def render_log() -> None:
        log.clear()
        state["answer"] = None
        msgs = store.messages(state["chat"])
        if not msgs:
            with log:
                ui.html(EMPTY, sanitize=False)
        for m in msgs:
            add_bubble(m.role, m.content, _meta(m.tps, m.tokens))
        s = AI.snapshot()
        if s.busy and s.chat_id == state["chat"]:  # came back to a chat that is still answering
            state["answer"], state["phase"], state["meta"] = add_bubble("assistant", s.partial or "…")
        chat = store.chat(state["chat"])
        title.set_text(chat.title if chat else "")
        ui.run_javascript("maxioScreens.drawAvatars(); document.querySelector('.ai-log')?.scrollTo(0, 1e9)")

    def render_engine(s) -> None:
        ready = s.stage == "ready"
        msgs = store.messages(state["chat"])
        ctx = sum(est_tokens(m.content) for m in msgs)
        ctx_txt = f"{ctx / 1000:.1f}k" if ctx >= 1000 else str(ctx)
        # Speed of the latest answer: this session's, else the last one saved in this chat.
        stored = next((m.tps for m in reversed(msgs) if m.role == "assistant" and m.tps), 0.0)
        speed = s.last.tokens_per_second if s.last else stored
        tps = f"{speed:.1f}" if speed else "–"
        engine.set_content(
            f"<div style='text-align:center'><div class='t-h2'>{escape(s.model or model.label)}</div>"
            f"<div class='num' style='font-size:12px;color:var(--ui-muted);margin-top:4px'>llama.cpp · Vulkan · on GPU</div></div>"
            f"<div class='stats'><div><b class='heat-text'>{tps}</b><small>tok/s</small></div>"
            f"<div><b>{ctx_txt}</b><small>/ {model.context // 1024}k ctx</small></div>"
            f"<div><b>0 B</b><small>sent</small></div></div>" if ready else "")
        setup.set_content("" if ready else setup_html(s, model.label, model.file.size / 1e9))
        setup_btn.set_visibility(s.stage in ("idle", "error"))
        setup_btn.set_text("Try again" if s.stage == "error" else f"Download {model.file.size / 1e9:.1f} GB and start")

    def refresh_all() -> None:
        render_chats()
        render_docs()
        render_log()
        render_memories()
        render_engine(AI.snapshot())

    # ---- actions ---------------------------------------------------------------
    def open_chat(chat_id: int) -> None:
        state["chat"] = chat_id
        refresh_all()

    def new_chat() -> None:
        if store.messages(state["chat"]) or store.documents(state["chat"]):  # don't stack up empty chats
            state["chat"] = store.new_chat()
        refresh_all()

    def delete_chat(chat_id: int) -> None:
        s = AI.snapshot()
        if s.busy and s.chat_id == chat_id:
            ui.notify("Wait for the answer to finish first")
            return
        store.delete_chat(chat_id)
        if chat_id == state["chat"]:
            remaining = store.chats()
            state["chat"] = remaining[0].id if remaining else store.new_chat()
        refresh_all()

    def toggle_edit() -> None:
        state["editing"] = not state["editing"]
        render_memories()

    async def on_upload(e) -> None:
        name = e.file.name
        try:
            data = await e.file.read()
            pages = await ng_run.io_bound(pdf.extract_pages, data)
        except ValueError as exc:
            ui.notify(f"{name}: {exc}", type="warning", timeout=8000)
            return
        store.add_document(state["chat"], name, len(pages), pdf.chunk_pages(pages))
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
    edit_btn.on("click", toggle_edit)
    attach.on_click(lambda: upload.run_method("pickFiles"))
    upload.on_upload(on_upload)
    send_btn.on_click(send)
    question.on("keydown.enter", send)
    refresh_all()

    def tick() -> None:
        s = AI.snapshot()
        live.set_content(live_html())
        stage_key = (s.stage, s.done * 100 // s.total if s.total else 0, s.error, s.turn)
        if stage_key != state["stage"]:
            state["stage"] = stage_key
            render_engine(s)
        send_btn.set_enabled(s.stage == "ready" and not s.busy)
        if state["answer"] is None:
            return
        state["answer"].set_content(s.partial or "…")
        state["phase"].set_content(f"<div class='phase'>{escape(s.phase)}…</div>"
                                   if s.phase and s.phase != "Writing" else "")
        if s.turn != state["turn"]:
            state["turn"] = s.turn
            if s.last and not s.error:
                took = f"<span>{s.elapsed:.0f} s</span>" if s.elapsed >= 20 else ""
                remembered = (f"<span class='mem'>Remembered: {escape('; '.join(s.new_memories))}</span>"
                              if s.new_memories else "")
                state["meta"].set_content(_meta(s.last.tokens_per_second, s.last.tokens, took + remembered))
                render_memories()
            elif s.error:
                state["meta"].set_content(f"<div class='meta' style='color:var(--ui-warn)'>{escape(s.error)}</div>")
            state["phase"].set_content("")
            state["answer"] = None
            render_engine(s)
        ui.run_javascript("document.querySelector('.ai-log')?.scrollTo(0, 1e9)")

    ui.timer(0.2, tick)
    ui.timer(0.05, lambda: ui.run_javascript(_start_js("ai")), once=True)


# ---- Trading desk: morning brief -------------------------------------------------

DESK_CSS = """
.dk-tabs { display: flex; gap: 6px; margin: 0 0 22px -14px; }
.dk-tabs a { font-size: 13px; color: var(--ui-muted); text-decoration: none; padding: 7px 14px; border-radius: 999px;
  border: 1px solid transparent; }
.dk-tabs a:hover { color: var(--ui-text); }
.dk-tabs a.on { color: var(--ui-text); border-color: var(--ui-line-2); background: var(--ui-raise); }
.dk-main { position: absolute; left: 60px; top: 92px; width: 960px; height: 790px; display: flex; flex-direction: column; }
.dk-head .t-h1 { margin-top: 10px; }
.dk-meta { font: 12px var(--ui-mono); color: var(--ui-faint); margin-top: 8px; }
.dk-over { margin: 18px 0 8px; padding: 0 0 18px 18px; border-bottom: 1px solid var(--ui-line); }
.dk-over li { font-size: 15px; line-height: 1.6; color: var(--ui-text-2); margin-bottom: 4px; }
.dk-list { flex: 1; min-height: 0; overflow-y: auto; padding-right: 12px; }
.dk-coin { display: grid; grid-template-columns: 110px 1fr; gap: 20px; padding: 18px 0; border-bottom: 1px solid var(--ui-line); }
.dk-coin:last-child { border-bottom: 0; }
.dk-sym { font: 600 22px var(--ui-mono); letter-spacing: -0.02em; }
.dk-name { font-size: 12px; color: var(--ui-muted); margin-top: 2px; }
.dk-tone { font: 500 12px var(--ui-mono); margin-bottom: 8px; }
.dk-tone.pos { color: var(--ui-heat-4); } .dk-tone.neg { color: #ff8a9b; } .dk-tone.neu { color: var(--ui-muted); }
.dk-pts { margin: 0; padding-left: 18px; }
.dk-pts li { font-size: 14.5px; line-height: 1.6; color: #d6dce6; margin-bottom: 4px; }
.dk-src { display: flex; flex-wrap: wrap; gap: 6px 14px; margin-top: 8px; font-size: 12px; color: var(--ui-faint); }
.dk-src a { color: var(--ui-muted); text-decoration: none; cursor: pointer; border-bottom: 1px dotted var(--ui-line-2); }
.dk-src a:hover { color: var(--ui-text); }
.dk-side { position: absolute; left: 1070px; top: 200px; width: 334px; display: flex; flex-direction: column; gap: 26px; }
.dk-chips { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px; }
.dk-chip { font: 500 12px var(--ui-mono); padding: 6px 12px; border-radius: 999px; border: 1px solid var(--ui-line-2);
  color: var(--ui-muted); cursor: pointer; user-select: none; }
.dk-chip.on { border-color: var(--ui-accent); color: var(--ui-text); background: rgba(247,128,30,.08); }
.dk-empty { margin-top: 10px; max-width: 520px; color: var(--ui-muted); font-size: 14px; line-height: 1.6; }
.dk-switch .q-toggle__label { font-size: 14px; color: var(--ui-text-2); }
"""
TONE_CLASS = {-2: "neg", -1: "neg", 0: "neu", 1: "pos", 2: "pos"}


def desk_tabs(active: str) -> str:
    """Trading desk has two parts: the morning brief and the chart reader."""
    tabs = [("brief", "Morning brief", "/desk"), ("chart", "Chart reader", "/desk/chart")]
    return "<nav class='dk-tabs'>" + "".join(
        f"<a class='{'on' if key == active else ''}' href='{href}'>{label}</a>" for key, label, href in tabs) + "</nav>"


def _open_external(url: str) -> None:
    """Sources open in the user's own browser, never inside the app."""
    import webbrowser
    if url.startswith("https://"):
        webbrowser.open(url)


@ui.page("/desk")
def desk_page() -> None:
    from .desk import store as desk_store
    from .desk.brief import TONE_WORDS
    from .desk.card import long_date
    from .desk.coins import COINS, MAX_COINS
    from .desk.feeds import FEEDS
    from .state import DESK

    head()
    ui.add_head_html(f"<style>{DESK_CSS}</style>")
    TELEMETRY.start()
    with ui.element("div").classes("mx-shell"):
        with ui.element("div").classes("mx-stage"):
            ui.html("<canvas id='mx-art' class='art' aria-hidden='true'></canvas>", sanitize=False)
            live = header("trading")
            with ui.element("div").classes("dk-main"):
                ui.html(desk_tabs("brief"), sanitize=False)
                top = ui.html("", sanitize=False).classes("dk-head")
                coins_box = ui.element("div").classes("dk-list")
            with ui.element("div").classes("dk-side"):
                with ui.row().classes("justify-end gap-[10px] w-full no-wrap"):
                    save_btn = ui.button("Save image", color=None).props("flat no-caps").classes("mxq ghost")
                    run_btn = ui.button("Make it now", color=None).props("flat no-caps").classes("mxq hot")
                status = ui.html("", sanitize=False).style("font-size:12px;color:var(--ui-muted);text-align:right;"
                                                          "margin-top:-14px;word-break:break-all;min-height:16px")
                with ui.element("div"):
                    ui.html(f"<div class='t-label'>Coins · up to {MAX_COINS}</div>", sanitize=False)
                    chips = ui.element("div").classes("dk-chips")
                with ui.element("div"):
                    ui.html("<div class='t-label' style='margin-bottom:6px'>Every morning</div>", sanitize=False)
                    auto = ui.switch(f"Make it at {desk_store.TASK_TIME}, even when maxio is closed",
                                     value=desk_store.task_enabled()).props("color=orange-8 dense").classes("dk-switch")
                    ui.html("<div style='font-size:12px;color:var(--ui-faint);line-height:1.5;margin-top:6px'>"
                            "Needs the PC to be on. If maxio is open after 06:00, it makes the brief by itself."
                            "</div>", sanitize=False)
                ui.html("<div><div class='t-label' style='margin-bottom:6px'>Sources</div>"
                        f"<div style='font-size:13px;color:var(--ui-text-2);line-height:1.7'>{escape(', '.join(FEEDS))}"
                        "</div><div style='font-size:12px;color:var(--ui-faint);line-height:1.5;margin-top:6px'>"
                        "Official RSS feeds. Only public headlines are downloaded; nothing about you is sent. "
                        "The summary is written by the AI on this PC.</div></div>", sanitize=False)
                ui.html("<div style='font-size:12px;color:var(--ui-faint);line-height:1.5'>News tone describes the "
                        "news, not the price. Not financial advice: maxio explains, it never tells you to buy or "
                        "sell.</div>", sanitize=False)

    shown = {"key": None}

    def render_chips() -> None:
        chosen = desk_store.coins()
        chips.clear()
        with chips:
            for sym in COINS:
                chip = ui.label(sym).classes("dk-chip" + (" on" if sym in chosen else ""))
                chip.on("click", lambda _, s=sym: toggle_coin(s))

    def toggle_coin(sym: str) -> None:
        chosen = desk_store.coins()
        if sym in chosen:
            if len(chosen) > 1:
                chosen.remove(sym)
        elif len(chosen) < MAX_COINS:
            chosen.append(sym)
        else:
            ui.notify(f"Up to {MAX_COINS} coins. Remove one first.")
            return
        desk_store.set_coins(chosen)
        render_chips()
        status.set_content("Saved. The next brief follows these coins.")

    def render() -> None:
        brief = desk_store.latest()
        now = datetime.now().astimezone()
        if DESK.busy:
            head_html = (f"<div class='t-label'>Morning brief</div><div class='t-h1'>Writing today's brief…</div>"
                         f"<div class='dk-meta' style='color:var(--ui-accent)'>{escape(DESK.phase)}</div>"
                         f"<div class='sc-progress'><i style='width:{DESK.progress * 100:.0f}%'></i></div>")
        elif brief:
            made = stamp(brief["generated_at"], now)
            over = "".join(f"<li>{escape(p)}</li>" for p in brief.get("overview", []))
            failed = (f" · could not reach {escape(', '.join(brief['sources_failed']))}"
                      if brief.get("sources_failed") else "")
            model_name = escape(brief.get("model") or "the local AI")
            head_html = (f"<div class='t-label'>Morning brief · {escape(long_date(brief['date']))}</div>"
                         f"<div class='t-h1'>What happened in the last 24 hours</div>"
                         f"<div class='dk-meta'>{brief.get('headlines', 0)} headlines · written on this PC by "
                         f"{model_name} in {brief.get('seconds', 0):.0f} s · {escape(made)}{failed}</div>"
                         + (f"<ul class='dk-over'>{over}</ul>" if over else ""))
        else:
            head_html = ("<div class='t-label'>Morning brief</div><div class='t-h1'>No brief yet</div>"
                         "<div class='dk-empty'>Every morning maxio reads the crypto news of the last 24 hours "
                         "from official feeds, and the AI on this PC writes a short brief on your coins. Press "
                         "<b>Make it now</b> for the first one.</div>")
        if DESK.error:
            head_html += f"<div class='warn' style='font-size:13px;margin-top:10px'>{escape(DESK.error)}</div>"
        top.set_content(head_html)

        coins_box.clear()
        if brief and not DESK.busy:
            with coins_box:
                for c in brief["coins"]:
                    with ui.element("div").classes("dk-coin"):
                        ui.html(f"<div><div class='dk-sym'>{escape(c['symbol'])}</div>"
                                f"<div class='dk-name'>{escape(c['name'])}</div></div>", sanitize=False)
                        with ui.element("div"):
                            points = "".join(f"<li>{escape(p)}</li>" for p in c["points"])
                            ui.html(f"<div class='dk-tone {TONE_CLASS[c['tone']]}'>News tone {c['tone']:+d} · "
                                    f"{TONE_WORDS[c['tone']]}</div><ul class='dk-pts'>{points}</ul>", sanitize=False)
                            if c["sources"]:
                                with ui.element("div").classes("dk-src"):
                                    for s in c["sources"][:4]:
                                        link = ui.link(s["source"]).props(f'title="{escape(s["title"])}"')
                                        link.on("click.prevent", lambda _, u=s["link"]: _open_external(u))
        today = now.date().isoformat()
        run_btn.set_text("Writing…" if DESK.busy else
                         ("Make it again" if brief and brief["date"] == today else "Make it now"))
        run_btn.set_enabled(not DESK.busy)
        save_btn.set_visibility(brief is not None and not DESK.busy)

    async def save_image() -> None:
        brief = desk_store.latest()
        if not brief:
            return
        out = pictures_dir() / f"maxio-brief-{brief['date']}.png"
        save_btn.set_enabled(False)
        status.set_content("Saving…")
        try:
            await ng_run.io_bound(export_png, f"http://127.0.0.1:{PORT['value']}/desk/card/{brief['date']}", out)
        except Exception as exc:
            status.set_content(f"<span class='warn'>{escape(str(exc))}</span>")
            return
        finally:
            save_btn.set_enabled(True)
        status.set_content(f"Saved to {escape(str(out))}")
        if sys.platform == "win32":
            os.startfile(out.parent)

    def on_auto(e) -> None:
        err = desk_store.enable_task() if e.value else desk_store.disable_task()
        if err:
            status.set_content(f"<span class='warn'>{escape(err)}</span>")
            auto.set_value(desk_store.task_enabled())
        else:
            status.set_content(f"Every morning at {desk_store.TASK_TIME}: on" if e.value else "Every morning: off")

    def start_brief() -> None:
        DESK.start()
        render()

    run_btn.on_click(start_brief)
    save_btn.on_click(save_image)
    auto.on_value_change(on_auto)
    render_chips()

    def tick() -> None:
        live.set_content(live_html())
        latest = desk_store.latest()
        key = ((latest or {}).get("generated_at"), DESK.busy, DESK.phase if DESK.busy else "",
               round(DESK.progress, 2) if DESK.busy else 0, DESK.error)
        if key != shown["key"]:
            shown["key"] = key
            render()

    tick()
    ui.timer(0.5, tick)
    ui.timer(0.05, lambda: ui.run_javascript(_start_js("trading")), once=True)
