"""Talking to the pet: listen for one sentence, write it down, work out what it asks for.

The microphone is opened only when the user presses the speak key or the Speak label, and
closed as soon as they stop talking. The audio goes to whisper.cpp on this PC (the same
engine Creative studio uses) through a temporary file that is deleted right away. Nothing
is recorded while the pet idles.
"""

from __future__ import annotations

import re
import tempfile
import threading
import time
import wave
from array import array
from pathlib import Path

RATE = 16000
BLOCK = 480  # 30 ms
BLOCK_SECONDS = BLOCK / RATE
MAX_SECONDS = 14.0
WAIT_FOR_SPEECH = 6.0  # give up if nobody speaks
END_SILENCE = 1.1  # this much quiet after speech ends the sentence
_busy = threading.Lock()


class VoiceError(RuntimeError):
    pass


def loudness(block: bytes) -> float:
    """Root mean square of one block of 16-bit samples."""
    samples = array("h")
    samples.frombytes(block[:len(block) - len(block) % 2])
    if not samples:
        return 0.0
    return (sum(s * s for s in samples) / len(samples)) ** 0.5


def speech_span(levels: list[float]) -> tuple[int, int] | None:
    """(first, last) loud block, or None if nothing sounds like speech yet. The threshold adapts
    to the room: three times the quietest stretch, and never below a whisper."""
    if len(levels) < 8:
        return None
    quiet = sorted(levels)[max(1, len(levels) // 10)]
    threshold = max(quiet * 3.0, 260.0)
    loud = [i for i, v in enumerate(levels) if v >= threshold]
    return (loud[0], loud[-1]) if len(loud) >= 4 else None


def sentence_done(levels: list[float]) -> tuple[int, int] | None:
    """The blocks to keep once speech has been followed by enough silence, else None."""
    span = speech_span(levels)
    if span is None or (len(levels) - 1 - span[1]) * BLOCK_SECONDS < END_SILENCE:
        return None
    return max(span[0] - 8, 0), min(span[1] + 8, len(levels) - 1)


def record() -> bytes:
    """One spoken sentence as 16 kHz mono PCM, or b'' if nothing was said."""
    try:
        import sounddevice as sd
    except (ImportError, OSError) as exc:
        raise VoiceError("Voice needs a microphone driver that is not available on this PC.") from exc
    try:
        stream = sd.RawInputStream(samplerate=RATE, channels=1, dtype="int16", blocksize=BLOCK)
        stream.start()
    except Exception as exc:
        raise VoiceError("No microphone was found, or Windows blocks access to it.") from exc
    blocks: list[bytes] = []
    levels: list[float] = []
    started = time.monotonic()
    try:
        while time.monotonic() - started < MAX_SECONDS:
            data, _ = stream.read(BLOCK)
            blocks.append(bytes(data))
            levels.append(loudness(blocks[-1]))
            cut = sentence_done(levels)
            if cut:
                return b"".join(blocks[cut[0]:cut[1] + 1])
            if speech_span(levels) is None and time.monotonic() - started > WAIT_FOR_SPEECH:
                return b""
    finally:
        stream.stop()
        stream.close()
    span = speech_span(levels)  # still talking at the time limit: keep what was said
    return b"".join(blocks[max(span[0] - 8, 0):span[1] + 1]) if span else b""


def transcribe(pcm: bytes) -> str:
    from ..studio import speech
    model = speech.model_by_id("base")  # fast, and plenty for a spoken command
    with tempfile.TemporaryDirectory(prefix="maxio-voice-") as tmp:
        path = Path(tmp) / "said.wav"
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes(pcm)
        try:
            # English commands for now; the hint makes whisper spell the name the way it is written.
            result = speech.transcribe(path, model, language="en", prompt="Maxio, read this chart.")
        except speech.SpeechError:
            return ""
    return " ".join(seg.text for seg in result.segments).strip()


# The name at the start, however it was heard ("Maxio", "Max IO", "MacShow", "Maksio"): "maxio"
# itself, or a short word starting with "ma" (plus at most one more short word) and then a pause.
_NAME = re.compile(r"^\s*(?:hey[\s,]+)?(?:maxio\b[\s,.:!]*|ma[a-z]{1,8}(?:[\s-][a-z]{1,3})?\s*[,.:!]+\s*)", re.I)
_CHART = re.compile(r"\b(read|explain|analy[sz]e|look at|what(?:'s| is| does)?)\b.{0,40}\bchart\b", re.I)
_IMAGE = re.compile(r"^(?:please\s+)?(?:draw|paint|generate|create|make)\s+(?:me\s+)?(?:an?\s+)?"
                    r"(?:(?:picture|image|drawing|painting|photo)\s+(?:of\s+)?)?(.+)$", re.I)
_BRIEF = re.compile(r"\b(morning brief|news brief|today'?s? (?:brief|news))\b", re.I)
_SCORE = re.compile(r"\b(measure|benchmark|score)\b.{0,30}\b(pc|rig|computer|machine)\b|\bpc score\b", re.I)


def route(said: str) -> dict:
    """What a spoken (or typed) sentence asks for.
    {"kind": "chart" | "image" | "brief" | "score" | "ask" | "none", "text": the words to use}"""
    text = _NAME.sub("", said.strip()).strip()
    plain = text.rstrip(".!?").strip()
    if not plain:
        return {"kind": "none", "text": ""}
    if _CHART.search(plain):
        return {"kind": "chart", "text": plain}
    m = _IMAGE.match(plain)
    if m and len(m.group(1).split()) >= 2:
        return {"kind": "image", "text": m.group(1).strip()}
    if _BRIEF.search(plain):
        return {"kind": "brief", "text": plain}
    if _SCORE.search(plain):
        return {"kind": "score", "text": plain}
    return {"kind": "ask", "text": text}


_fetching = threading.Lock()


def voice_ready() -> bool:
    """True when the speech engine and model are on this PC. If not, start fetching them in the
    background (the pinned, checksummed download Creative studio uses) and say no for now."""
    from ..studio import speech
    model = speech.model_by_id("base")
    if speech.installed(model):
        return True

    def fetch() -> None:
        try:
            speech.ensure(model)
        except Exception:
            pass  # no network: the next try starts it again
        finally:
            _fetching.release()

    if _fetching.acquire(blocking=False):
        threading.Thread(target=fetch, daemon=True, name="pet-voice-model").start()
    return False


def listen() -> dict:
    """Record one sentence and say what it asks for. One listener at a time."""
    if not voice_ready():
        return {"ok": False, "error": "Getting the voice model ready (about 150 MB, once). Try again in a minute."}
    if not _busy.acquire(blocking=False):
        return {"ok": False, "error": "Already listening."}
    try:
        pcm = record()
        if not pcm:
            return {"ok": False, "error": "I did not hear anything."}
        said = transcribe(pcm)
        if not said:
            return {"ok": False, "error": "I could not make out the words. Try again a little closer to the mic."}
        return {"ok": True, "heard": said, **route(said)}
    except VoiceError as exc:
        return {"ok": False, "error": str(exc)}
    finally:
        _busy.release()
