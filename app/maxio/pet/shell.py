"""The pet's body on the desktop: one frameless, see-through, always-on-top window.

    python -m maxio --pet

Idle, the window is a small square in the bottom right corner holding the core. Called
(Ctrl + Space, a click on the core, or the tray icon), it grows to the whole work area, so
the page can dim the desktop and lay text over it without any window frame. This process
owns only the window, the global shortcut and the tray icon; everything else (AI, scores,
news) runs in the maxio server it starts as a child, and the page talks to that.

Windows only, by design of the tricks used: per-pixel transparency comes from a black form
plus DWM "blur behind" with an empty region, the way Tauri-style overlay windows do it.
"""

from __future__ import annotations

import ctypes
import json
import subprocess
import sys
import threading
import time
import urllib.request
from ctypes import wintypes
from dataclasses import dataclass

from .. import runtime

IDLE_SIZE = 200  # the idle window, a square around the core
MARGIN = 18  # distance from the edges of the work area
HOTKEY_ID = 1
MOD_CONTROL, MOD_NOREPEAT, VK_SPACE, WM_HOTKEY = 0x0002, 0x4000, 0x20, 0x0312


@dataclass(frozen=True)
class Rect:
    x: int
    y: int
    w: int
    h: int


def idle_rect(work: Rect, spot: tuple[int, int] | None = None) -> Rect:
    """Where the idle window sits: bottom right of the work area (above the taskbar), or where the
    user dragged it, kept inside the work area."""
    if spot is None:
        return Rect(work.x + work.w - IDLE_SIZE - MARGIN, work.y + work.h - IDLE_SIZE - MARGIN, IDLE_SIZE, IDLE_SIZE)
    x = min(max(spot[0], work.x), work.x + work.w - IDLE_SIZE)
    y = min(max(spot[1], work.y), work.y + work.h - IDLE_SIZE)
    return Rect(x, y, IDLE_SIZE, IDLE_SIZE)


def _spot_file():
    from ..ai import download
    return download.data_dir() / "pet-spot.json"


def load_spot() -> tuple[int, int] | None:
    """Where the user last left the idle core, if they ever moved it."""
    try:
        data = json.loads(_spot_file().read_text(encoding="utf-8"))
        return int(data["x"]), int(data["y"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def save_spot(spot: tuple[int, int] | None) -> None:
    try:
        if spot is None:
            _spot_file().unlink(missing_ok=True)
        else:
            _spot_file().write_text(json.dumps({"x": spot[0], "y": spot[1]}), encoding="utf-8")
    except OSError:
        pass


def idle_spot(work: Rect, spot: tuple[int, int] | None = None) -> dict:
    """The idle core's centre in the coordinates of the expanded window: the core flies from and to it."""
    r = idle_rect(work, spot)
    return {"cx": r.x - work.x + r.w / 2, "cy": r.y - work.y + r.h / 2}


def work_area() -> Rect:
    rect = wintypes.RECT()
    ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0)  # SPI_GETWORKAREA
    return Rect(rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top)


def screen_is_taken(state: int) -> bool:
    """SHQueryUserNotificationState: 2 a fullscreen app, 3 a fullscreen game, 4 a presentation."""
    return state in (2, 3, 4)


def fullscreen_app_running() -> bool:
    state = ctypes.c_int(0)
    try:
        failed = ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state))
    except (AttributeError, OSError):
        return False
    return failed == 0 and screen_is_taken(state.value)


class _BlurBehind(ctypes.Structure):
    _fields_ = [("dwFlags", ctypes.c_ulong), ("fEnable", ctypes.c_int), ("hRgnBlur", ctypes.c_void_p),
                ("fTransitionOnMaximized", ctypes.c_int)]


