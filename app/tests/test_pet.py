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
    assert "background: transparent" in html and "/assets/pet.js" in html
    assert "__APPS__" not in html and '"Private AI"' in html
    opened = [a for a in page.APPS if a["path"]]
    assert {a["path"] for a in opened} == {"/ai", "/score", "/desk", "/studio"}
    assert all(a["path"] == "" for a in page.APPS if a["key"] in ("guard", "earn"))


def test_state_reports_idle_engine(monkeypatch):
    s = page.state()
    assert set(s) == {"ready", "stage", "busy", "working", "phase", "partial", "turn", "error", "tps"}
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
