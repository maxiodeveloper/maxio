"""Turn a recording (an X Space, a podcast, a call) into text, on this PC.

whisper.cpp does the listening. Its official Windows build runs on the processor, which is
already fast enough: the "small" model transcribes about 9x faster than real time on a
6-core desktop, so a 2-hour Space takes about 13 minutes, and the graphics card stays free
for the summary the chat model writes afterwards. Engine and models are pinned by SHA-256
like everything else maxio downloads. Transcripts are kept in the transcripts folder.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import wave
import zipfile
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable

from ..ai.catalog import Download
from ..ai.download import data_dir, fetch
from ..ai.winjob import bind_to_this_process

ENGINE_VERSION = "b5907"
ENGINE = Download(
    name=f"whisper.cpp {ENGINE_VERSION}",
    url=f"https://github.com/ggml-org/whisper.cpp/releases/download/{ENGINE_VERSION}/whisper-bin-x64.zip",
    sha256="ecca07b277d943e9b9f4712856a144b857271a6b333104e511e1988e80db582b",
    size=9168428,
)


@dataclass(frozen=True)
class SpeechModel:
    id: str
    label: str
    note: str
    file: Download


_HF = "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/"
MODELS = [
    SpeechModel("small", "Accurate", "about 9x faster than real time", Download(
        "ggml-small-q5_1.bin", _HF + "ggml-small-q5_1.bin",
        "ae85e4a935d7a567bd102fe55afc16bb595bdb618e11b2fc7591bc08120411bb", 190085487)),
    SpeechModel("base", "Fast", "about 28x faster than real time, more mistakes with names", Download(
        "ggml-base.bin", _HF + "ggml-base.bin",
        "60ed5bc3dd14eea856493d334349b405782ddcaf0028d4b5df4088345fba2efe", 147951465)),
]

NATIVE = {".wav", ".mp3", ".flac", ".ogg"}  # whisper.cpp reads these itself
CONVERT = {".m4a", ".aac", ".mp4", ".webm", ".mkv", ".mov", ".opus", ".wma", ".m4b", ".ts"}  # need ffmpeg
Status = Callable[[str, int, int], None]  # (stage, done, total)


class SpeechError(RuntimeError):
    pass


@dataclass
class Segment:
    start: float  # seconds
    end: float
    text: str


@dataclass
class Transcript:
    name: str
    language: str
    model: str
    seconds: float  # how long transcribing took
    audio_seconds: float
    segments: list[Segment] = field(default_factory=list)
    summary: str = ""
    id: str = ""
    at: str = ""


def model_by_id(model_id: str) -> SpeechModel:
    return next((m for m in MODELS if m.id == model_id), MODELS[0])


# ---- engine and models ----------------------------------------------------------------------

def _engine_dir() -> Path:
    return data_dir() / "engines" / f"whisper-{ENGINE_VERSION}"


def engine_exe() -> Path | None:
    folder = _engine_dir()
    return next(folder.rglob("whisper-cli.exe"), None) if folder.exists() else None


def model_path(model: SpeechModel) -> Path:
    return data_dir() / "models" / model.file.name


def installed(model: SpeechModel) -> bool:
    marker = model_path(model).with_name(model.file.name + ".ok")
    return engine_exe() is not None and marker.exists() and marker.read_text().strip() == model.file.sha256


def ensure(model: SpeechModel, status: Status | None = None) -> tuple[Path, Path]:
    """Download (once) the engine and ``model``. Returns (whisper-cli.exe, model file)."""
    exe = engine_exe()
    if exe is None:
        root = data_dir() / "engines"
        archive = fetch(ENGINE, root / f"whisper-{ENGINE_VERSION}-x64.zip",
                        (lambda d, t: status("engine", d, t)) if status else None)
        tmp = _engine_dir().with_name(_engine_dir().name + ".tmp")
        shutil.rmtree(tmp, ignore_errors=True)
        with zipfile.ZipFile(archive) as z:
            z.extractall(tmp)  # zipfile strips absolute paths and ".." parts
        tmp.replace(_engine_dir())
        exe = engine_exe()
        if exe is None:
            raise SpeechError("whisper-cli.exe is missing from the downloaded engine")
    path = fetch(model.file, model_path(model), (lambda d, t: status("model", d, t)) if status else None)
    return exe, path


# ---- audio ----------------------------------------------------------------------------------

def find_ffmpeg() -> str | None:
    return shutil.which("ffmpeg")


def can_read(name: str) -> str:
    """'' if this file can be transcribed, else why not."""
    ext = Path(name).suffix.lower()
    if ext in NATIVE:
        return ""
    if ext in CONVERT:
        return "" if find_ffmpeg() else (f"{ext} files need FFmpeg, which is not installed on this PC. "
                                         "Convert the recording to MP3 or WAV first.")
    return "Use an audio or video recording: MP3, WAV, FLAC, OGG, M4A or MP4."


def wav_seconds(path: Path) -> float:
    try:
        with wave.open(str(path)) as w:
            return w.getnframes() / float(w.getframerate() or 1)
    except (wave.Error, OSError, EOFError):
        return 0.0


def prepare_audio(src: Path, workdir: Path) -> Path:
    """The file whisper.cpp will read: ``src`` itself, or a 16 kHz mono WAV made with FFmpeg."""
    problem = can_read(src.name)
    if problem:
        raise SpeechError(problem)
    if src.suffix.lower() in NATIVE:
        return src
    out = workdir / "audio.wav"
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    r = subprocess.run([find_ffmpeg(), "-y", "-v", "error", "-i", str(src), "-vn", "-ar", "16000", "-ac", "1",
                        "-c:a", "pcm_s16le", str(out)], capture_output=True, text=True, creationflags=flags)
    if r.returncode != 0 or not out.exists():
        reason = (r.stderr.strip().splitlines() or ["unknown error"])[-1]
        raise SpeechError("FFmpeg could not read this recording: " + reason)
    return out


# ---- transcribing ---------------------------------------------------------------------------

_PROGRESS = re.compile(r"progress\s*=\s*(\d+)%")
_NOT_SPEECH = {"[BLANK_AUDIO]", "[ Silence ]", "[MUSIC]", "(music)", "[Music]"}


def parse_progress(line: str) -> int | None:
    m = _PROGRESS.search(line)
    return int(m.group(1)) if m else None


def parse_result(data: dict) -> tuple[list[Segment], str]:
    """Segments and language from whisper.cpp's JSON output."""
    segments = []
    for item in data.get("transcription") or []:
        text = (item.get("text") or "").strip()
        offsets = item.get("offsets") or {}
        if text and text not in _NOT_SPEECH:
            segments.append(Segment(offsets.get("from", 0) / 1000, offsets.get("to", 0) / 1000, text))
    return segments, (data.get("result") or {}).get("language") or ""


