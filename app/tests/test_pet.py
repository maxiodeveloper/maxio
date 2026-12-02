"""The pet: where it sits, and what its page and API say. No window is opened."""

from maxio.pet import page, shell
from maxio.pet.shell import Rect


def test_idle_window_sits_bottom_right_of_the_work_area():
    work = Rect(0, 0, 1920, 1032)  # a 1080p screen minus the taskbar
    r = shell.idle_rect(work)
    assert (r.w, r.h) == (shell.IDLE_SIZE, shell.IDLE_SIZE)
    assert r.x + r.w == 1920 - shell.MARGIN and r.y + r.h == 1032 - shell.MARGIN


def test_core_flies_from_where_it_idled():
    work = Rect(100, 50, 1600, 900)  # a work area that does not start at the screen's corner
    spot = shell.idle_spot(work)
    r = shell.idle_rect(work)
    assert spot == {"cx": r.x - 100 + shell.IDLE_SIZE / 2, "cy": r.y - 50 + shell.IDLE_SIZE / 2}
    assert 0 < spot["cx"] < work.w and 0 < spot["cy"] < work.h


def test_page_is_bare_and_lists_the_apps():
    html = page.page_html()
    assert "background: transparent" in html and "/assets/pet.js?v=" in html
    assert "__APPS__" not in html and '"Private AI"' in html
    opened = [a for a in page.APPS if a["path"]]
    assert {a["path"] for a in opened} == {"/ai", "/score", "/desk", "/studio", "pet"}
    assert all(a["path"] == "" for a in page.APPS if a["key"] == "earn")


def test_state_reports_idle_engine(monkeypatch):
    s = page.state()
    assert set(s) == {"ready", "stage", "busy", "working", "phase", "gpu", "partial", "turn", "error", "failed",
                      "image", "tps", "news", "call", "fetching", "pct", "need_gb", "update", "update_status",
                      "setup_error", "offer"}
    assert 0.0 <= s["gpu"] <= 1.0
    assert s["busy"] is False and s["working"] is False and s["partial"] == ""


def test_shell_refuses_odd_paths():
    class Fake(shell.Pet):
        def __init__(self):  # no window
            self._port, self.opened = 8765, []

            class W:
                @staticmethod
                def create_window(title, url, width, height):
                    self_outer.opened.append(url)
            self_outer = self
            self._webview = W
    pet = Fake()
    assert pet.open_app("/score") and pet.opened == ["http://127.0.0.1:8765/score"]
    assert not pet.open_app("https://example.com") and not pet.open_app("//example.com/x") and not pet.open_app(7)


# ---- the apps inside the pet -------------------------------------------------------------------

def test_every_linked_app_has_a_panel(tmp_path, monkeypatch):
    from maxio.pet import apps
    monkeypatch.setenv("MAXIO_HOME", str(tmp_path))
    for app_entry in page.APPS:
        if app_entry["path"]:
            pnl = apps.panel(app_entry["key"])
            assert pnl and pnl["title"] == app_entry["label"] and pnl["text"]
            if app_entry["path"] != "pet":  # the guard lives only in the pet: no classic screen to open
                assert any(a["id"].startswith("open:/") for a in pnl["actions"])
    assert apps.panel("nope") is None
    assert apps.panel("score")["big"] == ""  # nothing measured in an empty home
    assert "Not measured yet" in apps.panel("score")["text"]
    assert "No morning brief yet" in apps.panel("desk")["text"]


