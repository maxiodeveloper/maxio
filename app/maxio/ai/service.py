"""One shared Private AI service for the window: set up once in the background,
then answer questions in stored chats. The UI polls ``snapshot()``; worker
threads never touch UI.

An answer goes: chat history from disk -> long-term memory and PDF excerpts in
the system prompt -> as much history as fits the window -> stream the answer ->
save it -> one short extra call to update long-term memory. Whole-document
summaries take a longer path (map each section, then reduce), because a 40-page
whitepaper doesn't fit an 8k window.
"""

from __future__ import annotations

import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Callable, Iterator

from . import memory, pdf
from .chats import ChatStore, Chunk
from .context import build_messages, doc_block, est_tokens
from .catalog import Model, pick_model, pick_vision_model
from .server import ChatResult, LlamaServer, ensure_engine, ensure_model, ensure_ready, installed

SYSTEM = (
    "You are maxio, a private assistant running fully offline on the user's own PC. "
    "Be concise and concrete. Always reply in the language of the user's latest message. "
    "When markets come up, explain and summarise; never tell the user to buy or sell, "
    "and remind them it is not financial advice."
)

MAP_PROMPT = ("These are pages {a}-{b} of \"{name}\". Write 4 to 8 terse bullet points with the key "
              "facts, numbers, names and claims on these pages. No introduction.\n\n{text}")
REDUCE_PROMPT = ("Below are section notes covering all of \"{name}\" ({pages} pages), in order. Using only "
                 "these notes, answer the user's request: {question}\n\nStructure the answer with short "
                 "headings or bullets, mention page ranges where useful, and reply in the language of the "
                 "user's request.\n\n{notes}")
REDUCE_LIMIT = 4800  # tokens of notes that fit one reduce step with room for the answer
INTENT_PROMPT = ("A user attached a document and wrote the message below (it may be in any language). "
                 "Does the message ask for a summary or overview of the whole document, rather than a "
                 "specific question about part of it? Answer with one word: yes or no.\n\nMessage: {question}")


SCAN_PROMPT = ("Transcribe all the text on this page exactly as written, in reading order. "
               "Keep tables as lines of text. Output only the text of the page, nothing else.")


@dataclass
class Snapshot:
    stage: str = "idle"  # idle, engine, model, starting, ready, error
    done: int = 0
    total: int = 0
    error: str = ""
    model: str = ""
    device: str = ""
    layers: str = ""
    busy: bool = False
    chat_id: int | None = None  # chat being answered right now
    phase: str = ""  # e.g. "Reading pages 10-18 (2/5)", "Updating memory"
    partial: str = ""
    last: ChatResult | None = None
    elapsed: float = 0.0  # seconds the last answer took, end to end
    new_memories: list[str] = field(default_factory=list)
    turn: int = 0  # increments when an answer finishes
    task: str = "chat"  # what the current or last answer was for: "chat" or "vision"
    vision_stage: str = "idle"  # idle, downloading, ready, error (the chart reader's model)
    vision_done: int = 0
    vision_total: int = 0
    vision_error: str = ""


