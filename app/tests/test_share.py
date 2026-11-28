"""Sharing a PC Score, against the real leaderboard server on a local port."""

import sys
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from maxio.score import share

sys.path.insert(0, str(Path(__file__).parents[2] / "server" / "leaderboard"))
import server as board_server  # noqa: E402

RUN = {"id": "20261128-101500", "score": 1816, "version": 1, "partial": False,
       "parts": {"gpu_ai": 1900, "cpu": 1700, "memory": 1750},
       "rig": {"gpu": "AMD Radeon RX 6650 XT", "vram_gb": 8, "cpu": "Intel Core i5-12400", "ram_gb": 32}}


@pytest.fixture
def board(tmp_path, monkeypatch):
    httpd = board_server.serve(0, str(tmp_path / "scores.db"))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    monkeypatch.setenv("MAXIO_LEADERBOARD", f"http://127.0.0.1:{httpd.server_address[1]}")
    yield httpd
    httpd.shutdown()


def test_payload_is_only_the_score_and_hardware_names():
    p = share.payload(RUN, " Daniel ")
    assert set(p) == {"name", "score", "formula", "app", "partial", "gpu", "vram_gb", "cpu", "ram_gb", "parts"}
    assert p["name"] == "Daniel" and p["score"] == 1816 and p["parts"] == RUN["parts"]
    odd = share.payload({**RUN, "rig": {**RUN["rig"], "cpu": "Intel® Core™ i5 <script>"}})
    assert odd["cpu"] == "Intel Core i5 script"


def test_sharing_is_off_without_a_leaderboard_address(monkeypatch):
    monkeypatch.delenv("MAXIO_LEADERBOARD", raising=False)
    monkeypatch.setattr(share, "LEADERBOARD_URL", "")
    assert not share.enabled()
    with pytest.raises(share.ShareError):
        share.share(RUN)


def test_share_and_read_the_board(board):
    assert share.enabled()
    assert share.share(RUN, "Daniel") == {"ok": True, "rank_this_week": 1, "rigs_this_week": 1}
    better = {**RUN, "score": 2400, "rig": {**RUN["rig"], "gpu": "NVIDIA GeForce RTX 4070"}}
    assert share.share(better, "Sarah")["rank_this_week"] == 1
    share.share({**RUN, "score": 1795}, "Daniel")  # a rerun: the board keeps this rig's best
    rigs = share.top()
    assert [(r["rank"], r["name"], r["score"]) for r in rigs] == [(1, "Sarah", 2400), (2, "Daniel", 1816)]
    assert share.share(RUN)["rigs_this_week"] == 3  # no name: listed as "Anonymous rig"
    assert {r["name"] for r in share.top()} == {"Sarah", "Daniel", "Anonymous rig"}


def test_bad_scores_are_refused_with_a_reason(board):
    with pytest.raises(share.ShareError, match="skipped a test"):
        share.share({**RUN, "partial": True})
    with pytest.raises(share.ShareError, match="letters, numbers"):
        share.share(RUN, "<b>Lucas</b>")
    with pytest.raises(share.ShareError, match="score must be"):
        share.share({**RUN, "score": 999_999})
    assert share.top() == []


def test_server_validation_and_rate_limit(tmp_path):
    ok = share.payload(RUN, "Daniel")
    assert board_server.validate(ok)["name"] == "Daniel"
    for bad in ({**ok, "formula": 7}, {**ok, "gpu": "x" * 200}, {**ok, "score": True}, {**ok, "parts": None}, []):
        with pytest.raises(board_server.Invalid):
            board_server.validate(bad)
    b = board_server.Board(str(tmp_path / "s.db"))
    assert [b.allowed("203.0.113.5", now=1000.0 + i) for i in range(board_server.PER_HOUR + 1)] == \
        [True] * board_server.PER_HOUR + [False]
    assert b.allowed("203.0.113.5", now=1000.0 + 3700)  # an hour later
    assert b.allowed("203.0.113.6", now=1001.0)


def test_board_only_lists_the_requested_days(tmp_path):
    b = board_server.Board(str(tmp_path / "s.db"))
    now = datetime(2026, 11, 28, 12, 0, tzinfo=timezone.utc)
    row = board_server.validate(share.payload(RUN, "Daniel"))
    b.add(row, now - timedelta(days=10))
    b.add({**row, "name": "Sarah", "score": 1500}, now - timedelta(days=1))
    assert [r["name"] for r in b.top(7, now=now)] == ["Sarah"]
    assert [r["name"] for r in b.top(30, now=now)] == ["Daniel", "Sarah"]