def server_running(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/version", timeout=1.5) as r:
            return r.status == 200 and r.read().decode("utf-8", "replace").startswith("maxio ")
    except (OSError, ValueError):
        return False


def start_server(port: int) -> subprocess.Popen | None:
    """Start the maxio server (no window of its own) unless one already answers on the port."""
    if server_running(port):
        return None
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    proc = subprocess.Popen(runtime.self_command("--browser", "--port", str(port)), creationflags=flags)
    from ..ai.winjob import bind_to_this_process
    bind_to_this_process(proc)  # the server never outlives the pet
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        if server_running(port):
            return proc
        if proc.poll() is not None:
            break
        time.sleep(0.3)
    raise RuntimeError("The maxio server did not start")


def call_running_pet(port: int) -> None:
    req = urllib.request.Request(f"http://127.0.0.1:{port}/pet/call", data=b"{}",
                                 headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req, timeout=3).close()
    except OSError:
        pass


def only_pet(port: int = 8765) -> object | None:
    """A named Windows mutex: None when another pet already holds it."""
    kernel32 = ctypes.windll.kernel32
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    handle = kernel32.CreateMutexW(None, False, f"maxio-pet-{port}")  # one pet for each port
    if not handle or kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        return None
    return handle


def first_meeting() -> bool:
    """True once: the very first time the pet runs on this PC, so it can introduce itself."""
    from ..ai import download
    mark = download.data_dir() / "pet-met.txt"
    if mark.exists():
        return False
    try:
        mark.write_text("met", encoding="utf-8")
    except OSError:
        pass
    return True


class Pet:
    def __init__(self, port: int, introduce: bool = False) -> None:
        import webview
        self._webview = webview
        self._port = port
        self._work = work_area()
        self._hwnd = 0
        self._spot = load_spot()  # where the user dragged the idle core, if anywhere
        self._introduce = introduce
        self._open = False  # called and covering the screen
        self._away = False  # hidden because a fullscreen app has the screen
        spot = idle_rect(self._work, self._spot)
        self._window = webview.create_window(
            "maxio", url=f"http://127.0.0.1:{port}/pet", width=spot.w, height=spot.h, x=spot.x, y=spot.y,
            frameless=True, transparent=True, on_top=True, easy_drag=False, resizable=False, shadow=False,
            js_api=self)
        self._window.events.shown += lambda: threading.Timer(0.4, self._make_glass).start()
        self._window.events.loaded += self._watch_drops

    # ---- window tricks ------------------------------------------------------------------------
    def _make_glass(self) -> None:
        """Per-pixel transparency, and no taskbar button: the pet is not a window to switch to."""
        from System import Action
        from System.Drawing import Color
        form = self._window.native

        def apply() -> None:
            form.BackColor = Color.Black
            form.ShowInTaskbar = False
            self._hwnd = form.Handle.ToInt64()
            gdi = ctypes.windll.gdi32
            gdi.CreateRectRgn.restype = ctypes.c_void_p
            blur = _BlurBehind(0x1 | 0x2, 1, gdi.CreateRectRgn(0, 0, -1, -1), 0)
            ctypes.windll.dwmapi.DwmEnableBlurBehindWindow(ctypes.c_void_p(self._hwnd), ctypes.byref(blur))

        form.Invoke(Action(apply))
        self.collapse()  # the exact idle spot (a new window is placed a few pixels off)
        if self._introduce:  # first time on this PC: come out and say how to call it
            threading.Timer(2.5, lambda: self._window.evaluate_js(
                "window.maxioPet && maxioPet.summon().then(maxioPet.hello)")).start()

    def _watch_drops(self) -> None:
        """A file dropped on the core (or anywhere on the open pet) is handed to the page with its path."""
        try:
            from webview.dom import DOMEventHandler
            doc = self._window.dom.document
            doc.events.dragover += DOMEventHandler(lambda e: None, True, True)
            doc.events.drop += DOMEventHandler(self._on_drop, True, True)
        except Exception:
            pass  # dropping is a convenience; the file dialog still works

    def _on_drop(self, event: dict) -> None:
        files = ((event or {}).get("dataTransfer") or {}).get("files") or []
        path = files[0].get("pywebviewFullPath") if files else None
        if path:
            self._window.evaluate_js(f"window.maxioPet && maxioPet.dropped({json.dumps(str(path))})")

    def _step_aside(self, away: bool) -> None:
        """Hide the idle core under a game, a film or a presentation; come back without taking focus."""
        if not self._hwnd or away == self._away or (away and self._open):
            return
        self._away = away
        ctypes.windll.user32.ShowWindow(ctypes.c_void_p(self._hwnd), 0 if away else 4)  # SW_HIDE / SW_SHOWNOACTIVATE

    def _focus(self) -> None:
        if self._hwnd:
            ctypes.windll.user32.SetForegroundWindow(ctypes.c_void_p(self._hwnd))

    # ---- called by the page (window.pywebview.api); names without "_" are exposed to it ----------
    def expand(self) -> dict:
        """Grow to the whole work area. Returns where the idle core was, in the new window."""
        self._remember_screen()
        self._open = True
        self._work = work_area()
        self._window.move(self._work.x, self._work.y)
        self._window.resize(self._work.w, self._work.h)
        self._focus()
        return idle_spot(self._work, self._spot)

    def idle_spot(self) -> dict:
        return idle_spot(self._work, self._spot)

    def drag(self) -> bool:
        """The mouse went down on the idle core: follow it until the button is released. Returns
        False when it never really moved (a click, which calls the pet instead)."""
        if self._open or not self._hwnd:
            return False
        user32 = ctypes.windll.user32
        point, rect = wintypes.POINT(), wintypes.RECT()
        user32.GetCursorPos(ctypes.byref(point))
        user32.GetWindowRect(ctypes.c_void_p(self._hwnd), ctypes.byref(rect))
        start, origin, moved, where = (point.x, point.y), (rect.left, rect.top), False, None
        work = work_area()
        while user32.GetAsyncKeyState(0x01) & 0x8000:  # left button still down
            user32.GetCursorPos(ctypes.byref(point))
            dx, dy = point.x - start[0], point.y - start[1]
            if not moved and abs(dx) + abs(dy) < 6:
                time.sleep(0.01)
                continue
            moved = True
            spot = idle_rect(work, (origin[0] + dx, origin[1] + dy))
            where = (spot.x, spot.y)
            user32.SetWindowPos(ctypes.c_void_p(self._hwnd), None, spot.x, spot.y, 0, 0, 0x0001 | 0x0004 | 0x0010)
            time.sleep(1 / 120)
        if moved and where:
            self._work, self._spot = work, where
            save_spot(where)
        return moved

    def _home(self) -> None:
        """Back to the bottom right corner (tray menu)."""
        self._spot = None
        save_spot(None)
        if not self._open:
            self.collapse()

    def _remember_screen(self) -> None:
        """Hand the server what is on screen right now, so "read this chart" can look at it.
        It stays in the server's memory for a few minutes and is never written to disk."""
        try:
            from PIL import ImageGrab
            shot = ImageGrab.grab()
        except Exception:
            return

        def send() -> None:
            import io
            buf = io.BytesIO()
            shot.save(buf, "PNG")
            req = urllib.request.Request(f"http://127.0.0.1:{self._port}/pet/screen", data=buf.getvalue(),
                                         headers={"Content-Type": "application/octet-stream"})
            try:
                urllib.request.urlopen(req, timeout=10).close()
            except OSError:
                pass

        threading.Thread(target=send, daemon=True, name="pet-screen").start()

    def collapse(self) -> bool:
        spot = idle_rect(self._work, self._spot)
        self._window.resize(spot.w, spot.h)
        self._window.move(spot.x, spot.y)
        self._open = False
        return True

    def open_app(self, path: str) -> bool:
        """Open one of the app screens in an ordinary window (until it lives in the pet too)."""
        if not isinstance(path, str) or not path.startswith("/") or "//" in path:
            return False
        self._webview.create_window("maxio", url=f"http://127.0.0.1:{self._port}{path}", width=1280, height=800)
        return True

    def pick_file(self, kind: str) -> str:
        """Let the user choose a recording or a PDF; returns its path, or '' if they cancelled."""
        types = {"audio": ("Recordings (*.mp3;*.wav;*.flac;*.ogg;*.m4a;*.aac;*.mp4;*.webm;*.mkv;*.mov)",),
                 "media": ("Videos and pictures (*.mp4;*.mov;*.mkv;*.webm;*.avi;*.m4v;*.png;*.jpg;*.jpeg;*.webp;*.bmp)",),
                 "pdf": ("PDF documents (*.pdf)",)}.get(kind)
        if types is None:
            return ""
        chosen = self._window.create_file_dialog(self._webview.FileDialog.OPEN, allow_multiple=False, file_types=types)
        return str(chosen[0]) if chosen else ""

    def reveal(self, path: str) -> bool:
        """Open the folder of a file maxio made, with the file selected. Only files maxio names itself."""
        from pathlib import Path
        target = Path(str(path))
        if "-maxio-" not in target.name or not target.is_file():
            return False
        subprocess.Popen(["explorer", "/select,", str(target)])
        return True

    # ---- called from this process -----------------------------------------------------------------
    def _toggle(self) -> None:
        self._step_aside(False)  # called by shortcut during a game: come out
        self._window.evaluate_js("window.maxioPet && maxioPet.toggle()")

    def _quit(self) -> None:
        for w in list(self._webview.windows):
            w.destroy()


def listen_for_hotkey(pet: Pet) -> None:
    """Ctrl + Space anywhere in Windows calls the pet or sends it back."""
    def loop() -> None:
        user32 = ctypes.windll.user32
        if not user32.RegisterHotKey(None, HOTKEY_ID, MOD_CONTROL | MOD_NOREPEAT, VK_SPACE):
            return  # another program owns the shortcut; the tray icon and a click still work
        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == WM_HOTKEY and msg.wParam == HOTKEY_ID:
                pet._toggle()

    threading.Thread(target=loop, daemon=True, name="pet-hotkey").start()


def watch_for_fullscreen(pet: Pet) -> None:
    """The idle core never sits on top of a game, a film or a presentation."""
    def loop() -> None:
        while True:
            time.sleep(2.0)
            if not pet._open:
                pet._step_aside(fullscreen_app_running())

    threading.Thread(target=loop, daemon=True, name="pet-fullscreen").start()


def watch_context(pet: Pet, port: int, every: float = 3.0, refresh: float = 15.0) -> None:
    """Tell the server which window is in front, so the idle core can offer the right tool. Only the
    title and the program name, only while the pet is idle, and only to this PC's maxio server."""
    from .context import foreground

    def loop() -> None:
        last, sent_at = None, 0.0
        while True:
            time.sleep(every)
            if pet._open or pet._away:
                continue
            try:
                now = foreground(pet._hwnd)
            except Exception:
                continue
            if now is None or (now == last and time.monotonic() - sent_at < refresh):
                continue
            last, sent_at = now, time.monotonic()
            body = json.dumps({"title": now[0], "exe": now[1]}).encode("utf-8")
            req = urllib.request.Request(f"http://127.0.0.1:{port}/pet/context", data=body,
                                         headers={"Content-Type": "application/json"})
            try:
                urllib.request.urlopen(req, timeout=3).close()
            except OSError:
                pass

    threading.Thread(target=loop, daemon=True, name="pet-context").start()


def announce_updates(port: int, tray) -> None:
    """A newer maxio: a tray note says so once, so the ripple on the core has an explanation."""
    def loop() -> None:
        told = ""
        while True:
            time.sleep(120)
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/pet/state", timeout=5) as r:
                    version = json.load(r).get("update") or ""
            except (OSError, ValueError):
                continue
            if version and version != told:
                told = version
                try:
                    tray.notify(f"Version {version} is ready. Call maxio (Ctrl + Space) to see what is new.",
                                "A new maxio")
                except Exception:
                    pass

    threading.Thread(target=loop, daemon=True, name="pet-update-note").start()


def start_tray(pet: Pet):
    """The pet has no taskbar button, so the tray icon is how to call it by mouse and how to quit."""
    try:
        import pystray
        from PIL import Image
    except ImportError:
        return None
    image = Image.open(runtime.PACKAGE / "assets" / "maxio.ico")
    menu = pystray.Menu(
        pystray.MenuItem("Call maxio (Ctrl + Space)", lambda: pet._toggle(), default=True),
        pystray.MenuItem("Put maxio back in its corner", lambda: pet._home()),
        pystray.MenuItem("Open the classic window", lambda: pet.open_app("/")),
        pystray.MenuItem("Quit maxio", lambda: pet._quit()))
    icon = pystray.Icon("maxio", image, "maxio", menu)
    icon.run_detached()
    return icon


def quit_with_server(pet: Pet, server: subprocess.Popen) -> None:
    """When the server goes (an update is being installed, or it crashed), the pet goes too."""
    def loop() -> None:
        server.wait()
        pet._quit()

    threading.Thread(target=loop, daemon=True, name="pet-server-watch").start()


def run(port: int = 8765) -> None:
    import webview
    mutex = only_pet(port)  # kept until this process ends
    if mutex is None:
        call_running_pet(port)  # maxio was started twice: the pet that is here comes out
        return
    server = start_server(port)
    pet = Pet(port, introduce=first_meeting())
    if server is not None:
        quit_with_server(pet, server)
    listen_for_hotkey(pet)
    watch_for_fullscreen(pet)
    watch_context(pet, port)
    tray = start_tray(pet)
    if tray is not None:
        announce_updates(port, tray)
    try:
        webview.start()
    finally:
        if tray is not None:
            tray.stop()
        if server is not None and server.poll() is None:
            server.terminate()