def default_threads() -> int:
    """All logical cores: measured fastest (12 threads beat 6 on a 6-core, 12-thread processor)."""
    try:
        import psutil
        cores = psutil.cpu_count(logical=True) or 4
    except Exception:
        cores = 4
    return max(2, min(cores, 16))


def transcribe(src: Path, model: SpeechModel, language: str = "auto", translate: bool = False,
               on_progress: Callable[[int], None] | None = None, status: Status | None = None,
               holder: dict | None = None, prompt: str = "") -> Transcript:
    """Transcribe ``src``. ``translate`` writes the text in English whatever the spoken language.
    ``holder['proc']`` is set while the engine runs, so the caller can stop it (and then sets
    ``holder['stopped']``)."""
    exe, weights = ensure(model, status)
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="maxio-speech-") as tmp:
        work = Path(tmp)
        audio = prepare_audio(src, work)
        out_base = work / "result"
        cmd = [str(exe), "-m", str(weights), "-f", str(audio), "-l", language, "-t", str(default_threads()),
               # Greedy decoding (what OpenAI's own Whisper defaults to) is about 1.4x faster than a
               # beam of 5 and keeps a 2-hour recording under 15 minutes with the small model.
               "-bs", "1", "-bo", "1", "-oj", "-of", str(out_base), "-pp"]
        if translate:
            cmd.append("-tr")
        if prompt:  # words the recording is likely to contain, so they are spelled right
            cmd += ["--prompt", prompt]
        flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, cwd=exe.parent,
                                creationflags=flags)
        bind_to_this_process(proc)  # stops with maxio, even on a crash
        if holder is not None:
            holder["proc"] = proc
        tail: list[str] = []
        assert proc.stderr is not None
        for raw in proc.stderr:
            line = raw.decode("utf-8", "replace").rstrip()
            tail = (tail + [line])[-12:]
            pct = parse_progress(line)
            if pct is not None and on_progress:
                on_progress(pct)
        code = proc.wait()
        if holder is not None:
            holder["proc"] = None
            if holder.get("stopped"):
                raise SpeechError("Stopped")
        result_file = out_base.with_suffix(".json")
        if code != 0 or not result_file.exists():
            raise SpeechError(f"The transcription engine stopped with an error ({code}): " + " ".join(tail[-2:])[:300])
        segments, detected = parse_result(json.loads(result_file.read_text(encoding="utf-8", errors="replace")))
        audio_seconds = wav_seconds(audio) or (segments[-1].end if segments else 0.0)
    if not segments:
        raise SpeechError("No speech was found in this recording")
    return Transcript(name=src.name, language="en" if translate else (detected or language),
                      model=f"Whisper {model.id}", seconds=round(time.monotonic() - started, 1),
                      audio_seconds=round(audio_seconds, 1), segments=segments)


# ---- text and summary -----------------------------------------------------------------------

