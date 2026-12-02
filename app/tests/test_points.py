from datetime import datetime, timedelta, timezone

from maxio.points.ledger import EARN, Ledger


def make(tmp_path, start=datetime(2026, 12, 2, 9, 0, tzinfo=timezone.utc)):
    clock = [start]
    return Ledger(tmp_path / "points.jsonl", clock=lambda: clock[0]), clock


def test_earn_respects_daily_caps(tmp_path):
    led, clock = make(tmp_path)
    assert led.earn("brief").amount == EARN["brief"].points
    assert led.earn("brief") is None  # once a day
    for _ in range(EARN["chart"].per_day):
        assert led.earn("chart") is not None
    assert led.earn("chart") is None
    clock[0] += timedelta(days=1)
    assert led.earn("brief") is not None  # a new day
    assert led.earn("nonsense") is None
    assert led.balance() == 2 * EARN["brief"].points + EARN["chart"].per_day * EARN["chart"].points


def test_spend_needs_enough_points(tmp_path):
    led, _ = make(tmp_path)
    led.earn("score")
    assert led.spend("pet-skin-ember", 50) is None
    assert led.spend("deep-research", 4).amount == -4
    assert led.balance() == EARN["score"].points - 4


def test_topup_counts_each_transaction_once(tmp_path):
    led, _ = make(tmp_path)
    tx = "0x" + "ab" * 32
    assert led.topup(100, tx).amount == 100
    assert led.topup(100, tx) is None
    assert led.balance() == 100


def test_chain_is_verified_and_edits_are_noticed(tmp_path):
    led, _ = make(tmp_path)
    led.earn("brief")
    led.topup(40, "0x01")
    led.spend("deep-research", 10)
    assert led.verify()
    text = led.path.read_text(encoding="utf-8").replace('"amount":40', '"amount":4000')
    led.path.write_text(text, encoding="utf-8")
    assert not led.verify()


def test_a_torn_last_line_is_ignored_and_repaired(tmp_path):
    led, _ = make(tmp_path)
    led.earn("brief")
    with led.path.open("a", encoding="utf-8") as f:
        f.write('{"seq":1,"at":"2026-12')  # the power went out mid-write
    assert led.balance() == EARN["brief"].points
    led.earn("score")
    assert led.verify()
    assert led.balance() == EARN["brief"].points + EARN["score"].points