def test_score_and_brief_panels_show_saved_results(tmp_path, monkeypatch):
    import json
    from datetime import datetime
    from maxio.pet import apps
    monkeypatch.setenv("MAXIO_HOME", str(tmp_path))
    now = datetime.now().astimezone()
    (tmp_path / "scores.json").write_text(json.dumps([{
        "id": "20261128-010500", "at": now.isoformat(timespec="seconds"), "score": 1816, "version": 1, "partial": False,
        "parts": {"gpu_ai": 2017, "cpu": 1697, "memory": 1336}, "measurements": {},
        "rig": {"gpu": "AMD Radeon RX 6650 XT", "vram_gb": 8, "cpu": "Intel Core i5-12400", "ram_gb": 32}}]))
    pnl = apps.panel("score")
    assert pnl["big"] == "1,816" and "**GPU running AI** 2,017" in pnl["text"] and "RX 6650 XT" in pnl["text"]
    (tmp_path / "briefs").mkdir()
    day = now.date().isoformat()
    (tmp_path / "briefs" / f"{day}.json").write_text(json.dumps({
        "date": day, "generated_at": now.isoformat(timespec="seconds"), "headlines": 81,
        "overview": ["Spot fund inflows stayed steady."],
        "coins": [{"symbol": "BTC", "name": "Bitcoin", "tone": 1, "points": ["Funds added about $400M."], "sources": []}]}))
    text = apps.panel("desk")["text"]
    assert "81 headlines" in text and "**BTC** · news tone +1, leaning positive" in text and "Ctrl + V" in text
    assert apps.panel("desk")["actions"][0]["label"] == "Make it again"


def test_image_command_and_bad_actions(tmp_path, monkeypatch):
    from maxio.pet import apps
    monkeypatch.setenv("MAXIO_HOME", str(tmp_path))
    assert apps.is_image_command("/image a red fox") == "a red fox"
    assert apps.is_image_command("  /IMAGE   a red fox ") == "a red fox"
    assert apps.is_image_command("/image") == "" and apps.is_image_command("what is /image?") is None
    assert apps.do("image", 1, text="  ")["error"].startswith("Describe the picture")
    assert apps.do("studio.transcribe", 1, path=str(tmp_path / "missing.mp3"))["error"] == "That file was not found."
    (tmp_path / "notes.txt").write_text("x")
    assert apps.do("ai.pdf", 1, path=str(tmp_path / "notes.txt"))["error"] == "Choose a PDF file."
    assert apps.do("format-disk", 1) == {"ok": False, "error": "Unknown action."}


# ---- voice ---------------------------------------------------------------------------------------

def test_what_a_spoken_sentence_asks_for():
    from maxio.pet import voice
    assert voice.route("Maxio, read this chart.") == {"kind": "chart", "text": "read this chart"}
    assert voice.route("max io what does the chart show")["kind"] == "chart"
    assert voice.route("Hey Maxio, draw me a picture of a red fox in the snow") == \
        {"kind": "image", "text": "a red fox in the snow"} or \
        voice.route("Hey Maxio, draw me a picture of a red fox in the snow")["text"] == "red fox in the snow"
    assert voice.route("Maxio, show me today's news brief")["kind"] == "brief"
    assert voice.route("measure my PC")["kind"] == "score"
    assert voice.route("Maxio, what is a funding rate?") == {"kind": "ask", "text": "what is a funding rate?"}
    assert voice.route("make sense of staking for me")["kind"] in ("ask", "image")  # not a clear picture request
    assert voice.route("Maxio.")["kind"] == "none" and voice.route("   ")["kind"] == "none"


def test_sentence_ends_after_enough_silence():
    from maxio.pet import voice
    quiet, loud = [40.0] * 20, [2400.0] * 30
    assert voice.speech_span(quiet) is None
    assert voice.sentence_done(quiet + loud) is None  # still talking
    assert voice.sentence_done(quiet + loud + [40.0] * 10) is None  # a short pause is not the end
    done = voice.sentence_done(quiet + loud + [40.0] * 40)  # 1.2 s of quiet
    assert done == (12, 57)  # a little padding on both sides of the speech
    block = b"\x10\x27" * voice.BLOCK  # every sample is 10000
    assert voice.loudness(block) == 10000.0 and voice.loudness(b"") == 0.0


