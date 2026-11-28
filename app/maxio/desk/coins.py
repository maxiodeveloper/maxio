"""Coins the brief can follow, and how a headline is matched to a coin."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .feeds import Article


@dataclass(frozen=True)
class Coin:
    symbol: str
    name: str
    pattern: re.Pattern


def _coin(symbol: str, name: str, words: str) -> Coin:
    return Coin(symbol, name, re.compile(rf"\b({words})\b", re.I))


COINS: dict[str, Coin] = {c.symbol: c for c in [
    _coin("BTC", "Bitcoin", r"bitcoin|btc|spot bitcoin etf"),
    _coin("ETH", "Ethereum", r"ethereum|ether|eth"),
    _coin("SOL", "Solana", r"solana|sol"),
    _coin("XRP", "XRP", r"xrp|ripple"),
    _coin("BNB", "BNB", r"bnb|bnb chain|binance coin"),
    _coin("DOGE", "Dogecoin", r"dogecoin|doge"),
    _coin("ADA", "Cardano", r"cardano|ada"),
    _coin("AVAX", "Avalanche", r"avalanche|avax"),
    _coin("LINK", "Chainlink", r"chainlink"),
    _coin("TON", "Toncoin", r"toncoin|ton blockchain|the open network"),
    _coin("SUI", "Sui", r"sui network|sui blockchain|\$sui"),
    _coin("HYPE", "Hyperliquid", r"hyperliquid|hype token"),
]}
DEFAULT = ["BTC", "ETH", "SOL", "XRP", "BNB"]
MAX_COINS = 5


def matches(coin: Coin, article: Article) -> bool:
    return bool(coin.pattern.search(article.text))


def for_coin(coin: Coin, articles: list[Article], limit: int = 12) -> list[Article]:
    """Newest matching articles; a headline that names the coin ranks above a body mention."""
    hits = [a for a in articles if matches(coin, a)]
    hits.sort(key=lambda a: (not coin.pattern.search(a.title), -a.published.timestamp()))
    return hits[:limit]
