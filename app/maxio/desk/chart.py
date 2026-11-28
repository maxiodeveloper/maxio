"""Chart reader: explain a screenshot of a price chart with the local vision model.

Describes trend, pattern, levels (read from the price axis) and visible indicators.
It never tells anyone to buy, sell, enter or exit, and every answer ends with the
disclaimer. Readings are kept on the PC so the user can look back at them.
"""

from __future__ import annotations

import base64
import io
import json
import math
import re
from datetime import datetime
from pathlib import Path
from typing import Callable

from ..ai.download import data_dir
from . import shape as shapes

MAX_SIDE = 1280  # px; larger screenshots only cost image tokens and time
MAX_BYTES = 25_000_000

SYSTEM = """You read screenshots of price charts for crypto traders.

How to read the screen: prices come from the labels on the price axis and from where the candles turn. \
The small "O H L C" numbers at the top belong to the last candle only, so never use them as the chart's \
range or as levels. The coloured tag on the axis is the last price.

Answer in this order, each a short paragraph starting with a bold label:
**Chart**: the asset and timeframe if shown, and the price range from the lowest to the highest candle.
**Swings**: the main turning points from left to right, like "low 58,200, high 61,800, low 60,400", \
4 to 8 of them, with prices read from the axis.
**Trend**: direction and how strong it looks.
**Pattern**: compare the swings and name the first of these that fits, with its key price:
- three highs, the middle one clearly highest and the outer two similar: head and shoulders (neckline = the lows between)
- price bounced between the same top and bottom three or more times, and the last candles are now well \
above that top: breakout; well below that bottom: breakdown
- two highs at about the same price with a low between, then a drop: double top (neckline = that low)
- two lows at about the same price with a high between, then a rise: double bottom (neckline = that high)
- highs at about the same price while the lows rise: ascending triangle (flat top)
- lows at about the same price while the highs fall: descending triangle (flat bottom)
- price swinging between the same top and bottom, still inside: range
- higher highs and higher lows: uptrend; lower highs and lower lows: downtrend
If none fits, say "no clear pattern".
**Levels**: key support and resistance prices from the swings and the axis.
**Indicators**: what visible indicators (volume, moving averages, RSI, MACD) show. Skip if none.
When the message includes measurements made by maxio, use their swings, pattern and levels: they come from the candle pixels and are more exact than your own reading. If a value is not readable, say so instead of guessing. Describe the chart only: never tell the user to \
buy, sell, hold, enter or exit, and never predict a future price."""

# First step (notes the user doesn't see): plain looking before any naming. Asked straight, the
# small vision model sees peaks and troughs well; asked for a full structured read at once, it
# falls back to "no clear pattern".
SURVEY = """How many distinct major peaks does the price make in this chart, and at roughly what price is each (read from the price axis on the right, not from the O H L C numbers at the top)? Then the same for the major troughs. Then say where the last candle is compared with them. Be brief."""

# With measured candles the model only needs two numbers from the axis to turn heights into prices.
AXIS_SURVEY = """Read the price axis of this chart (the price labels at the side), not the O H L C numbers at the top. What price is at the very top of the highest candle wick, and what price is at the very bottom of the lowest candle wick? Interpolate between the axis labels as precisely as you can. Reply in exactly this form: highest=PRICE lowest=PRICE"""

DEFAULT_QUESTION = "Explain this chart."
DISCLAIMER = "Not financial advice. maxio describes the chart; it does not tell you what to trade."

_ADVICE = re.compile(r"[^.\n]*\b(you should|consider|recommend\w*|good time to|now is a good)\b[^.\n]{0,60}"
                     r"\b(buy|sell|long|short|enter|exit|hold)\w*[^.\n]*[.]?", re.I)


def finish(text: str) -> str:
    """Drop any advice-like sentence the model slipped in and always end with the disclaimer."""
    text = _ADVICE.sub("", text).strip()
    text = re.sub(r"\n*[*_]*not financial advice[^\n]*$", "", text, flags=re.I).rstrip()
    # each "**Label**:" its own paragraph (the model often uses single line breaks, which
    # markdown would run together)
    text = re.sub(r"\s*\n\s*(\*\*[A-Z][\w ]{0,20}\*\*\s*:)", r"\n\n\1", text)
    return f"{text}\n\n*{DISCLAIMER}*"


_PRICE = r"\$?\s*(\d[\d,]*(?:\.\d+)?|\.\d+)\s*([kK])?"


def parse_axis(text: str) -> tuple[float, float] | None:
    """'highest=72,500 lowest=57,500' -> (72500.0, 57500.0), or None if it doesn't add up."""
    def num(key: str) -> float | None:
        m = re.search(key + r"\W{0,4}" + _PRICE, text, re.I)
        if not m:
            return None
        v = float(m.group(1).replace(",", ""))
        return v * 1000 if m.group(2) else v
    hi, lo = num("highest"), num("lowest")
    if hi is None or lo is None or not hi > lo > 0:
        return None
    return hi, lo