def clock(seconds: float) -> str:
    s = int(seconds)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def paragraphs(segments: list[Segment], every: float = 60.0) -> list[tuple[float, str]]:
    """Segments joined into readable paragraphs, a new one about every ``every`` seconds."""
    out: list[tuple[float, str]] = []
    start, parts = 0.0, []
    for seg in segments:
        if parts and seg.start - start >= every:
            out.append((start, " ".join(parts)))
            parts = []
        if not parts:
            start = seg.start
        parts.append(seg.text)
    if parts:
        out.append((start, " ".join(parts)))
    return out


def as_text(segments: list[Segment], every: float = 60.0) -> str:
    return "\n\n".join(f"[{clock(t)}] {text}" for t, text in paragraphs(segments, every))


def sections(segments: list[Segment], size: int = 9000) -> list[tuple[float, float, str]]:
    """(start, end, text) pieces of about ``size`` characters for the summary's first pass."""
    out, parts, length, start = [], [], 0, 0.0
    for seg in segments:
        if not parts:
            start = seg.start
        parts.append(seg.text)
        length += len(seg.text) + 1
        if length >= size:
            out.append((start, seg.end, " ".join(parts)))
            parts, length = [], 0
    if parts:
        out.append((start, segments[-1].end, " ".join(parts)))
    return out


MAP_PROMPT = ("This is part of a transcript of a recording, from {a} to {b}. Each paragraph starts with its time "
              "in square brackets. Speech recognition may have misheard names. Write 3 to 6 terse bullet points "
              "with what was said that matters: claims, numbers, names, decisions, disagreements. Start every "
              "bullet with the time of the paragraph it comes from, copied exactly, like [12:30]. "
              "No introduction.\n\n{text}")
REDUCE_PROMPT = ("Below are notes on every part of a recording ({length} long), in order. Each note starts with "
                 "the time it was said. Using only these notes, write in {language}:\n"
                 "1. **In short**: two or three sentences.\n"
                 "2. **Key points**: 5 to 8 bullet points, each starting with the time from its note, like "
                 "[12:30]. Never invent a time.\n"
                 "3. **Worth checking**: claims or numbers a listener should verify, if any.\n"
                 "Do not add anything that is not in the notes, and give no financial advice.\n\n{notes}")
Chat = Callable[[list[dict], int, float], str]  # (messages, max_tokens, temperature) -> text


def summarize(chat: Chat, segments: list[Segment], language: str = "English",
              progress: Callable[[str, float], None] | None = None) -> str:
    """Notes per section, then one summary. ``chat`` is the local model."""
    work = sections(segments)
    notes = []
    for i, (a, b, text) in enumerate(work, start=1):
        if progress:
            progress(f"Reading {clock(a)} to {clock(b)} ({i}/{len(work)})", (i - 1) / (len(work) + 1))
        # The model sees real times every half minute, so the summary can cite them instead of guessing.
        stamped = as_text([s for s in segments if a <= s.start < b], every=30.0) or text
        notes.append(chat([{"role": "user", "content": MAP_PROMPT.format(a=clock(a), b=clock(b), text=stamped)}],
                          350, 0.2))
    while sum(len(n) for n in notes) > 16000 and len(notes) > 1:  # very long recordings: fold the notes
        notes = [chat([{"role": "user", "content": "Merge these notes into at most 8 bullet points, keeping the "
                        "times and numbers:\n\n" + "\n\n".join(notes[j:j + 4])}], 400, 0.2)
                 for j in range(0, len(notes), 4)]
    if progress:
        progress("Writing the summary", len(work) / (len(work) + 1))
    prompt = REDUCE_PROMPT.format(length=clock(segments[-1].end), language=language, notes="\n\n".join(notes))
    return chat([{"role": "user", "content": prompt}], 900, 0.3).strip()


# ---- saved transcripts ----------------------------------------------------------------------

_ID = re.compile(r"\d{8}-\d{6}")


def _dir() -> Path:
    d = data_dir() / "transcripts"
    d.mkdir(parents=True, exist_ok=True)
    return d


def save(t: Transcript) -> Transcript:
    if not t.id:
        now = datetime.now().astimezone()
        t.id, t.at = now.strftime("%Y%m%d-%H%M%S"), now.isoformat(timespec="seconds")
    (_dir() / f"{t.id}.json").write_text(json.dumps(asdict(t), indent=1, ensure_ascii=False), encoding="utf-8")
    return t


def load(tid: str) -> Transcript | None:
    if not _ID.fullmatch(tid):
        return None
    try:
        data = json.loads((_dir() / f"{tid}.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    data["segments"] = [Segment(**s) for s in data.get("segments", [])]
    return Transcript(**data)


def recent(limit: int = 12) -> list[dict]:
    """Newest first, without the segments (for lists)."""
    out = []
    for path in sorted(_dir().glob("*.json"), reverse=True)[:limit]:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        out.append({k: data.get(k) for k in ("id", "at", "name", "language", "audio_seconds", "seconds")})
    return out


def delete(tid: str) -> None:
    if _ID.fullmatch(tid):
        (_dir() / f"{tid}.json").unlink(missing_ok=True)
