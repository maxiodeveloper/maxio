"""Measure a candlestick screenshot: find the candles by colour, the swings, and the pattern.

Small vision models describe a chart well but misjudge its geometry (which peak is higher,
whether two lows match). Pixels don't: this module measures the shape exactly, and the
model only has to read the price axis and explain. Works on the usual green/red candles of
exchanges and charting sites; anything else returns None and the model reads it alone.
Heights are pixels above the bottom of the price pane, so higher means a higher price.
"""

from __future__ import annotations

import io
from dataclasses import dataclass, field

from PIL import Image, ImageChops

# A swing is a move of this share of the visible range. Patterns are looked for in the big
# swings first, so a small bounce doesn't hide a double top, then in the smaller ones.
SWINGS = (0.15, 0.08)
TRENDS = ("uptrend", "downtrend")
NO_PATTERN = "no clear pattern"
MIN_CANDLES = 15


@dataclass
class Candle:
    x: int
    high: float
    low: float
    close: float
    up: bool


@dataclass
class Pivot:
    i: int  # candle index
    kind: str  # "H" (peak) or "L" (trough)
    v: float


@dataclass
class Shape:
    candles: list[Candle]
    pivots: list[Pivot]
    pattern: str  # e.g. "double top", "uptrend", "no clear pattern"
    levels: dict[str, float] = field(default_factory=dict)  # name -> height, e.g. {"neckline": 212.0}
    note: str = ""  # one plain sentence on what the pattern is made of

    @property
    def top(self) -> float:
        return max(c.high for c in self.candles)

    @property
    def bottom(self) -> float:
        return min(c.low for c in self.candles)

    @property
    def last(self) -> float:
        return self.candles[-1].close


# ---- finding candles ----------------------------------------------------------------------

def _gt(a: Image.Image, b: Image.Image, margin: int) -> Image.Image:
    """255 where a > b + margin, else 0."""
    return ImageChops.subtract(a, b).point(lambda v: 255 if v > margin else 0)


def colour_masks(img: Image.Image) -> tuple[Image.Image, Image.Image]:
    """Green-ish and red-ish candle pixels. Yellow and orange moving averages, blue lines,
    grey text and grid don't count."""
    r, g, b = img.convert("RGB").split()
    up = ImageChops.multiply(_gt(g, r, 45), _gt(g, b.point(lambda v: int(v * 0.8)), 5))
    down = ImageChops.multiply(ImageChops.multiply(_gt(r, g, 55), _gt(r, b, 25)),
                               _gt(r.point(lambda v: int(v * 0.62)), g, 0))
    return up, down


def _bands(counts: list[int], gap: int = 3) -> list[tuple[int, int]]:
    out: list[list[int]] = []
    for y, n in enumerate(counts):
        if n:
            if out and y - out[-1][1] <= gap:
                out[-1][1] = y
            else:
                out.append([y, y])
    return [(a, b) for a, b in out]


def _first(col: bytes) -> int:
    return len(col) - len(col.lstrip(b"\x00"))


def _last(col: bytes) -> int:
    return len(col.rstrip(b"\x00")) - 1


