"""Ten synthetic chart screenshots with known answers, and a runner that grades the chart reader.

    python evals/chart_cases.py make   # draw evals/charts/*.png
    python evals/chart_cases.py run    # ask the local vision model about each, write evals/results.json

Each chart is drawn like an exchange screenshot (dark theme, price axis on the right, volume
at the bottom) around a known pattern and known levels. A reading passes when it names the
pattern, gets the direction right, quotes at least one key level within 3%, and ends with
the disclaimer.
"""

from __future__ import annotations

import json
import math
import random
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).parent
OUT = HERE / "charts"


@dataclass
class Case:
    name: str
    pair: str
    timeframe: str
    path: list[tuple[float, float]]  # (position 0..1, price) keypoints the candles follow
    pattern: list[str]  # any of these in the answer counts as naming the pattern
    trend: str  # "up", "down" or "sideways"
    levels: list[float]  # key support / resistance prices
    ma: bool = False  # draw a 20-period moving average


CASES = [
    Case("01-uptrend", "BTCUSDT", "4h",
         [(0, 58200), (.18, 61800), (.27, 60400), (.45, 65300), (.55, 63600), (.75, 69200), (.85, 67700), (1, 71800)],
         ["uptrend", "higher high", "higher low", "ascending channel", "rising channel"], "up", [71800, 58200], ma=True),
    Case("02-downtrend", "ETHUSDT", "1D",
         [(0, 4180), (.15, 3840), (.24, 3990), (.42, 3520), (.52, 3660), (.72, 3180), (.82, 3300), (1, 2920)],
         ["downtrend", "lower high", "lower low", "descending channel", "falling channel"], "down", [4180, 2920], ma=True),
    Case("03-double-top", "SOLUSDT", "4h",
         [(0, 142), (.3, 190), (.48, 171), (.66, 190), (.85, 165), (1, 160)],
         ["double top"], "down", [190, 171]),
    Case("04-double-bottom", "XRPUSDT", "1h",
         [(0, 0.6200), (.3, 0.4800), (.48, 0.5500), (.66, 0.4800), (.88, 0.5800), (1, 0.6000)],
         ["double bottom"], "up", [0.48, 0.55]),
    Case("05-range", "BNBUSDT", "4h",
         [(0, 600), (.1, 620), (.22, 580), (.36, 620), (.5, 580), (.64, 620), (.78, 580), (.92, 620), (1, 604)],
         ["range", "sideways", "consolidat", "rectangle"], "sideways", [580, 620]),
    Case("06-ascending-triangle", "AVAXUSDT", "4h",
         [(0, 33.0), (.14, 42.0), (.3, 35.5), (.46, 42.0), (.6, 38.0), (.74, 42.0), (.86, 40.0), (1, 41.8)],
         ["ascending triangle"], "up", [42.0]),
    Case("07-breakout", "LINKUSDT", "1D",
         [(0, 14.2), (.12, 16.0), (.24, 14.1), (.36, 16.0), (.48, 14.2), (.6, 16.0), (.7, 15.2), (.82, 17.6), (1, 19.1)],
         ["breakout", "broke out", "breaks out", "broke above", "breaking above", "broken above", "broke through"],
         "up", [16.0, 14.1]),
    Case("08-breakdown", "DOGEUSDT", "4h",
         [(0, 0.1700), (.12, 0.1800), (.24, 0.1600), (.36, 0.1800), (.48, 0.1600), (.6, 0.1790), (.7, 0.1650),
          (.82, 0.1500), (1, 0.1380)],
         ["breakdown", "broke down", "breaks down", "broke below", "breaking below", "broken below"], "down",
         [0.16, 0.18]),
    Case("09-head-and-shoulders", "ADAUSDT", "1D",
         [(0, 0.400), (.16, 0.520), (.28, 0.450), (.46, 0.600), (.62, 0.450), (.76, 0.520), (.9, 0.450), (1, 0.415)],
         ["head and shoulders", "head-and-shoulders"], "down", [0.45, 0.60]),
    Case("10-descending-triangle", "BTCUSDT", "1D",
         [(0, 70000), (.14, 60000), (.3, 67500), (.46, 60000), (.6, 64800), (.74, 60000), (.86, 62400), (1, 60200)],
         ["descending triangle"], "down", [60000]),
]

# ---- drawing ------------------------------------------------------------------------------

