"""A core that sees context: the window in front says which tool might help right now.

Only the title of the window in front and the name of its program are read, every few seconds,
and only while the pet is idle. Nothing is captured, kept on disk or sent anywhere: the title is
sorted here into one offer ("Read this chart?") or none. The user can switch it off in Settings.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass


@dataclass(frozen=True)
class Offer:
    kind: str  # "chart", "pdf" or "guard"
    say: str  # the question under the idle core
    command: str  # what a tap sends through the one input


OFFERS = {
    "chart": Offer("chart", "Read this chart?", "/chart"),
    "pdf": Offer("pdf", "Summarise a PDF?", "/pdf"),
    "guard": Offer("guard", "Check a wallet?", "/guard"),
}

# Charting sites and exchanges, as they appear in a browser tab or a desktop app's title.
_CHART = re.compile(r"\b(?:tradingview|binance|bybit|okx|coinbase advanced|kraken pro|bitget|kucoin|hyperliquid|"
                    r"dexscreener|birdeye|geckoterminal|mexc|gate\.io|bitfinex|deribit|metatrader|mt[45])\b", re.I)
_PAIR = re.compile(r"\b[A-Z0-9]{2,10}(?:/|-)?(?:USDT|USDC|USD|EUR|BTC|ETH|PERP)\b")
_PRICE = re.compile(r"\d[\d.,]{2,}")
_PDF_APPS = {"acrord32.exe", "acrobat.exe", "sumatrapdf.exe", "foxitpdfreader.exe", "foxitreader.exe",
             "pdfxedit.exe", "pdfgear.exe"}
_PDF_TITLE = re.compile(r"\.pdf\b", re.I)
_GUARD = re.compile(r"\b(?:etherscan|basescan|arbiscan|bscscan|polygonscan|snowtrace|"
                    r"revoke\.cash|metamask|rabby|token approvals?)\b", re.I)
# Places where an offer would only get in the way.
_SKIP_APPS = {"explorer.exe", "searchhost.exe", "shellexperiencehost.exe", "lockapp.exe",
              "startmenuexperiencehost.exe", "taskmgr.exe"}


def classify(title: str, exe: str = "") -> Offer | None:
    """The offer for a window with this title, run by this program (its file name), or None."""
    title, exe = (title or "").strip(), (exe or "").strip().lower()
    if not title or exe in _SKIP_APPS or title == "maxio" or title.startswith("maxio "):
        return None
    if exe in _PDF_APPS or _PDF_TITLE.search(title):
        return OFFERS["pdf"]
    if _GUARD.search(title):
        return OFFERS["guard"]
    if _CHART.search(title) or (_PAIR.search(title) and _PRICE.search(title)):
        return OFFERS["chart"]
    return None


class Context:
    """The offer of the moment, kept in the server's memory only.

    A window the user already acted on, or waved away, gets no second offer while this maxio
    runs. An offer is dropped after ``ttl`` seconds without news from the shell, so a closed
    chart is not offered forever.
    """

    def __init__(self, ttl: float = 30.0, clock=time.monotonic) -> None:
        self._ttl, self._clock = ttl, clock
        self._title = ""
        self._offer: Offer | None = None
        self._seen = 0.0
        self._done: list[str] = []  # titles the user acted on or dismissed, newest last
        self.enabled = True

    def report(self, title: str, exe: str = "") -> Offer | None:
        """The shell says which window is in front now."""
        self._title, self._seen = (title or "")[:300], self._clock()
        offer = classify(self._title, exe) if self.enabled else None
        self._offer = None if self._title in self._done else offer
        return self._offer

    def current(self) -> Offer | None:
        if not self.enabled or (self._offer and self._clock() - self._seen > self._ttl):
            self._offer = None
        return self._offer

    def settle(self) -> None:
        """The user took the offer or said no: none again for this window."""
        if self._title and self._title not in self._done:
            self._done = (self._done + [self._title])[-200:]
        self._offer = None


# ---- Windows: the window in front ------------------------------------------------------------

def foreground(skip_hwnd: int = 0) -> tuple[str, str] | None:
    """(title, program file name) of the window in front, or None when it is ours or there is none."""
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    user32.GetForegroundWindow.restype = ctypes.c_void_p
    hwnd = user32.GetForegroundWindow()
    if not hwnd or hwnd == skip_hwnd:
        return None
    hwnd = ctypes.c_void_p(hwnd)
    length = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(min(max(length, 0), 400) + 1)
    user32.GetWindowTextW(hwnd, buf, len(buf))
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    exe = ""
    try:
        import os
        import psutil
        if pid.value == os.getpid():
            return None  # one of maxio's own windows
        exe = psutil.Process(pid.value).name()
    except Exception:
        pass
    return buf.value, exe