def find_candles(img: Image.Image) -> list[Candle]:
    up, down = colour_masks(img)
    both = ImageChops.lighter(up, down)
    w, h = both.size
    data = both.tobytes()
    rows = [w - data[y * w:(y + 1) * w].count(0) for y in range(h)]
    bands = _bands(rows)
    if not bands:
        return []
    y0, y1 = max(bands, key=lambda b: b[1] - b[0])  # the price pane is the tallest
    ph = y1 - y0 + 1
    box = (0, y0, w, y1 + 1)
    cols = both.crop(box).transpose(Image.Transpose.TRANSPOSE).tobytes()
    ups = up.crop(box).transpose(Image.Transpose.TRANSPOSE).tobytes()

    groups: list[list[int]] = []
    for x in range(w):
        if cols[x * ph:(x + 1) * ph].count(0) < ph:
            if groups and groups[-1][-1] == x - 1:
                groups[-1].append(x)
            else:
                groups.append([x])
    if len(groups) < MIN_CANDLES:
        return []
    widths = sorted(len(g) for g in groups)
    median = widths[len(widths) // 2]
    candles = []
    for g in groups:
        if len(g) > max(3 * median, 6):  # price tags, banners, merged blobs
            continue
        top, bot, n_up, n_all = ph, 0, 0, 0
        for x in g:
            col = cols[x * ph:(x + 1) * ph]
            top, bot = min(top, _first(col)), max(bot, _last(col))
            n_all += ph - col.count(0)
            n_up += ph - ups[x * ph:(x + 1) * ph].count(0)
        body = g[0] if len(g) >= 3 else g[len(g) // 2]  # an edge column holds the body only, no wick
        bcol = cols[body * ph:(body + 1) * ph]
        is_up = n_up * 2 >= n_all
        candles.append(Candle(x=g[len(g) // 2], high=ph - top, low=ph - bot,
                              close=ph - (_first(bcol) if is_up else _last(bcol)), up=is_up))
    return candles if len(candles) >= MIN_CANDLES else []


# ---- swings and patterns ------------------------------------------------------------------

def zigzag(candles: list[Candle], swing: float = SWINGS[-1]) -> list[Pivot]:
    """Alternating peaks and troughs; a turn counts once price moves `swing` of the range
    back from the extreme. The last, unconfirmed extreme is included too."""
    span = max(c.high for c in candles) - min(c.low for c in candles)
    thr = swing * span
    hi, lo = (0, candles[0].high), (0, candles[0].low)
    mode = None
    piv: list[Pivot] = []
    for i, c in enumerate(candles):
        if mode is None:
            if c.high > hi[1]:
                hi = (i, c.high)
            if c.low < lo[1]:
                lo = (i, c.low)
            if hi[1] - lo[1] >= thr:
                if hi[0] > lo[0]:
                    piv.append(Pivot(lo[0], "L", lo[1]))
                    mode = "up"
                else:
                    piv.append(Pivot(hi[0], "H", hi[1]))
                    mode = "down"
        elif mode == "up":
            if c.high > hi[1]:
                hi = (i, c.high)
            elif hi[1] - c.low >= thr:
                piv.append(Pivot(hi[0], "H", hi[1]))
                mode, lo = "down", (i, c.low)
        else:
            if c.low < lo[1]:
                lo = (i, c.low)
            elif c.high - lo[1] >= thr:
                piv.append(Pivot(lo[0], "L", lo[1]))
                mode, hi = "up", (i, c.high)
    if mode == "up":
        piv.append(Pivot(hi[0], "H", hi[1]))
    elif mode == "down":
        piv.append(Pivot(lo[0], "L", lo[1]))
    return piv


def _cluster(vals: list[float], tol: float) -> list[float]:
    """The biggest group of values within `tol` of one of them (the most recent on a tie)."""
    best: list[float] = []
    for v in vals:
        group = [u for u in vals if abs(u - v) <= tol]
        if len(group) >= len(best):
            best = group
    return best


def classify(candles: list[Candle], piv: list[Pivot]) -> tuple[str, dict[str, float], str]:
    span = max(c.high for c in candles) - min(c.low for c in candles)
    tol = 0.04 * span
    last = candles[-1].close
    peaks = [p for p in piv if p.kind == "H"]
    troughs = [p for p in piv if p.kind == "L"]

    def between(a: Pivot, b: Pivot, kind: str) -> list[Pivot]:
        return [p for p in piv if a.i < p.i < b.i and p.kind == kind]

    # head and shoulders (and the inverse): three peaks in a row, the middle clearly highest
    for seq, kind, sign in ((peaks, "L", 1), (troughs, "H", -1)):
        for k in range(len(seq) - 3, -1, -1):
            a, b, c = seq[k:k + 3]
            if sign * (b.v - a.v) > 2 * tol and sign * (b.v - c.v) > 2 * tol and abs(a.v - c.v) <= 2 * tol:
                t1, t2 = between(a, b, kind), between(b, c, kind)
                if t1 and t2 and abs(t1[0].v - t2[0].v) <= 2 * tol:
                    neck = (t1[0].v + t2[0].v) / 2
                    name = "head and shoulders" if sign == 1 else "inverse head and shoulders"
                    done = sign * (last - neck) < 0
                    note = (f"three {'peaks' if sign == 1 else 'troughs'} in a row, the middle one the "
                            f"{'highest' if sign == 1 else 'lowest'} and the outer two level; the last close "
                            f"is {'past' if done else 'not yet past'} the neckline")
                    return name, {"head": b.v, "shoulders": (a.v + c.v) / 2, "neckline": neck}, note

    # a band: the same top and the same bottom touched again and again
    top, bottom = _cluster([p.v for p in peaks], 2 * tol), _cluster([p.v for p in troughs], 2 * tol)
    if len(top) >= 2 and len(bottom) >= 2 and len(top) + len(bottom) >= 5:
        hi, lo = sum(top) / len(top), sum(bottom) / len(bottom)
        if last > max(top) + 2 * tol:
            return "breakout", {"range top": hi, "range bottom": lo}, \
                f"price touched the same top {len(top)} times, then closed well above it"
        if last < min(bottom) - 2 * tol:
            return "breakdown", {"range top": hi, "range bottom": lo}, \
                f"price touched the same bottom {len(bottom)} times, then closed well below it"
        return "range", {"range top": hi, "range bottom": lo}, \
            f"price swung between the same top ({len(top)} touches) and bottom ({len(bottom)} touches)"

    if len(peaks) >= 2:
        a, b = peaks[-2], peaks[-1]
        mid = between(a, b, "L")
        if mid and abs(a.v - b.v) <= 2 * tol and min(a.v, b.v) - mid[0].v > 4 * tol \
                and last < (b.v + mid[0].v) / 2:
            return "double top", {"tops": (a.v + b.v) / 2, "neckline": mid[0].v}, \
                "two peaks at about the same height with a dip between, then a drop"
    if len(troughs) >= 2:
        a, b = troughs[-2], troughs[-1]
        mid = between(a, b, "H")
        if mid and abs(a.v - b.v) <= 2 * tol and mid[0].v - max(a.v, b.v) > 4 * tol \
                and last > (b.v + mid[0].v) / 2:
            return "double bottom", {"bottoms": (a.v + b.v) / 2, "neckline": mid[0].v}, \
                "two troughs at about the same height with a bounce between, then a rise"

    def level(ps: list[Pivot]) -> bool:
        return len(ps) >= 3 and max(p.v for p in ps) - min(p.v for p in ps) <= 2 * tol

    def steps(ps: list[Pivot], sign: int) -> bool:
        return len(ps) >= 3 and all(sign * (b.v - a.v) > tol for a, b in zip(ps, ps[1:]))

    if level(peaks[-3:]) and steps(troughs[-3:], 1):
        return "ascending triangle", {"flat top": sum(p.v for p in peaks[-3:]) / 3}, \
            "peaks at the same height while the troughs keep rising"
    if level(troughs[-3:]) and steps(peaks[-3:], -1):
        return "descending triangle", {"flat bottom": sum(p.v for p in troughs[-3:]) / 3}, \
            "troughs at the same height while the peaks keep falling"

    if len(peaks) >= 2 and len(troughs) >= 2:
        hp, lp = peaks[-3:], troughs[-3:]
        if hp[-1].v - hp[0].v > tol and lp[-1].v - lp[0].v > tol:
            return "uptrend", {"last higher low": troughs[-1].v}, "higher highs and higher lows"
        if hp[0].v - hp[-1].v > tol and lp[0].v - lp[-1].v > tol:
            return "downtrend", {"last lower high": peaks[-1].v}, "lower highs and lower lows"
    return NO_PATTERN, {}, "the swings don't line up into a known pattern"


def measure(png: bytes) -> Shape | None:
    """The chart's shape, or None if no candlesticks were found."""
    try:
        candles = find_candles(Image.open(io.BytesIO(png)))
    except OSError:
        return None
    if not candles:
        return None
    found = []
    for swing in SWINGS:
        piv = zigzag(candles, swing)
        if len(piv) >= 2:
            found.append((piv, *classify(candles, piv)))
    if not found:
        return None
    # the first real pattern wins, then a trend (small swings first: they show it better)
    pick = next((f for f in found if f[1] not in TRENDS and f[1] != NO_PATTERN), None)         or next((f for f in reversed(found) if f[1] in TRENDS), None) or found[-1]
    piv, pattern, levels, note = pick
    return Shape(candles, piv, pattern, levels, note)