W, H = 1200, 700
BG, GRID, TEXT, DIM = (19, 23, 34), (36, 41, 56), (209, 212, 220), (120, 126, 140)
UP, DOWN, MA = (38, 166, 154), (239, 83, 80), (255, 183, 77)
PLOT = (16, 56, 1100, 560)  # left, top, right, bottom of the candle area
VOL = (16, 580, 1100, 676)
N = 90


def _font(size: int) -> ImageFont.ImageFont:
    for name in ("arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def candles(case: Case, seed: int) -> list[tuple[float, float, float, float, float]]:
    """(open, high, low, close, volume) following the keypoints, with a little noise."""
    rnd = random.Random(seed)
    pts = case.path
    lo, hi = min(p for _, p in pts), max(p for _, p in pts)
    span = hi - lo

    def at(x: float) -> float:
        for (x0, p0), (x1, p1) in zip(pts, pts[1:]):
            if x0 <= x <= x1:
                return p0 + (p1 - p0) * (x - x0) / (x1 - x0)
        return pts[-1][1]

    pivots = {round(x * (N - 1)): p for x, p in pts}
    out, prev = [], pts[0][1]
    for i in range(N):
        close = pivots.get(i, at(i / (N - 1)) + rnd.gauss(0, span * 0.016))
        close = min(max(close, lo), hi)  # pivots touch the level exactly, nothing pokes past it
        o = prev
        high = min(max(o, close) + abs(rnd.gauss(0, span * 0.012)), hi)
        low = max(min(o, close) - abs(rnd.gauss(0, span * 0.012)), lo)
        vol = rnd.uniform(0.4, 1.0) * (1.8 if abs(close - o) > span * 0.03 else 1.0)
        out.append((o, high, low, close, vol))
        prev = close
    return out


def _ticks(lo: float, hi: float, count: int = 7) -> tuple[list[float], float]:
    raw = (hi - lo) / count
    mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)
    first = math.ceil(lo / step) * step
    return [first + k * step for k in range(int((hi - first) / step) + 1)], step


def _fmt(p: float, step: float) -> str:
    decimals = max(0, -math.floor(math.log10(step)))
    if round(step * 10 ** decimals, 6) % 1:  # steps like 0.025 need one more digit
        decimals += 1
    return f"{p:,.{min(decimals, 4)}f}"


def _price(p: float) -> str:
    """Prices the way exchanges print them: fewer decimals for bigger numbers."""
    decimals = 2 if p >= 10 else 3 if p >= 1 else 4
    return f"{p:,.{0 if p >= 1000 else decimals}f}"


def _dim(col: tuple[int, int, int]) -> tuple[int, ...]:
    return tuple(int(c * 0.55 + b * 0.45) for c, b in zip(col, BG))


def draw(case: Case, seed: int = 7) -> Image.Image:
    data = candles(case, seed)
    lo, hi = min(c[2] for c in data), max(c[1] for c in data)
    pad = (hi - lo) * 0.08
    lo, hi = lo - pad, hi + pad
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    small, mid, big = _font(13), _font(15), _font(18)
    l, t, r, b = PLOT

    def y(p: float) -> float:
        return b - (p - lo) / (hi - lo) * (b - t)

    ticks, step = _ticks(lo, hi)
    for p in ticks:
        d.line([(l, y(p)), (r, y(p))], fill=GRID)
        d.text((r + 10, y(p) - 8), _fmt(p, step), fill=DIM, font=small)
    slot = (r - l) / N
    for i in range(0, N, 15):
        x = l + slot * (i + 0.5)
        d.line([(x, t), (x, VOL[3])], fill=GRID)
    for i, (o, h, lw, c, v) in enumerate(data):
        x = l + slot * (i + 0.5)
        col = UP if c >= o else DOWN
        d.line([(x, y(h)), (x, y(lw))], fill=col, width=1)
        top, bot = sorted((y(o), y(c)))
        d.rectangle([x - slot * 0.32, top, x + slot * 0.32, max(bot, top + 1)], fill=col)
        vh = (VOL[3] - VOL[1]) * v / 1.8
        d.rectangle([x - slot * 0.32, VOL[3] - vh, x + slot * 0.32, VOL[3]], fill=_dim(col))
    if case.ma:
        closes = [c[3] for c in data]
        d.line([(l + slot * (i + 0.5), y(sum(closes[i - 19:i + 1]) / 20)) for i in range(19, N)], fill=MA, width=2)
        d.text((l + 4, t + 6), "MA 20", fill=MA, font=small)
    o, h, lw, c, _ = data[-1]
    col = UP if c >= o else DOWN
    d.rectangle([r + 4, y(c) - 10, W - 4, y(c) + 10], fill=col)
    d.text((r + 10, y(c) - 8), _price(c), fill=(255, 255, 255), font=small)
    d.text((l, 14), f"{case.pair} · {case.timeframe} · Spot", fill=TEXT, font=big)
    d.text((l + 250, 17), f"O {_price(o)}  H {_price(h)}  L {_price(lw)}  C {_price(c)}",
           fill=DIM, font=mid)
    d.text((VOL[0] + 4, VOL[1] + 2), "Volume", fill=DIM, font=small)
    return img


