"""Fit a conversation into the model's context window.

The window (8192 tokens) holds: the system prompt with long-term memory, any
document excerpts, as much recent conversation as fits, the new question, and
room left for the answer. Older turns drop off first; they stay in the chat
history on disk, the model just stops seeing them.
"""

from __future__ import annotations

from .chats import Chunk, Message

ANSWER_RESERVE = 1200
DOC_BUDGET = 3200


def est_tokens(text: str) -> int:
    """Rough count (~3.2 characters per token across languages and numbers).
    Errs high so we never overflow the window."""
    return len(text) // 3 + 4


def doc_block(chunks: list[Chunk], budget: int = DOC_BUDGET) -> str:
    """Excerpts labelled with document and page, best first, within ``budget`` tokens."""
    parts, used = [], 0
    for c in chunks:
        piece = f"[{c.doc_name}, page {c.page}]\n{c.text}"
        cost = est_tokens(piece)
        if used + cost > budget:
            break
        parts.append(piece)
        used += cost
    if not parts:
        return ""
    return ("\n\nExcerpts from the user's documents. Answer from them when the question is about the "
            "documents, cite pages like (p. 4), and say so if the excerpts don't contain the answer:\n\n"
            + "\n\n".join(parts))


def build_messages(system: str, history: list[Message], question: str, context_tokens: int) -> list[dict]:
    """System + the newest history that fits + the question."""
    budget = context_tokens - ANSWER_RESERVE - est_tokens(system) - est_tokens(question)
    kept: list[dict] = []
    for m in reversed(history):
        cost = est_tokens(m.content) + 4
        if cost > budget:
            break
        kept.append({"role": m.role, "content": m.content})
        budget -= cost
    kept.reverse()
    return [{"role": "system", "content": system}, *kept, {"role": "user", "content": question}]
