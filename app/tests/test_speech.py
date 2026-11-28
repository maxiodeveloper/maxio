"""Transcripts (M9): parsing, text shaping, summary plumbing and storage. No engine needed."""

import pytest

from maxio.studio import speech
from maxio.studio.speech import Segment


def test_progress_and_result_parsing():
    assert speech.parse_progress("whisper_print_progress_callback: progress =  35%") == 35
    assert speech.parse_progress("whisper_full_with_state: auto-detected language: en") is None
    data = {"result": {"language": "en"}, "transcription": [
        {"offsets": {"from": 0, "to": 8000}, "text": " And so, my fellow Americans,"},
        {"offsets": {"from": 8000, "to": 9000}, "text": " [BLANK_AUDIO]"},
        {"offsets": {"from": 9000, "to": 11000}, "text": " ask what you can do for your country."}]}
    segments, language = speech.parse_result(data)
    assert language == "en"
    assert segments == [Segment(0.0, 8.0, "And so, my fellow Americans,"),
                        Segment(9.0, 11.0, "ask what you can do for your country.")]
    assert speech.parse_result({}) == ([], "")


def test_clock():
    assert speech.clock(0) == "0:00" and speech.clock(754.9) == "12:34" and speech.clock(7265) == "2:01:05"


def _talk(minutes: int) -> list[Segment]:
    return [Segment(i * 10.0, i * 10.0 + 10, f"Sentence number {i} about staking yields.") for i in range(minutes * 6)]


def test_paragraphs_start_about_every_minute():
    paras = speech.paragraphs(_talk(3))
    assert [t for t, _ in paras] == [0.0, 60.0, 120.0]
    assert paras[0][1].startswith("Sentence number 0") and "Sentence number 5" in paras[0][1]
    assert speech.as_text(_talk(2)).startswith("[0:00] Sentence number 0")
    assert "\n\n[1:00] " in speech.as_text(_talk(2))


def test_sections_cover_everything_in_order():
    segs = _talk(60)
    parts = speech.sections(segs, size=2000)
    assert len(parts) > 3
    assert parts[0][0] == 0.0 and parts[-1][1] == segs[-1].end
    assert all(a < b for a, b, _ in parts) and all(parts[i][1] <= parts[i + 1][0] for i in range(len(parts) - 1))
    assert " ".join(text for _, _, text in parts) == " ".join(s.text for s in segs)


def test_summary_reads_every_section_then_writes_once():
    calls, phases = [], []

    def chat(messages, max_tokens, temperature):
        calls.append(messages[-1]["content"])
        return "- a point" if "part of a transcript" in messages[-1]["content"] else "**In short**: done."

    out = speech.summarize(chat, _talk(60), "English", lambda phase, p: phases.append((phase, round(p, 2))))
    n = len(speech.sections(_talk(60)))
    assert out == "**In short**: done."
    assert len(calls) == n + 1 and "write in English" in calls[-1]
    assert "[0:00] Sentence number 0" in calls[0] and "\n\n[0:30] Sentence number 3" in calls[0]  # real times
    assert phases[0][0].startswith("Reading 0:00 to ") and phases[-1][0] == "Writing the summary"
    assert all(0 <= p < 1 for _, p in phases)


def test_which_recordings_can_be_read(monkeypatch):
    assert speech.can_read("space.mp3") == "" and speech.can_read("CALL.WAV") == ""
    monkeypatch.setattr(speech, "find_ffmpeg", lambda: None)
    assert "FFmpeg" in speech.can_read("space.m4a")
    monkeypatch.setattr(speech, "find_ffmpeg", lambda: "ffmpeg")
    assert speech.can_read("space.m4a") == ""
    assert "MP3" in speech.can_read("notes.pdf")


def test_models_are_pinned():
    for m in speech.MODELS:
        assert m.file.url.startswith("https://huggingface.co/") and len(m.file.sha256) == 64 and m.file.size > 1e8
    assert len(speech.ENGINE.sha256) == 64
    assert speech.model_by_id("base").id == "base" and speech.model_by_id("nope").id == "small"


def test_transcripts_round_trip(tmp_path, monkeypatch):
    monkeypatch.setenv("MAXIO_HOME", str(tmp_path))
    t = speech.Transcript("space.mp3", "en", "Whisper small", 36.2, 297.0, _talk(1), "**In short**: staking.")
    saved = speech.save(t)
    assert saved.id and saved.at
    again = speech.load(saved.id)
    assert again == saved and again.segments[0] == Segment(0.0, 10.0, "Sentence number 0 about staking yields.")
    listed = speech.recent()
    assert listed == [{"id": saved.id, "at": saved.at, "name": "space.mp3", "language": "en",
                       "audio_seconds": 297.0, "seconds": 36.2}]
    assert speech.load("../settings") is None
    speech.delete(saved.id)
    assert speech.recent() == []


def test_not_installed_in_an_empty_home(tmp_path, monkeypatch):
    monkeypatch.setenv("MAXIO_HOME", str(tmp_path))
    assert not speech.installed(speech.MODELS[0])
    with pytest.raises(speech.SpeechError):
        speech.prepare_audio(tmp_path / "notes.txt", tmp_path)