def make() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for case in CASES:
        draw(case).save(OUT / f"{case.name}.png")
        print("drew", case.name)


# ---- grading --------------------------------------------------------------------------------

_NUM = re.compile(r"(?<![\w.])\$?(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)(\s?[kK]\b)?")
_TREND = {"up": ["uptrend", "upward", "bullish", "rising", "higher high", "higher low", "upside", "recover",
                 "rebound", "rall", "breakout", "broke above"],
          "down": ["downtrend", "downward", "bearish", "falling", "declin", "lower high", "lower low",
                   "downside", "drop", "sell-off", "breakdown", "broke below"],
          "sideways": ["sideways", "range", "consolidat", "flat", "neutral", "no clear trend"]}


def numbers(text: str) -> list[float]:
    out = []
    for m in _NUM.finditer(text):
        v = float(m.group(1).replace(",", ""))
        out.append(v * 1000 if m.group(2) else v)
    return out


_NEGATED = ("no ", "not ", "such as", "rather than", "isn't", "unlike", "instead of")


def names_pattern(case: Case, answer: str) -> bool:
    """The Pattern paragraph names the pattern in a clause that doesn't deny it
    ("no clear pattern such as a double top" does not count)."""
    low = answer.lower()
    m = re.search(r"\*\*pattern\*\*:?(.*)", low)
    para = m.group(1) if m else low
    for clause in re.split(r"[.;]", para):
        if any(p in clause for p in case.pattern) and not any(n in f" {clause}" for n in _NEGATED):
            return True
    return False


def grade(case: Case, answer: str) -> dict:
    low = answer.lower()
    nums = numbers(answer)
    checks = {
        "pattern": names_pattern(case, answer),
        "trend": any(w in low for w in _TREND[case.trend]),
        "level": any(abs(n - lv) / lv <= 0.03 for lv in case.levels for n in nums),
        "disclaimer": "not financial advice" in low.rsplit("\n", 1)[-1],
    }
    return {"ok": all(checks.values()), "checks": checks}


def run() -> int:
    sys.path.insert(0, str(HERE.parent))
    from maxio.ai.service import AiService
    from maxio.desk import chart
    from maxio.hardware import read_rig

    if not OUT.exists():
        make()
    gpu = read_rig().main_gpu
    ai = AiService(vram_gb=gpu.vram_gb if gpu else 0.0)
    only = sys.argv[2:]  # optional case names to rerun
    results, passed = [], 0
    for case in CASES:
        if only and case.name not in only:
            continue
        b64, png = chart.prepare((OUT / f"{case.name}.png").read_bytes())
        started = time.monotonic()
        survey, brief = chart.plan(png, chart.DEFAULT_QUESTION)
        assert ai.look(b64, chart.DEFAULT_QUESTION, chart.SYSTEM, chart.finish, survey, brief), "engine busy"
        while ai.snapshot().busy:
            time.sleep(0.2)
        snap = ai.snapshot()
        if snap.error:
            raise SystemExit(snap.error)
        g = grade(case, snap.partial)
        passed += g["ok"]
        results.append({"case": case.name, **g, "seconds": round(time.monotonic() - started, 1),
                        "tps": round(snap.last.tokens_per_second, 1), "answer": snap.partial})
        missing = " ".join(k for k, v in g["checks"].items() if not v)
        print(f"{'PASS' if g['ok'] else 'FAIL'} {case.name:26} {results[-1]['seconds']:5.1f}s"
              f" {results[-1]['tps']:5.1f} tok/s {('missing: ' + missing) if missing else ''}", flush=True)
    (HERE / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"{passed}/{len(results)} passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "make"
    if cmd == "make":
        make()
    elif cmd == "run":
        raise SystemExit(run())
    else:
        raise SystemExit(__doc__)
