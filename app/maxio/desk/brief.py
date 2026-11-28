"""Turn the last 24 hours of headlines into a morning brief with the local model.

Per coin: 2 or 3 factual points and a news tone from -2 to +2. The tone describes
the news, not the price, and the brief never says buy or sell. A short overview of
the whole market goes on top.
"""

from __future__ import annotations

import json
import re
import time
from datetime import datetime
from typing import Callable

from .coins import COINS, for_coin
from .feeds import Article

# A chat function: (messages, max_tokens, temperature) -> reply text.
Chat = Callable[[list[dict], int, float], str]
Progress = Callable[[str, float], None]

COIN_PROMPT = """These are crypto news items from the last 24 hours that mention {name} ({symbol}):

{items}

Write a morning brief on {name} for a trader:
- 2 or 3 short bullet points on what actually happened. Concrete: numbers, names, places. No hype.
- A news tone from -2 (clearly negative news for {symbol}) to +2 (clearly positive), 0 if mixed or neutral.
Describe the news only. Never tell anyone to buy, sell or hold.
Reply with JSON only: {{"points": ["...", "..."], "tone": 0}}"""

OVERVIEW_PROMPT = """These are the main crypto news headlines from the last 24 hours:

{items}

Write the overall market story of the day in 3 short bullet points: what moved, why, and what people
are watching. Concrete, no hype, no predictions. Never tell anyone to buy, sell or hold.
Reply with JSON only: {{"points": ["...", "...", "..."]}}"""

TONE_WORDS = {-2: "Negative", -1: "Leaning negative", 0: "Neutral", 1: "Leaning positive", 2: "Positive"}
NO_NEWS = "No notable news in the last 24 hours."
# Advice, not news ("a sell-off after ETF outflows" is news and stays).
_ADVICE = re.compile(r"\b(should|consider|recommend\w*|good time to|time to|now is)\b[^.]{0,30}"
                     r"\b(buy|sell|long|short|accumulate|hold|exit|enter)\b|^(buy|sell)\b", re.I)


def parse_json(text: str) -> dict:
    """The last {...} object in a reply, tolerating code fences and chatter around it."""
    for match in reversed(list(re.finditer(r"\{.*\}", text, re.S))):
        try:
            value = json.loads(match.group(0))
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            return value
    return {}


def points_of(data: dict, limit: int = 3) -> list[str]:
    pts = data.get("points") if isinstance(data.get("points"), list) else []
    out = []
    for p in pts:
        if isinstance(p, str):
            p = " ".join(p.split()).lstrip("-•* ").strip()
            # A brief that slips into advice is dropped, not shown.
            if p and not _ADVICE.search(p):
                out.append(p if len(p) <= 260 else p[:260].rsplit(" ", 1)[0].rstrip(",;:") + "…")
    return out[:limit]


def tone_of(data: dict) -> int:
    try:
        return max(-2, min(2, int(round(float(data.get("tone", 0))))))
    except (TypeError, ValueError):
        return 0


def _items(articles: list[Article], limit: int) -> str:
    return "\n".join(f"- [{a.source}] {a.title}" + (f" — {a.summary[:220]}" if a.summary else "")
                     for a in articles[:limit])


def build(chat: Chat, articles: list[Article], symbols: list[str], now: datetime,
          progress: Progress | None = None, model: str = "", errors: dict[str, str] | None = None) -> dict:
    say = progress or (lambda *_: None)
    started = time.monotonic()
    coins = []
    steps = len(symbols) + 1
    for i, symbol in enumerate(symbols):
        coin = COINS[symbol]
        say(f"Reading the news on {coin.name}", i / steps)
        hits = for_coin(coin, articles)
        if not hits:
            coins.append({"symbol": symbol, "name": coin.name, "tone": 0, "points": [NO_NEWS], "sources": []})
            continue
        reply = chat([{"role": "user", "content": COIN_PROMPT.format(name=coin.name, symbol=symbol,
                                                                     items=_items(hits, 12))}], 320, 0.2)
        data = parse_json(reply)
        coins.append({
            "symbol": symbol, "name": coin.name, "tone": tone_of(data),
            "points": points_of(data) or [NO_NEWS],
            "sources": [{"title": a.title, "link": a.link, "source": a.source} for a in hits[:5]],
        })
    say("Writing the overview", len(symbols) / steps)
    overview = []
    if articles:
        reply = chat([{"role": "user", "content": OVERVIEW_PROMPT.format(items=_items(articles, 25))}], 360, 0.2)
        overview = points_of(parse_json(reply))
    say("Done", 1.0)
    return {
        "date": now.date().isoformat(),
        "generated_at": now.isoformat(timespec="seconds"),
        "model": model,
        "seconds": round(time.monotonic() - started, 1),
        "headlines": len(articles),
        "sources_failed": sorted(errors or {}),
        "overview": overview,
        "coins": coins,
    }