def test_chart_command_uses_the_remembered_screen(monkeypatch):
    from maxio.pet import apps
    assert apps.is_chart_command("/chart") == "" and apps.is_chart_command("/chart is this a breakout?") == \
        "is this a breakout?"
    assert apps.is_chart_command("read /chart") is None
    monkeypatch.setitem(apps._screen, "png", b"")
    assert "no recent look at your screen" in apps.do("chart", 1)["error"]
    seen = {}
    monkeypatch.setattr(apps, "read_chart", lambda png, q="": seen.update(png=png, q=q) or {"ok": True, "turn": 3})
    apps.remember_screen(b"PNGDATA")
    assert apps.do("chart", 1, text="is this a breakout?") == {"ok": True, "turn": 3, "earned": 2}
    assert apps.LEDGER.balance() == 2  # reading a chart earns Maxio Points
    assert seen == {"png": b"PNGDATA", "q": "is this a breakout?"}
    monkeypatch.setitem(apps._screen, "at", apps.time.monotonic() - apps.SCREEN_KEEP - 1)  # too old
    assert apps.remembered_screen() == b""


def test_dropped_files_go_where_they_belong(tmp_path, monkeypatch):
    from maxio.pet import apps
    monkeypatch.setenv("MAXIO_HOME", str(tmp_path))
    assert apps.action_for_file("whitepaper.PDF") == "ai.pdf"
    assert apps.action_for_file("btc-4h.png") == "chart.file" and apps.action_for_file("shot.JPG") == "chart.file"
    assert apps.action_for_file("space.mp3") == "studio.transcribe" and apps.action_for_file("call.m4a") == \
        "studio.transcribe"
    assert apps.action_for_file("notes.docx") == "" and apps.action_for_file("noextension") == ""
    assert apps.do("drop", 1, path=str(tmp_path / "notes.docx"))["error"].startswith("I can read PDFs")
    missing = apps.do("drop", 1, path=str(tmp_path / "gone.png"))
    assert missing["ok"] is False and missing["did"] == "chart.file" and "not found" in missing["error"]
    seen = {}
    monkeypatch.setattr(apps, "read_chart", lambda data, q="": seen.update(n=len(data)) or {"ok": True, "turn": 5})
    (tmp_path / "btc.png").write_bytes(b"x" * 10)
    assert apps.do("drop", 1, path=str(tmp_path / "btc.png")) == {"ok": True, "turn": 5, "did": "chart.file",
                                                                      "earned": 2}
    assert seen == {"n": 10}


def test_an_unread_brief_is_news_until_the_desk_is_looked_at(tmp_path, monkeypatch):
    from maxio.desk import store
    monkeypatch.setattr(store, "data_dir", lambda: tmp_path)
    assert store.unread() == ""
    store.save({"date": "2026-11-28"})
    store.save({"date": "2026-11-29"})
    assert store.unread() == "2026-11-29"
    store.mark_seen()
    assert store.unread() == ""
    store.save({"date": "2026-11-30"})
    assert store.unread() == "2026-11-30"


def test_the_idle_pet_steps_aside_for_fullscreen_apps():
    assert [shell.screen_is_taken(s) for s in (1, 2, 3, 4, 5, 7)] == [False, True, True, True, False, False]

    class Fake(shell.Pet):
        def __init__(self):
            self._hwnd, self._open, self._away = 0, False, False

    pet = Fake()
    pet._step_aside(True)  # no window yet: nothing to hide
    assert pet._away is False


def test_starting_maxio_again_calls_the_pet_that_is_here():
    before = page.state()["call"]
    page.pet_call_route()
    assert page.state()["call"] == before + 1


def test_the_pet_introduces_itself_only_once(tmp_path, monkeypatch):
    from maxio.ai import download
    monkeypatch.setattr(download, "data_dir", lambda: tmp_path)
    assert shell.first_meeting() is True
    assert shell.first_meeting() is False