@dataclass
class AiService:
    vram_gb: float = 0.0
    _snap: Snapshot = field(default_factory=Snapshot)
    _lock: threading.Lock = field(default_factory=threading.Lock)
    _server: LlamaServer | None = None
    _store: ChatStore | None = None

    @property
    def store(self) -> ChatStore:
        if self._store is None:
            self._store = ChatStore()
        return self._store

    def snapshot(self) -> Snapshot:
        with self._lock:
            s = Snapshot(**vars(self._snap))
            s.new_memories = list(self._snap.new_memories)
            return s

    def _set(self, **kw) -> None:
        with self._lock:
            for k, v in kw.items():
                setattr(self._snap, k, v)

    # ---- engine ---------------------------------------------------------------
    def start(self) -> None:
        """Begin setup in the background. Safe to call again after an error."""
        with self._lock:
            if self._snap.stage not in ("idle", "error"):
                return
            self._snap.stage, self._snap.error = "engine", ""
        threading.Thread(target=self._setup, daemon=True).start()

    def _setup(self) -> None:
        try:
            server = ensure_ready(self.vram_gb, lambda s, d, t: self._set(stage=s, done=d, total=t))
        except Exception as exc:  # shown in the window, with a retry button
            self._set(stage="error", error=str(exc))
            return
        self._server = server
        self._announce(server)

    def _announce(self, server: LlamaServer) -> None:
        layers = server.layers
        self._set(stage="ready", model=server.model.label, device=server.device or "GPU",
                  layers=f"{layers[0]}/{layers[1]}" if layers else "")

    # ---- one model in VRAM at a time --------------------------------------------
    @property
    def chat_model(self) -> Model:
        return pick_model(self.vram_gb)

    @property
    def vision_model(self) -> Model:
        return pick_vision_model(self.vram_gb)

    def _ensure(self, model: Model) -> LlamaServer:
        """Make ``model`` the one running. Chat and vision models don't fit in VRAM together,
        so switching stops the other first (a few seconds). Call only while holding ``busy``."""
        if self._server is not None and self._server.model.id == model.id:
            return self._server
        self._set(phase=f"Loading {model.label}")
        if self._server is not None:
            self._server.stop()
            self._server = None
        self._server = ensure_ready(self.vram_gb, None, model)
        self._announce(self._server)
        return self._server

    # ---- chart reader (vision) ------------------------------------------------------
    def vision_ready(self) -> bool:
        return installed(self.vram_gb, self.vision_model)

    def install_vision(self) -> None:
        """One-time download of the vision model, on the user's click."""
        with self._lock:
            if self._snap.vision_stage == "downloading":
                return
            self._snap.vision_stage, self._snap.vision_error = "downloading", ""

        def run() -> None:
            try:
                report = lambda s, d, t: self._set(vision_done=d, vision_total=t)  # noqa: E731
                ensure_engine(report)
                ensure_model(self.vision_model, report)
                self._set(vision_stage="ready")
            except Exception as exc:
                self._set(vision_stage="error", vision_error=str(exc))

        threading.Thread(target=run, daemon=True).start()

    def look(self, image_png_b64: str, question: str, system: str,
             finish: Callable[[str], str] = lambda text: text, survey: str | None = None,
             brief: Callable[[str], str] | None = None) -> bool:
        """Answer a question about an image with the vision model. ``finish`` post-processes
        the final text (the chart reader adds its disclaimer there). With ``survey``, the model
        first answers that short prompt about the image; its notes (not shown) then go into the
        final question, or ``brief(notes)`` builds it. Small vision models read charts far
        better in steps."""
        with self._lock:
            # The chart page may be the first thing opened: then the engine starts straight
            # with the vision model ("starting" keeps start() from loading the chat model too).
            if self._snap.stage not in ("ready", "idle", "error") or self._snap.busy:
                return False
            if self._snap.stage != "ready":
                self._snap.stage = "starting"
            self._snap.busy, self._snap.partial, self._snap.chat_id = True, "", None
            self._snap.task, self._snap.phase, self._snap.error = "vision", "Thinking", ""
        threading.Thread(target=self._look, args=(image_png_b64, question, system, finish, survey, brief),
                         daemon=True).start()
        return True

    def _look(self, image_png_b64: str, question: str, system: str, finish: Callable[[str], str],
              survey: str | None = None, brief: Callable[[str], str] | None = None) -> None:
        started = time.monotonic()
        image = {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{image_png_b64}"}}
        try:
            server = self._ensure(self.vision_model)
            if survey:
                self._set(phase="Looking at the chart")
                notes = server.chat([{"role": "user", "content": [image, {"type": "text", "text": survey}]}],
                                    max_tokens=300, temperature=0).text
                question = brief(notes) if brief else \
                    f"Notes from a first careful look at this image:\n{notes}\n\n{question}"
            self._set(phase="Reading the image")
            messages = [{"role": "system", "content": system},
                        {"role": "user", "content": [image, {"type": "text", "text": question}]}]
            result = server.chat(messages, self._on_token, max_tokens=900, temperature=0.2)
            text = finish(result.text)
            result = ChatResult(text, result.tokens, result.tokens_per_second, result.prompt_tokens_per_second)
            self._set(busy=False, last=result, partial=text, phase="", elapsed=time.monotonic() - started,
                      turn=self.snapshot().turn + 1)
        except Exception as exc:
            if self._server is None:  # nothing running: let the Private AI screen set up again
                self._set(stage="idle")
            self._set(busy=False, phase="", error=f"Chart reading failed: {exc}", turn=self.snapshot().turn + 1)

    # ---- scanned PDFs ---------------------------------------------------------
    def read_scan(self, chat_id: int, name: str, pictures: list[bytes], question: str) -> bool:
        """Read page pictures with the vision model, attach the text to the chat, then answer ``question``."""
        with self._lock:
            if self._snap.stage not in ("ready", "idle", "error") or self._snap.busy or not pictures:
                return False
            if self._snap.stage != "ready":
                self._snap.stage = "starting"
            self._snap.busy, self._snap.partial, self._snap.chat_id = True, "", chat_id
            self._snap.task, self._snap.phase, self._snap.error = "chat", "Opening the scan", ""
            self._snap.new_memories = []
        threading.Thread(target=self._scan, args=(chat_id, name, pictures, question), daemon=True).start()
        return True

    def _scan(self, chat_id: int, name: str, pictures: list[bytes], question: str) -> None:
        import base64

        from . import pdf
        try:
            server = self._ensure(self.vision_model)
            pages = []
            for number, png in enumerate(pictures, start=1):
                self._set(phase=f"Reading page {number} of {len(pictures)}")
                image = {"type": "image_url",
                         "image_url": {"url": "data:image/png;base64," + base64.b64encode(png).decode()}}
                text = server.chat([{"role": "user", "content": [image, {"type": "text", "text": SCAN_PROMPT}]}],
                                   max_tokens=1500, temperature=0).text
                pages.append(" ".join(text.split()))
            if not any(pages):
                raise ValueError("no text could be read from the pages")
            self.store.add_document(chat_id, name, len(pages), pdf.chunk_pages(pages))
            self.store.add_message(chat_id, "user", question)
        except Exception as exc:
            if self._server is None:
                self._set(stage="idle")
            self._set(busy=False, phase="", error=f"Reading the scan failed: {exc}", turn=self.snapshot().turn + 1)
            return
        self._answer(chat_id, question)  # switches back to the chat model and finishes the turn

    # ---- answering ------------------------------------------------------------
    def ask(self, chat_id: int, question: str) -> bool:
        question = question.strip()
        with self._lock:
            if self._snap.stage != "ready" or self._snap.busy or not question:
                return False
            self._snap.busy, self._snap.partial, self._snap.chat_id = True, "", chat_id
            self._snap.phase, self._snap.error, self._snap.new_memories = "Thinking", "", []
            self._snap.task = "chat"
        self.store.add_message(chat_id, "user", question)
        threading.Thread(target=self._answer, args=(chat_id, question), daemon=True).start()
        return True

    def _on_token(self, piece: str) -> None:
        with self._lock:
            self._snap.partial += piece
            self._snap.phase = "Writing"

    def _answer(self, chat_id: int, question: str) -> None:
        started = time.monotonic()
        try:
            self._ensure(self.chat_model)  # back from the chart reader's model, if needed
            chunks = self.store.chunks(chat_id)
            facts = [m.text for m in self.store.memories()]
            if chunks and self._wants_summary(question):
                result = self._summarize(chunks, question, self._on_token)
            else:
                result = self._reply(chat_id, question, chunks, facts)
            self.store.add_message(chat_id, "assistant", result.text, result.tokens, result.tokens_per_second)
            elapsed = time.monotonic() - started
            self._set(phase="Updating memory", partial=result.text)
            added = self._remember(chat_id, question, facts)
            self._set(busy=False, last=result, elapsed=elapsed, new_memories=added, phase="",
                      turn=self.snapshot().turn + 1)
        except Exception as exc:
            self._set(busy=False, phase="", error=f"Answer failed: {exc}", turn=self.snapshot().turn + 1)

    def _wants_summary(self, question: str) -> bool:
        """Whole-document summary or a question about part of it? English keywords answer
        instantly; anything else (any language) gets a one-word judgement from the model."""
        if pdf.is_summary_request(question):
            return True
        self._set(phase="Reading your request")
        try:
            r = self._server.chat([{"role": "user", "content": INTENT_PROMPT.format(question=question[:500])}],
                                  max_tokens=3, temperature=0)
        except Exception:
            return False  # fall back to answering from the most relevant pages
        return r.text.strip().lower().startswith("yes")

    def _reply(self, chat_id: int, question: str, chunks: list[Chunk], facts: list[str]) -> ChatResult:
        system = SYSTEM + memory.system_block(facts)
        if chunks:
            order = pdf.rank([c.text for c in chunks], question, k=8)
            system += doc_block([chunks[i] for i in order])
            # Reading ~3k tokens of excerpts takes the model a few seconds; say what it is doing.
            self._set(phase="Reading the relevant pages")
        else:
            self._set(phase="Thinking")
        history = self.store.messages(chat_id)[:-1]  # the question itself goes last, below
        messages = build_messages(system, history, question, self._server.model.context)
        return self._server.chat(messages, self._on_token)

    def _summarize(self, chunks: list[Chunk], question: str,
                   on_token: Callable[[str], None]) -> ChatResult:
        """Map: notes per ~9k-character section. Reduce: one answer from all notes."""
        by_doc: dict[str, list[tuple[int, str]]] = {}
        for c in chunks:
            by_doc.setdefault(c.doc_name, []).append((c.page, c.text))
        work = [(name, a, b, text) for name, cs in by_doc.items() for a, b, text in pdf.summary_sections(cs)]
        notes: list[str] = []
        for i, (name, a, b, text) in enumerate(work, start=1):
            self._set(phase=f"Reading {name}, pages {a}-{b} ({i}/{len(work)})")
            r = self._server.chat([{"role": "user", "content": MAP_PROMPT.format(a=a, b=b, name=name, text=text)}],
                                  max_tokens=350, temperature=0.2)
            notes.append(f"Pages {a}-{b}:\n{r.text}")
        # Very long documents: fold the notes until they fit one reduce step.
        while est_tokens("\n\n".join(notes)) > REDUCE_LIMIT and len(notes) > 1:
            self._set(phase=f"Combining {len(notes)} section notes")
            folded = []
            for j in range(0, len(notes), 5):
                group = "\n\n".join(notes[j:j + 5])
                r = self._server.chat([{"role": "user", "content": "Merge these notes into at most 8 bullet "
                                        f"points, keeping page ranges and numbers:\n\n{group}"}],
                                      max_tokens=400, temperature=0.2)
                folded.append(r.text)
            notes = folded
        names = ", ".join(by_doc)
        pages = max(c.page for c in chunks)
        self._set(phase="Writing the summary")
        prompt = REDUCE_PROMPT.format(name=names, pages=pages, question=question, notes="\n\n".join(notes))
        return self._server.chat([{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
                                 on_token, max_tokens=1100, temperature=0.3)

    def _remember(self, chat_id: int, question: str, known: list[str]) -> list[str]:
        """Ask the model for durable facts in the user's message; store the new ones."""
        if not memory.worth_checking(question):
            return []
        try:
            r = self._server.chat([{"role": "user", "content": memory.build_prompt(question, known)}],
                                  max_tokens=200, temperature=0)
        except Exception:
            return []  # memory is a bonus; never fail the answer over it
        return [f for f in memory.parse_facts(r.text) if self.store.add_memory(f, chat_id)]

    # ---- benchmark access -----------------------------------------------------
    @contextmanager
    def borrow(self, timeout: float = 240) -> Iterator[LlamaServer | None]:
        """Hold the engine for a benchmark: start it if needed, block chat while held.

        Yields None if the engine is not installed or failed to start (see snapshot().error).
        Never starts a download: that stays an explicit choice in the Private AI tab.
        """
        if self.snapshot().stage == "idle" and not installed(self.vram_gb):
            yield None
            return
        self.start()
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            with self._lock:
                stage, busy = self._snap.stage, self._snap.busy
                if stage == "ready" and not busy:
                    self._snap.busy = True
                    break
            if stage == "error":
                yield None
                return
            time.sleep(0.25)
        else:
            yield None
            return
        try:
            try:
                server = self._ensure(self.chat_model)  # benchmarks and briefs use the chat model
            except Exception as exc:
                self._set(error=str(exc))
                server = None
            yield server
        finally:
            self._set(busy=False, phase="")

    def stop(self) -> None:
        if self._server:
            self._server.stop()
            self._server = None
