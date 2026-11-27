"""Local storage for Private AI: chats, messages, long-term memory and documents.

One SQLite file in maxio's data folder. Nothing here is ever uploaded.
"""

from __future__ import annotations

import sqlite3
import threading
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .download import data_dir

SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS chats (
  id INTEGER PRIMARY KEY, title TEXT NOT NULL, created TEXT NOT NULL, updated TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS messages (
  id INTEGER PRIMARY KEY, chat_id INTEGER NOT NULL REFERENCES chats(id) ON DELETE CASCADE,
  role TEXT NOT NULL, content TEXT NOT NULL, created TEXT NOT NULL,
  tokens INTEGER DEFAULT 0, tps REAL DEFAULT 0);
CREATE TABLE IF NOT EXISTS memories (
  id INTEGER PRIMARY KEY, text TEXT NOT NULL, created TEXT NOT NULL,
  chat_id INTEGER REFERENCES chats(id) ON DELETE SET NULL);
CREATE TABLE IF NOT EXISTS documents (
  id INTEGER PRIMARY KEY, chat_id INTEGER NOT NULL REFERENCES chats(id) ON DELETE CASCADE,
  name TEXT NOT NULL, pages INTEGER NOT NULL, chars INTEGER NOT NULL, created TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS chunks (
  id INTEGER PRIMARY KEY, doc_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  idx INTEGER NOT NULL, page INTEGER NOT NULL, text TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS messages_chat ON messages(chat_id, id);
CREATE INDEX IF NOT EXISTS chunks_doc ON chunks(doc_id, idx);
"""

MAX_MEMORIES = 60


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


@dataclass(frozen=True)
class Chat:
    id: int
    title: str
    updated: str


@dataclass(frozen=True)
class Message:
    id: int
    role: str
    content: str
    tokens: int = 0
    tps: float = 0.0


@dataclass(frozen=True)
class Memory:
    id: int
    text: str


@dataclass(frozen=True)
class Document:
    id: int
    name: str
    pages: int
    chars: int


@dataclass(frozen=True)
class Chunk:
    doc_name: str
    page: int
    text: str


class ChatStore:
    def __init__(self, path: Path | None = None):
        self.path = path or (data_dir() / "chats.db")
        self._db = sqlite3.connect(self.path, check_same_thread=False)
        self._lock = threading.Lock()  # UI thread and the answer thread both write
        with self._lock:
            self._db.executescript(SCHEMA)

    def _q(self, sql: str, args: tuple = ()) -> list[tuple]:
        with self._lock:
            cur = self._db.execute(sql, args)
            rows = cur.fetchall()
            self._db.commit()
            return rows

    def _insert(self, sql: str, args: tuple) -> int:
        with self._lock:
            cur = self._db.execute(sql, args)
            self._db.commit()
            return int(cur.lastrowid)

    # ---- chats ---------------------------------------------------------------
    def new_chat(self, title: str = "New chat") -> int:
        now = _now()
        return self._insert("INSERT INTO chats (title, created, updated) VALUES (?, ?, ?)", (title, now, now))

    def chats(self) -> list[Chat]:
        return [Chat(*r) for r in self._q("SELECT id, title, updated FROM chats ORDER BY updated DESC, id DESC")]

    def chat(self, chat_id: int) -> Chat | None:
        rows = self._q("SELECT id, title, updated FROM chats WHERE id = ?", (chat_id,))
        return Chat(*rows[0]) if rows else None

    def rename(self, chat_id: int, title: str) -> None:
        self._q("UPDATE chats SET title = ? WHERE id = ?", (title.strip()[:80] or "New chat", chat_id))

    def delete_chat(self, chat_id: int) -> None:
        self._q("DELETE FROM chats WHERE id = ?", (chat_id,))

    # ---- messages -------------------------------------------------------------
    def add_message(self, chat_id: int, role: str, content: str, tokens: int = 0, tps: float = 0.0) -> int:
        now = _now()
        mid = self._insert(
            "INSERT INTO messages (chat_id, role, content, created, tokens, tps) VALUES (?, ?, ?, ?, ?, ?)",
            (chat_id, role, content, now, tokens, tps),
        )
        self._q("UPDATE chats SET updated = ? WHERE id = ?", (now, chat_id))
        # Name the chat after its first question, like a subject line.
        chat = self.chat(chat_id)
        if role == "user" and chat and chat.title == "New chat":
            first_line = " ".join(content.split())
            self.rename(chat_id, first_line[:48] + ("…" if len(first_line) > 48 else ""))
        return mid

    def messages(self, chat_id: int) -> list[Message]:
        return [Message(*r) for r in self._q(
            "SELECT id, role, content, tokens, tps FROM messages WHERE chat_id = ? ORDER BY id", (chat_id,))]

    def delete_message(self, message_id: int) -> None:
        self._q("DELETE FROM messages WHERE id = ?", (message_id,))

    # ---- long-term memory -----------------------------------------------------
    def add_memory(self, text: str, chat_id: int | None = None) -> bool:
        """Keep a fact about the user. Duplicates (ignoring case) are skipped."""
        text = " ".join(text.split()).strip(" .-•")
        if not text or len(text) > 200:
            return False
        existing = {m.text.lower() for m in self.memories()}
        if text.lower() in existing:
            return False
        self._insert("INSERT INTO memories (text, created, chat_id) VALUES (?, ?, ?)", (text, _now(), chat_id))
        # Oldest go first once the list is full, so the system prompt stays small.
        self._q("DELETE FROM memories WHERE id NOT IN (SELECT id FROM memories ORDER BY id DESC LIMIT ?)",
                (MAX_MEMORIES,))
        return True

    def memories(self) -> list[Memory]:
        return [Memory(*r) for r in self._q("SELECT id, text FROM memories ORDER BY id")]

    def delete_memory(self, memory_id: int) -> None:
        self._q("DELETE FROM memories WHERE id = ?", (memory_id,))

    def clear_memories(self) -> None:
        self._q("DELETE FROM memories")

    # ---- documents ------------------------------------------------------------
    def add_document(self, chat_id: int, name: str, pages: int, chunks: list[tuple[int, str]]) -> int:
        chars = sum(len(t) for _, t in chunks)
        doc_id = self._insert(
            "INSERT INTO documents (chat_id, name, pages, chars, created) VALUES (?, ?, ?, ?, ?)",
            (chat_id, name, pages, chars, _now()),
        )
        with self._lock:
            self._db.executemany("INSERT INTO chunks (doc_id, idx, page, text) VALUES (?, ?, ?, ?)",
                                 [(doc_id, i, page, text) for i, (page, text) in enumerate(chunks)])
            self._db.commit()
        self._q("UPDATE chats SET updated = ? WHERE id = ?", (_now(), chat_id))
        return doc_id

    def documents(self, chat_id: int) -> list[Document]:
        return [Document(*r) for r in self._q(
            "SELECT id, name, pages, chars FROM documents WHERE chat_id = ? ORDER BY id", (chat_id,))]

    def chunks(self, chat_id: int) -> list[Chunk]:
        return [Chunk(*r) for r in self._q(
            "SELECT d.name, c.page, c.text FROM chunks c JOIN documents d ON d.id = c.doc_id "
            "WHERE d.chat_id = ? ORDER BY d.id, c.idx", (chat_id,))]

    def delete_document(self, doc_id: int) -> None:
        self._q("DELETE FROM documents WHERE id = ?", (doc_id,))

    def close(self) -> None:
        with self._lock:
            self._db.close()