def test_voice_fetches_its_model_before_opening_the_microphone(monkeypatch):
    from maxio.pet import voice
    from maxio.studio import speech
    fetched = []
    monkeypatch.setattr(speech, "installed", lambda model: False)
    monkeypatch.setattr(speech, "ensure", lambda model, status=None: fetched.append(model.id))
    monkeypatch.setattr(voice, "record", lambda: (_ for _ in ()).throw(AssertionError("microphone opened")))
    reply = voice.listen()
    assert reply["ok"] is False and "voice model" in reply["error"]


def _picture_pdf() -> bytes:
    from io import BytesIO

    from PIL import Image, ImageDraw
    page = Image.new("RGB", (850, 1100), "white")
    ImageDraw.Draw(page).text((80, 80), "INVOICE 1042  Total due: 1,250.00 USD", fill="black")
    buf = BytesIO()
    page.save(buf, "PDF")
    return buf.getvalue()


def test_a_scanned_pdf_is_told_apart_and_turned_into_pictures():
    import pytest

    from maxio.ai import pdf
    data = _picture_pdf()
    with pytest.raises(pdf.ScannedPdf):
        pdf.extract_pages(data)
    pictures, total = pdf.render_pages(data)
    assert total == 1 and len(pictures) == 1 and pictures[0][:8] == b"\x89PNG\r\n\x1a\n"


def test_the_pet_can_start_the_model_download(monkeypatch):
    from maxio.pet import apps
    started = []
    monkeypatch.setattr(apps.AI, "start", lambda: started.append(True))
    assert apps.do("ai.setup", 1) == {"ok": True} and started == [True]


def test_the_idle_core_stays_where_it_was_dragged_but_inside_the_screen(tmp_path, monkeypatch):
    from maxio.ai import download
    monkeypatch.setattr(download, "data_dir", lambda: tmp_path)
    work = shell.Rect(0, 0, 1920, 1032)
    assert shell.idle_rect(work, (300, 400)) == shell.Rect(300, 400, shell.IDLE_SIZE, shell.IDLE_SIZE)
    assert shell.idle_rect(work, (5000, -90)) == shell.Rect(1920 - shell.IDLE_SIZE, 0, shell.IDLE_SIZE, shell.IDLE_SIZE)
    assert shell.idle_spot(work, (300, 400)) == {"cx": 400.0, "cy": 500.0}
    assert shell.load_spot() is None
    shell.save_spot((300, 400))
    assert shell.load_spot() == (300, 400)
    shell.save_spot(None)
    assert shell.load_spot() is None


def test_a_new_version_is_offered_with_its_change_log_and_can_be_declined(tmp_path, monkeypatch):
    from maxio import settings, update
    from maxio.ai import download
    from maxio.pet import apps
    monkeypatch.setattr(download, "data_dir", lambda: tmp_path)
    monkeypatch.setattr(settings, "data_dir", lambda: tmp_path, raising=False)
    release = update.Release("9.9.9", update.RELEASES + "v9.9.9/maxio-setup-9.9.9.exe", "a" * 64, 1, "Notes",
                             ("Faster answers.", "A new voice."))
    monkeypatch.setattr(apps.UPDATE, "release", release)
    monkeypatch.setattr(apps.UPDATE, "status", "available")
    settings.put("update_skipped", "")
    try:
        assert page.state()["update"] == "9.9.9"
        panel = apps.panel("update")
        assert "9.9.9" in panel["title"] and "- Faster answers." in panel["text"]
        assert [a["id"] for a in panel["actions"]] == ["update.now", "update.skip"]
        assert apps.do("update.skip", 1) == {"ok": True}
        assert page.state()["update"] == ""  # declined: the pet does not bring it up again
        assert [a["id"] for a in apps.panel("update")["actions"]] == ["update.now"]
    finally:
        settings.put("update_skipped", "")


def test_the_manifest_carries_the_change_log():
    import json

    from maxio import update
    text = json.dumps({"version": "9.9.9", "url": update.RELEASES + "v9.9.9/maxio-setup-9.9.9.exe", "sha256": "b" * 64,
                       "changes": ["One.", "Two."]})
    assert update.parse_manifest(text).changes == ("One.", "Two.")
