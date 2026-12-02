"""Settings (/settings): version and updates, error reports, storage, and what uses the network."""

from __future__ import annotations

import os
import sys
from datetime import datetime
from html import escape
from pathlib import Path

from nicegui import app, ui

from . import __version__, reports, settings
from .ai.download import data_dir
from .home import stamp
from .screens import _open_external, _start_js, head, header, live_html
from .state import TELEMETRY, UPDATE

SETTINGS_CSS = """
.st-left { position: absolute; left: 60px; top: 108px; width: 600px; display: flex; flex-direction: column; gap: 34px; }
.st-right { position: absolute; left: 760px; top: 108px; width: 620px; height: 770px; display: flex;
  flex-direction: column; gap: 34px; }
.st-ver { display: flex; align-items: baseline; gap: 14px; margin-top: 10px; }
.st-ver b { font: 500 44px var(--ui-mono); letter-spacing: -0.03em; }
.st-status { font-size: 14px; color: var(--ui-text-2); margin-top: 8px; min-height: 20px; }
.st-note { font-size: 12px; color: var(--ui-faint); line-height: 1.55; margin-top: 8px; }
.st-switch .q-toggle__label { font-size: 14px; color: var(--ui-text-2); }
.st-net li { font-size: 13.5px; line-height: 1.6; color: var(--ui-text-2); margin-bottom: 6px; }
.st-net ul { margin: 8px 0 0; padding-left: 18px; }
.st-net b { color: var(--ui-text); font-weight: 500; }
.st-reports { flex: 1; min-height: 0; display: flex; flex-direction: column; }
.st-list { flex: 1; min-height: 0; overflow-y: auto; margin-top: 4px; padding-right: 8px; }
.st-row { display: flex; gap: 12px; align-items: baseline; padding: 11px 0; border-bottom: 1px solid var(--ui-line);
  cursor: pointer; font-size: 13.5px; color: var(--ui-text-2); }
.st-row:hover { color: var(--ui-text); }
.st-row small { font: 11px var(--ui-mono); color: var(--ui-faint); flex: none; width: 118px; }
.st-row span { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.st-dialog { background: var(--ui-panel) !important; border: 1px solid var(--ui-line-2); border-radius: 16px !important;
  width: 760px; max-width: 760px !important; padding: 24px !important; color: var(--ui-text); }
.st-dialog pre { font: 12px/1.5 var(--ui-mono); color: var(--ui-text-2); background: var(--ui-void); border-radius: 10px;
  padding: 14px; max-height: 380px; overflow: auto; white-space: pre-wrap; word-break: break-word; margin: 12px 0 16px; }
"""

NETWORK = [
    ("AI engines and models", "downloaded once from GitHub and Hugging Face, checked against a fixed fingerprint"),
    ("Morning brief", "public news headlines from six RSS feeds, only when a brief is made"),
    ("On-chain guard", "only when you paste an address or a transaction: public blockchain endpoints see that "
                       "address and your IP address, nothing else"),
    ("Update check", "one small public file a day, if switched on above"),
    ("Everything else", "your questions, documents, charts, memory and scores stay on this PC"),
]


def folder_size(path: Path) -> int:
    total = 0
    for root, _, files in os.walk(path):
        for name in files:
            try:
                total += (Path(root) / name).stat().st_size
            except OSError:
                pass
    return total


def size_label(n: int) -> str:
    if n >= 1e8:
        return f"{n / 1e9:.1f} GB"
    return f"{n / 1e6:.0f} MB" if n >= 1e6 else f"{max(n / 1e3, 1):.0f} KB"


