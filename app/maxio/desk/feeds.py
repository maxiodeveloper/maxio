"""Read crypto news from official RSS feeds.

Only public feeds published for syndication are used, fetched with a plain
User-Agent and nothing about the user. Headlines stay on the PC; the summary is
written by the local model.
"""

from __future__ import annotations

import html
import re
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import Callable

USER_AGENT = "maxio (+https://github.com/maxiodeveloper/maxio)"

# Official RSS feeds that allow automated reading (checked 2026-11-28).
FEEDS = {
    "CoinDesk": "https://www.coindesk.com/arc/outboundfeeds/rss/",
    "Cointelegraph": "https://cointelegraph.com/rss",
    "Decrypt": "https://decrypt.co/feed",
    "Bitcoin Magazine": "https://bitcoinmagazine.com/.rss/full/",
    "The Defiant": "https://thedefiant.io/feed",
    "The Block": "https://www.theblock.co/rss.xml",
}

_TAG = re.compile(r"<[^>]+>")


@dataclass(frozen=True)
class Article:
    title: str
    link: str
    source: str
    published: datetime
    summary: str = ""
    categories: tuple[str, ...] = field(default_factory=tuple)

    @property
    def text(self) -> str:
        """Everything a coin match may look at."""
        return f"{self.title} {self.summary} {' '.join(self.categories)}"


def clean(text: str | None, limit: int = 400) -> str:
    """HTML description -> plain text, collapsed and cut at a word boundary."""
    if not text:
        return ""
    plain = " ".join(html.unescape(_TAG.sub(" ", text)).split())
    if len(plain) <= limit:
        return plain
    cut = plain[:limit].rsplit(" ", 1)[0]
    return cut + "…"


def _date(text: str | None) -> datetime | None:
    if not text:
        return None
    try:
        d = parsedate_to_datetime(text.strip())
    except (TypeError, ValueError):
        try:
            d = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def parse(data: bytes, source: str) -> list[Article]:
    """RSS 2.0 items (and Atom entries, for safety). Items without a date are skipped."""
    root = ET.fromstring(data)
    out: list[Article] = []
    atom = "{http://www.w3.org/2005/Atom}"
    for item in root.iter("item"):
        published = _date(item.findtext("pubDate"))
        title = clean(item.findtext("title"), 200)
        link = (item.findtext("link") or "").strip()
        if not (published and title and link):
            continue
        cats = tuple(clean(c.text, 40) for c in item.findall("category") if c.text)
        desc = item.find("description")
        # itertext: some feeds put raw (unescaped) HTML inside <description>
        summary = clean("".join(desc.itertext())) if desc is not None else ""
        out.append(Article(title, link, source, published, summary, cats))
    for entry in root.iter(f"{atom}entry"):
        published = _date(entry.findtext(f"{atom}updated") or entry.findtext(f"{atom}published"))
        title = clean(entry.findtext(f"{atom}title"), 200)
        link_el = entry.find(f"{atom}link")
        link = link_el.get("href", "") if link_el is not None else ""
        if published and title and link:
            out.append(Article(title, link, source, published, clean(entry.findtext(f"{atom}summary"))))
    return out


def _get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read()


def fetch_all(feeds: dict[str, str] | None = None, now: datetime | None = None, hours: int = 24,
              getter: Callable[[str], bytes] = _get) -> tuple[list[Article], dict[str, str]]:
    """Articles from the last ``hours``, newest first, duplicates removed.
    Returns (articles, errors by source); one feed failing never stops the brief."""
    feeds = feeds or FEEDS
    now = now or datetime.now(timezone.utc)
    since = now - timedelta(hours=hours)
    errors: dict[str, str] = {}

    def one(item: tuple[str, str]) -> list[Article]:
        source, url = item
        try:
            return parse(getter(url), source)
        except Exception as exc:  # network, HTTP or XML trouble
            errors[source] = exc.__class__.__name__
            return []

    with ThreadPoolExecutor(max_workers=6) as pool:
        batches = list(pool.map(one, feeds.items()))
    seen, articles = set(), []
    for a in sorted((a for b in batches for a in b), key=lambda a: a.published, reverse=True):
        key = re.sub(r"\W+", "", a.title.lower())[:80]
        if a.published < since or key in seen:
            continue
        seen.add(key)
        articles.append(a)
    return articles, errors