def fmt_price(p: float, span: float) -> str:
    """Enough digits to tell levels apart, not more: 58,240 / 16.05 / 0.4815."""
    step = 10 ** math.floor(math.log10(max(span, 1e-9) / 200))
    decimals = max(0, -int(math.log10(step)))
    return f"{round(p / step) * step:,.{decimals}f}"


def measured(shape: shapes.Shape, axis: tuple[float, float] | None, question: str) -> str:
    """The final question when the candles were measured: facts first, then the user's question."""
    top, bottom = shape.top, shape.bottom

    def at(h: float) -> str:
        if axis is None:
            return f"{(h - bottom) / (top - bottom) * 100:.0f}% of the way up the chart"
        hi, lo = axis
        return fmt_price(lo + (h - bottom) / (top - bottom) * (hi - lo), hi - lo)

    swings = ", ".join(f"{'high' if p.kind == 'H' else 'low'} {at(p.v)}" for p in shape.pivots[-9:])
    levels = "; ".join(f"{name} about {at(v)}" for name, v in shape.levels.items()) or "none stand out"
    pos = (shape.last - bottom) / (top - bottom)
    where = ("near the top of the chart" if pos > 0.8 else "near the bottom of the chart" if pos < 0.2
             else "in the middle of the chart")
    unit = ("Prices are read from the axis and can be off by a few percent." if axis
            else "Heights are shown as a share of the chart; read the prices for them from the axis.")
    lines = [f"maxio measured this chart from its candle pixels; the shape is exact. {unit}",
             f"- {len(shape.candles)} candles from about {at(bottom)} to {at(top)}; last close about "
             f"{at(shape.last)}, {where}.",
             f"- Swings, left to right: {swings}.",
             f"- Pattern: {shape.pattern} ({shape.note}). Key levels: {levels}.",
             "Use this pattern and these levels in your answer. Read the asset, timeframe and indicators "
             "from the image.", "", question]
    return "\n".join(lines)


def plan(png: bytes, question: str) -> tuple[str, Callable[[str], str]]:
    """(first-look prompt, how to turn its answer into the final question). Candlestick
    screenshots get measured; anything else is read by the model alone, in two steps."""
    shape = shapes.measure(png)
    if shape is None:
        return SURVEY, lambda notes: "\n".join(["Notes from a first careful look at this image:", notes, "",
                                                question])
    return AXIS_SURVEY, lambda notes: measured(shape, parse_axis(notes), question)


def prepare(data: bytes) -> tuple[str, bytes]:
    """Any common image -> (base64 PNG for the model, PNG bytes to keep). Raises ValueError."""
    from PIL import Image, UnidentifiedImageError

    if len(data) > MAX_BYTES:
        raise ValueError("That image is larger than 25 MB")
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError("That file is not an image maxio can read (use PNG, JPG or WebP)") from exc
    img = img.convert("RGB")
    scale = MAX_SIDE / max(img.size)
    if scale < 1:
        img = img.resize((round(img.width * scale), round(img.height * scale)), Image.LANCZOS)
    out = io.BytesIO()
    img.save(out, "PNG", optimize=True)
    png = out.getvalue()
    return base64.b64encode(png).decode("ascii"), png


# ---- history of readings ------------------------------------------------------------

_ID = re.compile(r"\d{8}-\d{6}")


def _dir() -> Path:
    d = data_dir() / "charts"
    d.mkdir(parents=True, exist_ok=True)
    return d


def save(png: bytes, question: str, answer: str, model: str, seconds: float, tps: float) -> dict:
    now = datetime.now().astimezone()
    rid = now.strftime("%Y%m%d-%H%M%S")
    entry = {"id": rid, "at": now.isoformat(timespec="seconds"), "question": question, "answer": answer,
             "model": model, "seconds": round(seconds, 1), "tps": round(tps, 1)}
    (_dir() / f"{rid}.png").write_bytes(png)
    (_dir() / f"{rid}.json").write_text(json.dumps(entry, indent=2), encoding="utf-8")
    return entry


def recent(limit: int = 12) -> list[dict]:
    out = []
    for path in sorted(_dir().glob("*.json"), reverse=True)[:limit]:
        try:
            out.append(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            continue
    return out


def image_b64(rid: str) -> str | None:
    if not _ID.fullmatch(rid):
        return None
    path = _dir() / f"{rid}.png"
    return base64.b64encode(path.read_bytes()).decode("ascii") if path.exists() else None


def delete(rid: str) -> None:
    if _ID.fullmatch(rid):
        for ext in (".png", ".json"):
            (_dir() / f"{rid}{ext}").unlink(missing_ok=True)
