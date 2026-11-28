import json
from datetime import datetime, timedelta, timezone

from maxio.desk import store
from maxio.desk.brief import NO_NEWS, build, parse_json, points_of, tone_of
from maxio.desk.coins import COINS, for_coin, matches
from maxio.desk.feeds import Article, clean, fetch_all, parse

NOW = datetime(2026, 11, 28, 6, 30, tzinfo=timezone.utc)


def rss(*items: tuple[str, str, str]) -> bytes:
    body = "".join(f"<item><title>{t}</title><link>https://example.com/{i}</link><pubDate>{d}</pubDate>"
                   f"<description>&lt;p&gt;{s}&lt;/p&gt;</description><category>Markets</category></item>"
                   for i, (t, d, s) in enumerate(items))
    return f"<?xml version='1.0'?><rss version='2.0'><channel>{body}</channel></rss>".encode()


FRESH = "Sat, 28 Nov 2026 05:00:00 +0000"
OLD = "Wed, 25 Nov 2026 05:00:00 +0000"


def art(title: str, hours_ago: float = 1, summary: str = "") -> Article:
    return Article(title, f"https://example.com/{abs(hash(title))}", "Test", NOW - timedelta(hours=hours_ago), summary)


def test_parse_and_clean():
    items = parse(rss(("Bitcoin ETF inflows rise", FRESH, "Inflows hit <b>$500M</b> &amp; more")), "CoinDesk")
    assert len(items) == 1 and items[0].source == "CoinDesk"
    assert items[0].summary == "Inflows hit $500M & more"
    assert items[0].categories == ("Markets",)
    assert clean("word " * 200, 20).endswith("…")


def test_fetch_all_filters_old_dedupes_and_survives_a_broken_feed():
    feeds = {"A": "a", "B": "b", "C": "c"}

    def getter(url):
        if url == "c":
            raise OSError("down")
        return rss(("Solana network upgrade ships", FRESH, ""), ("Old news", OLD, ""))

    articles, errors = fetch_all(feeds, NOW, getter=getter)
    assert [a.title for a in articles] == ["Solana network upgrade ships"]  # old dropped, duplicate merged
    assert errors == {"C": "OSError"}


def test_coin_matching():
    eth = COINS["ETH"]
    assert matches(eth, art("Ether price climbs after upgrade"))
    assert not matches(eth, art("Bitcoin miners sell reserves"))
    hits = for_coin(COINS["BTC"], [art("Markets wrap", 1, "bitcoin fell"), art("Bitcoin hits a new high", 2)])
    assert hits[0].title == "Bitcoin hits a new high"  # named in the headline ranks first


def test_json_points_and_tone():
    reply = 'Sure.\n```json\n{"points": ["ETF inflows reached $500M", "- Miners moved coins"], "tone": 1.6}\n```'
    data = parse_json(reply)
    assert points_of(data) == ["ETF inflows reached $500M", "Miners moved coins"]
    assert tone_of(data) == 2 and tone_of({"tone": -9}) == -2 and tone_of({"tone": "x"}) == 0
    assert parse_json("no json here") == {}
    advice = {"points": ["You should buy the dip now", "A sell-off followed ETF outflows"]}
    assert points_of(advice) == ["A sell-off followed ETF outflows"]  # advice dropped, news kept


def test_build_with_a_fake_model():
    calls = []

    def chat(messages, max_tokens, temperature):
        calls.append(messages[0]["content"])
        if "overall market story" in messages[0]["content"]:
            return '{"points": ["Majors traded in a tight range", "ETF flows stayed positive", "Eyes on CPI"]}'
        return '{"points": ["Network upgrade went live", "Fees fell 20%"], "tone": 1}'

    articles = [art("Ethereum upgrade goes live"), art("Solana fees fall after update")]
    brief = build(chat, articles, ["ETH", "SOL", "XRP"], NOW, model="Qwen3 8B")
    by = {c["symbol"]: c for c in brief["coins"]}
    assert by["ETH"]["tone"] == 1 and by["ETH"]["sources"][0]["title"] == "Ethereum upgrade goes live"
    assert by["XRP"]["points"] == [NO_NEWS] and by["XRP"]["sources"] == []  # no news: no model call
    assert len(calls) == 3 and brief["overview"][0] == "Majors traded in a tight range"
    assert brief["date"] == "2026-11-28" and brief["headlines"] == 2


def test_store_round_trip_and_coin_settings(tmp_path, monkeypatch):
    monkeypatch.setenv("MAXIO_HOME", str(tmp_path))
    assert store.latest() is None and store.coins() == ["BTC", "ETH", "SOL", "XRP", "BNB"]
    store.save({"date": "2026-11-27", "coins": []})
    store.save({"date": "2026-11-28", "coins": []})
    assert store.latest()["date"] == "2026-11-28" and store.has_today(NOW.date())
    assert store.set_coins(["SOL", "BTC", "NOPE", "SOL", "ETH", "DOGE", "ADA", "AVAX"]) == \
        ["SOL", "BTC", "ETH", "DOGE", "ADA"]  # unknown and duplicate dropped, at most 5
    assert json.loads((tmp_path / "desk.json").read_text())["coins"][0] == "SOL"


def test_brief_card_html():
    from maxio.desk.card import brief_card_page, long_date
    brief = {"date": "2026-11-28", "headlines": 81, "seconds": 18.7, "overview": ["Majors held <steady>"],
             "coins": [{"symbol": "BTC", "tone": -1, "points": ["Price dipped"]},
                       {"symbol": "ETH", "tone": 0, "points": []}]}
    html = brief_card_page(brief, ":root{}", "RX 6650 XT")
    assert "Saturday 28 Nov 2026" == long_date("2026-11-28")
    assert "-1 · Leaning negative" in html and "81 headlines" in html and "RX 6650 XT" in html
    assert "<steady>" not in html  # escaped
