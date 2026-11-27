"""Long-term memory: durable facts about the user, carried into every chat.

After each question the local model gets one short extra request: list the
facts worth remembering from what the user just said. Only the user's own
words are used (never the assistant's answer, never document text), and the
user can see and delete every memory in the app.
"""

from __future__ import annotations

import json
import re

EXTRACT_PROMPT = """You maintain a short memory about the user of a private assistant.
From the user's message below, list durable facts about the USER that will still matter in
future conversations: their name, role, experience, which markets/coins/exchanges they trade,
their strategy, risk preferences, holdings they mention, goals, preferred language or style,
and anything they explicitly ask you to remember.

Do not include: questions, one-off requests, facts about the world, anything uncertain,
passwords, seed phrases, private keys or account numbers.

Write each fact as a short third-person sentence in English, e.g. "Trades BTC perpetuals on Binance".
Answer with a JSON array of strings only. If there is nothing worth remembering, answer [].

Already remembered (do not repeat):
{known}

User message:
\"\"\"{message}\"\"\""""

# Never store anything that looks like a secret, whatever the model says.
_SECRET = re.compile(r"(seed phrase|mnemonic|private key|password|passphrase|\b0x[0-9a-f]{40,}\b|"
                     r"\b([a-z]+ ){11,23}[a-z]+\b)", re.I)


def build_prompt(message: str, known: list[str]) -> str:
    known_text = "\n".join(f"- {k}" for k in known[-40:]) or "(nothing yet)"
    return EXTRACT_PROMPT.format(known=known_text, message=message[:2000])


def parse_facts(raw: str) -> list[str]:
    """Pull the JSON array out of the model's reply, tolerating extra text or code fences."""
    match = re.search(r"\[.*\]", raw, re.S)
    if not match:
        return []
    try:
        items = json.loads(match.group(0))
    except json.JSONDecodeError:
        return []
    facts = []
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, str):
            continue
        fact = " ".join(item.split()).strip(" .")
        if 3 <= len(fact) <= 160 and not _SECRET.search(fact):
            facts.append(fact)
    return facts[:5]


def worth_checking(message: str) -> bool:
    """Skip the extra model call for tiny messages like "thanks" or "ok"."""
    return len(message.split()) >= 4 or bool(re.search(r"\b(remember|my name|call me)\b", message, re.I))


def system_block(facts: list[str]) -> str:
    if not facts:
        return ""
    lines = "\n".join(f"- {f}" for f in facts)
    return ("\n\nWhat you remember about the user from earlier chats (use it when relevant, "
            f"don't recite it):\n{lines}")
