from datetime import datetime, timedelta, timezone

from collections import namedtuple

from maxio.home import (ai_label, brief_label, chat_groups, delta_label, greeting, name_from_memories, rig_line, score_label,
                        short_cpu, short_gpu, stamp, when)
from maxio.telemetry import Load

TZ = timezone(timedelta(hours=7))
EVENING = datetime(2026, 11, 28, 20, 5, tzinfo=TZ)


def test_greeting_by_time_and_name():
    assert greeting(EVENING, "Daniel") == "Good evening, Daniel"
    assert greeting(EVENING.replace(hour=8)) == "Good morning"
    assert greeting(EVENING.replace(hour=13)) == "Good afternoon"
    assert greeting(EVENING.replace(hour=2)) == "Good evening"


def test_name_from_memories():
    assert name_from_memories(["User trades on Bybit", "User's name is Daniel"]) == "Daniel"
    assert name_from_memories(["User's name is Sarah Miller."]) == "Sarah Miller"
    assert name_from_memories(["User's name is Daniel", "User's name is Lucas"]) == "Lucas"  # newest wins
    assert name_from_memories(["User trades ETH"]) is None


def test_short_gpu():
    assert short_gpu("AMD Radeon RX 6650 XT") == "RX 6650 XT"
    assert short_gpu("NVIDIA GeForce RTX 4070 SUPER") == "RTX 4070 SUPER"
    assert short_gpu("Intel(R) Arc(TM) A770 Graphics") == "A770 Graphics"
    assert short_gpu("Some GPU") == "Some GPU"


def test_rig_line():
    assert rig_line(Load(34.2, 5.13), 7.98) == "GPU 34% · VRAM 5.1/8 GB"
    assert rig_line(None, 7.98) == "VRAM 8 GB"
    assert rig_line(None, 0) == ""


def test_labels():
    run = {"score": 1816, "partial": False, "at": "2026-11-28T01:05:02+07:00"}
    assert score_label(run, EVENING) == "1,816 · measured today"
    assert score_label({**run, "at": "2026-11-25T10:00:00+07:00"}, EVENING) == "1,816 · measured 3 days ago"
    assert score_label({**run, "partial": True}, EVENING).startswith("1,816 (partial)")
    assert score_label(None, EVENING).startswith("Not measured yet")
    assert when("2026-11-27T23:00:00+07:00", EVENING) == "yesterday"
    assert ai_label(True, "Qwen3 8B", 50.6, 5.0) == "Ready · Qwen3 8B · 51 tok/s"
    assert ai_label(True, "Qwen3 8B", 0, 5.0) == "Ready · Qwen3 8B"
    assert ai_label(False, "Qwen3 8B", 0, 5.03) == "Set up · 5.0 GB, one time"


def test_short_cpu_and_stamp():
    assert short_cpu("Intel Core i5-12400") == "i5-12400"
    assert short_cpu("AMD Ryzen 7 5800X") == "Ryzen 7 5800X"
    assert stamp("2026-11-28T18:42:00+07:00", EVENING) == "Today, 18:42"
    assert stamp("2026-11-27T09:03:00+07:00", EVENING) == "Yesterday, 09:03"
    assert stamp("2026-11-25T21:10:00+07:00", EVENING) == "25 Nov, 21:10"


def test_delta_label():
    assert delta_label(1816, 1802) == "+14 since last run"
    assert delta_label(1790, 1802) == "-12 since last run"
    assert delta_label(1816, 1816) == "Same as last run"
    assert delta_label(1816, None) == "First run"


def test_chat_groups():
    Chat = namedtuple("Chat", "id title updated")
    chats = [Chat(1, "a", "2026-11-28T19:00:00+07:00"), Chat(2, "b", "2026-11-26T10:00:00+07:00"),
             Chat(3, "c", "2026-11-01T10:00:00+07:00")]
    groups = chat_groups(chats, EVENING)
    assert [(label, [c.id for c in items]) for label, items in groups] == [
        ("Today", [1]), ("This week", [2]), ("Earlier", [3])]
    assert chat_groups([], EVENING) == []


def test_brief_label():
    assert brief_label(None, EVENING) == "Morning brief · not made yet"
    assert brief_label({"generated_at": "2026-11-28T06:31:00+07:00"}, EVENING) == "Morning brief · today 06:31"
    assert brief_label({"generated_at": "2026-11-27T06:30:00+07:00"}, EVENING) == "Morning brief · yesterday 06:30"
    assert brief_label({"generated_at": "2026-11-20T06:30:00+07:00"}, EVENING) == "Morning brief · 20 Nov"