def update_status() -> tuple[str, str]:
    """(line shown under the version, label of the main button or '')."""
    u = UPDATE
    if u.status == "checking":
        return "Checking…", ""
    if u.status == "downloading" and u.release:
        pct = f" · {u.done / u.total * 100:.0f}%" if u.total else ""
        return f"Downloading version {u.release.version}{pct}", ""
    if u.status == "available" and u.release:
        notes = f" {u.release.notes}" if u.release.notes else ""
        return f"Version {u.release.version} is available.{notes}", "Download the update"
    if u.status == "ready" and u.release:
        notes = f" {u.release.notes}" if u.release.notes else ""
        return f"Version {u.release.version} is downloaded and ready.{notes}", "Install and restart"
    if u.status == "error":
        return u.error, "Check now"
    if u.status == "current":
        return "You have the newest version.", "Check now"
    last = settings.get("last_update_check")
    when = f"Last checked {stamp(last, datetime.now().astimezone()).lower()}." if last else "Not checked yet."
    return when, "Check now"


@ui.page("/settings")
def settings_page() -> None:
    head()
    ui.add_head_html(f"<style>{SETTINGS_CSS}</style>")
    TELEMETRY.start()
    home = data_dir()
    shown = {"update": None, "reports": None}

    with ui.dialog() as dialog, ui.card().classes("st-dialog"):
        dialog_title = ui.html("", sanitize=False)
        dialog_text = ui.html("", sanitize=False)
        with ui.row().classes("justify-end gap-[10px] w-full no-wrap"):
            delete_btn = ui.button("Delete", color=None).props("flat no-caps").classes("mxq ghost")
            copy_btn = ui.button("Copy", color=None).props("flat no-caps").classes("mxq ghost")
            issue_btn = ui.button("Open as GitHub issue", color=None).props("flat no-caps").classes("mxq hot")
    current: dict = {}

    with ui.element("div").classes("mx-shell"):
        with ui.element("div").classes("mx-stage"):
            ui.html("<canvas id='mx-art' class='art' aria-hidden='true'></canvas>", sanitize=False)
            live = header("settings")
            with ui.element("div").classes("st-left"):
                with ui.element("div"):
                    ui.html(f"<div class='t-label'>Settings · version</div>"
                            f"<div class='st-ver'><b>{escape(__version__)}</b><span class='muted'>maxio for Windows"
                            f"</span></div>", sanitize=False)
                    status = ui.html("", sanitize=False).classes("st-status")
                    with ui.row().classes("items-center gap-[18px] no-wrap").style("margin-top:14px"):
                        update_btn = ui.button("Check now", color=None).props("flat no-caps").classes("mxq ghost")
                        auto = ui.switch("Look for a new version once a day", value=settings.get("update_check")) \
                            .props("color=orange-8 dense").classes("st-switch")
                    ui.html("<div class='st-note'>The check downloads one small public file and compares version "
                            "numbers. It sends nothing about you or this PC. A new version is downloaded in the "
                            "background and installed only when you press the button.</div>", sanitize=False)
                    offers = ui.switch("Offer the right tool for the window in front",
                                       value=settings.get("context_offers")) \
                        .props("color=orange-8 dense").classes("st-switch").style("margin-top:14px")
                    ui.html("<div class='st-note'>maxio reads only the title of the window in front, for example "
                            "a chart site or a PDF, and offers one tool under the core. The title is never saved "
                            "or sent anywhere.</div>", sanitize=False)
                rows = "".join(f"<li><b>{escape(k)}</b>: {escape(v)}.</li>" for k, v in NETWORK)
                ui.html(f"<div class='st-net'><div class='t-label'>What uses the network</div><ul>{rows}</ul></div>",
                        sanitize=False)
                with ui.element("div"):
                    ui.html("<div class='t-label'>Storage on this PC</div>", sanitize=False)
                    storage = ui.html("", sanitize=False)
                    folder_btn = ui.button("Open the maxio folder", color=None).props("flat no-caps") \
                        .classes("mxq ghost").style("margin-top:14px")
            with ui.element("div").classes("st-right"):
                with ui.element("div").classes("st-reports"):
                    ui.html("<div class='t-label'>Error reports</div><div class='st-note' style='margin-top:6px'>"
                            "When something goes wrong, maxio saves a report here, on this PC. Nothing is sent. "
                            "Open one to read exactly what it contains; share it only if you want to help fix "
                            "the problem. Reports never include chats, documents or screenshots.</div>",
                            sanitize=False)
                    report_list = ui.element("div").classes("st-list")

    # ---- rendering -------------------------------------------------------------
    def render_update() -> None:
        line, button = update_status()
        cls = "warn" if UPDATE.status == "error" else ""
        status.set_content(f"<span class='{cls}'>{escape(line)}</span>")
        update_btn.set_visibility(bool(button))
        if button:
            install = button.startswith("Install")
            update_btn.set_text(button)
            update_btn.classes(add="hot" if install else "ghost", remove="ghost" if install else "hot")

    def render_reports() -> None:
        now = datetime.now().astimezone()
        report_list.clear()
        with report_list:
            items = reports.recent()
            if not items:
                ui.html("<div class='faint' style='font-size:13.5px;padding:12px 0'>No errors recorded.</div>",
                        sanitize=False)
            for r in items:
                row = ui.html(f"<small>{escape(stamp(r['at'], now))}</small><span>{escape(r['error'])}</span>",
                              sanitize=False).classes("st-row")
                row.on("click", lambda _, rep=r: open_report(rep))

    def render_storage() -> None:
        parts = [("AI models", home / "models"), ("AI engines", home / "engines"), ("Chats and memory", home / "chats.db"),
                 ("Chart readings", home / "charts"), ("Morning briefs", home / "briefs")]
        rows = ""
        for label, path in parts:
            if path.exists():
                n = path.stat().st_size if path.is_file() else folder_size(path)
                rows += f"<div class='sc-row'><span>{label}</span><span class='num'>{size_label(n)}</span></div>"
        storage.set_content(f"{rows}<div class='st-note'>{escape(reports.scrub(str(home)))}</div>")

    # ---- actions --------------------------------------------------------------
    def open_report(rep: dict) -> None:
        current.clear()
        current.update(rep)
        dialog_title.set_content(f"<div class='t-label'>Error report · {escape(rep.get('where') or 'app')}</div>"
                                 "<div style='font-size:13px;color:var(--ui-muted);margin-top:8px'>This is everything "
                                 "the report contains.</div>")
        dialog_text.set_content(f"<pre>{escape(reports.as_text(rep))}</pre>")
        dialog.open()

    def copy_report() -> None:
        ui.clipboard.write(reports.as_text(current))
        ui.notify("Copied. Paste it wherever you want to share it.")

    def delete_report() -> None:
        reports.delete(current.get("id", ""))
        dialog.close()
        render_reports()

    def on_update_click() -> None:
        if UPDATE.status == "ready":
            problem = UPDATE.install()
            if problem:
                ui.notify(problem)
            else:
                app.shutdown()  # the installer replaces the files and opens maxio again
        elif UPDATE.status == "available":
            UPDATE.fetch()
        else:
            UPDATE.check()
        render_update()

    def open_folder() -> None:
        if sys.platform == "win32":
            os.startfile(home)

    update_btn.on_click(on_update_click)
    auto.on_value_change(lambda e: settings.put("update_check", bool(e.value)))
    offers.on_value_change(lambda e: settings.put("context_offers", bool(e.value)))
    folder_btn.on_click(open_folder)
    copy_btn.on_click(copy_report)
    delete_btn.on_click(delete_report)
    issue_btn.on_click(lambda: _open_external(reports.issue_url(current)))
    render_update()
    render_reports()
    render_storage()

    def tick() -> None:
        live.set_content(live_html())
        key = (UPDATE.status, UPDATE.done)
        if key != shown["update"]:
            shown["update"] = key
            render_update()
        ids = tuple(r["id"] for r in reports.recent(3))
        if ids != shown["reports"]:
            shown["reports"] = ids
            render_reports()

    ui.timer(1.0, tick)
    ui.timer(0.05, lambda: ui.run_javascript(_start_js("settings")), once=True)
