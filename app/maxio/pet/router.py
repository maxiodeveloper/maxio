"""One input for everything: work out what a typed or spoken sentence is for.

Three steps, cheapest first. A /command says it outright. Some sentences are unmistakable
("read this chart", "draw a fox") and are matched here. Anything else that merely smells of
a feature is shown to the local AI, which answers with one word; plain questions skip that
step, so ordinary chat never waits for it. Files, pictures, wallet addresses and things to
sign are recognised by what they are (see apps.py), not by this module.
"""

from __future__ import annotations

import re
from typing import Callable

KINDS = ("chat", "chart", "image", "brief", "score", "pdf", "transcribe", "guard", "upscale")
# (command, what follows it, what it does): shown by /help and while typing "/"
COMMANDS = (
    ("/image", "a few words", "paint a picture"),
    ("/chart", "optional question", "read the chart that is on your screen"),
    ("/pdf", "", "choose a PDF to read"),
    ("/transcribe", "", "choose a recording to turn into text"),
    ("/upscale", "", "choose a video or picture to make sharper and larger"),
    ("/brief", "", "the morning news brief"),
    ("/score", "", "measure this PC"),
    ("/guard", "", "wallet approvals and checks before you sign"),
    ("/points", "", "your Maxio Points and how to earn them"),
    ("/update", "", "look for a new version"),
    ("/help", "", "this list"),
)
ALIASES = {"/img": "/image", "/draw": "/image", "/paint": "/image", "/news": "/brief", "/desk": "/brief",
           "/wallet": "/guard", "/check": "/guard", "/audio": "/transcribe", "/studio": "/transcribe",
           "/bench": "/score", "/enhance": "/upscale", "/sharpen": "/upscale", "/?": "/help", "/": "/help", "/commands": "/help"}
NAMES = {c[0] for c in COMMANDS}

_CHART = re.compile(r"^(?:please\s+|can you\s+|could you\s+)?(?:read|analy[sz]e|explain|check|look at)\b.{0,30}"
                    r"\b(?:this|the|my)\b.{0,20}\bchart\b", re.I)
_DRAW = re.compile(r"^(?:please\s+|can you\s+|could you\s+)?(?:draw|paint)\s+(?:me\s+)?(.{3,})$", re.I)
_MAKE = re.compile(r"^(?:please\s+|can you\s+|could you\s+)?(?:generate|create|make|give me)\s+(?:me\s+)?(?:an?\s+)?"
                   r"(?:picture|image|drawing|painting|photo|illustration|wallpaper)\s+(?:of\s+|with\s+|showing\s+)?(.{3,})$",
                   re.I)
_UPSCALE = re.compile(r"\b(?:upscal\w*|enhance|sharpen|sharper|higher resolution|4k)\b", re.I)
# Words that make a sentence worth a second look by the AI. Without one of them it is chat.
_HINTS = re.compile(r"\b(chart|candles?|price action|picture|image|photo|drawing|painting|illustration|wallpaper|"
                    r"logo|meme|brief|news|headlines|benchmark|pc score|score|pdf|document|transcri\w+|recording|"
                    r"wallet|approvals?|allowances?|revoke|drainer|upscal\w*|enhance|sharpen|resolution|this pc|my pc|my computer|my rig)\b", re.I)

PROMPT = """A user typed one message into a desktop assistant. Decide whether they are asking the assistant to DO
one of these jobs right now, or just talking. Reply with one word.

chart: do it now: read or analyse the price chart that is on their screen
image: do it now: draw or generate a new picture
brief: do it now: show the morning news brief for their coins
score: do it now: measure or benchmark this computer
pdf: do it now: open or summarise a PDF file of theirs
transcribe: do it now: turn a recording of theirs into text
guard: do it now: check their crypto wallet for risky approvals
upscale: do it now: make a video or picture of theirs sharper or larger
chat: everything else. A question that asks what something is, how it works, why, or whether they should,
is chat even when it mentions charts, pictures, news, PDFs or wallets.

Examples:
"what is a head and shoulders pattern?" -> chat
"what is this chart telling me" -> chart
"how do pdf files work" -> chat
"summarise my pdf" -> pdf
"what makes a good logo?" -> chat
"a logo for my coffee shop, please" -> image
"are token approvals dangerous?" -> chat
"check my wallet" -> guard
"how is a benchmark score calculated" -> chat
"how fast is this pc" -> score

Message: "{text}"
One word:"""


def command(text: str) -> tuple[str, str] | None:
    """("/image", "a red fox") for a /command, ("?", "/xyz") for an unknown one, None for ordinary text."""
    t = text.strip()
    if not t.startswith("/"):
        return None
    head, _, rest = t.partition(" ")
    name = ALIASES.get(head.lower(), head.lower())
    return (name, rest.strip()) if name in NAMES else ("?", head)


def obvious(text: str) -> tuple[str, str] | None:
    """(kind, words to use) when the sentence can only mean one thing."""
    t = text.strip().rstrip(".!?").strip()
    if _CHART.search(t):
        return "chart", ""
    if re.match(r"^(?:please\s+)?(?:upscale|enhance|sharpen)\b", t, re.I):
        return "upscale", ""
    for pattern in (_MAKE, _DRAW):
        m = pattern.match(t)
        if m and len(m.group(1).split()) >= 2:
            return "image", m.group(1).strip()
    return None


def wants_upscale(text: str) -> bool:
    """Words typed next to a dropped video or picture that ask for it to be upscaled."""
    return bool(_UPSCALE.search(text or ""))


def worth_asking(text: str) -> bool:
    """Does the sentence mention anything a feature handles? Long texts are for the chat anyway."""
    return len(text) <= 300 and bool(_HINTS.search(text))


def read_verdict(answer: str) -> str:
    """The first word the model gave, if it is one of the kinds; otherwise chat."""
    word = re.sub(r"[^a-z]", " ", (answer or "").lower()).split()
    return word[0] if word and word[0] in KINDS else "chat"


# The AI errs towards doing things. Two plain checks keep a chat from turning into an action:
# the sentence must name the thing, and a general question (no "this" or "my" in it) stays a question.
_NEEDS = {
    "chart": r"chart|candle|price action",
    "image": r"picture|image|photo|drawing|painting|illustration|wallpaper|logo|meme|icon|sketch|draw|paint",
    "brief": r"news|brief|headlines|market|coins?",
    "score": r"benchmark|score|fast|speed|pc|computer|rig",
    "pdf": r"pdf|document",
    "transcribe": r"transcri|recording|audio|meeting|podcast|space",
    "guard": r"wallet|approval|allowance|revoke|drainer",
    "upscale": r"upscal|enhance|sharpen|sharper|resolution|4k",
}
_GENERAL = re.compile(r"^(?:what (?:is|are|makes|does|do)|how (?:do|does|is|are|can)|why|should|which|who|when|"
                      r"explain|define|is it|are)\b", re.I)
_MINE = re.compile(r"\b(?:this|my|our|that|these)\b", re.I)


def confirmed(kind: str, text: str) -> bool:
    """Is the action the AI picked really asked for?"""
    if kind == "chat":
        return True
    if not re.search(r"\b(?:" + _NEEDS[kind] + ")", text, re.I):
        return False
    return not (_GENERAL.match(text.strip()) and not _MINE.search(text))


def route(text: str, ask_model: Callable[[str], str | None] | None = None) -> tuple[str, str]:
    """(kind, words to use) for ordinary text. ``ask_model`` gets the sorting prompt and returns the
    answer of the AI, or None when the AI is not available right now (then it is chat)."""
    sure = obvious(text)
    if sure:
        return sure
    if ask_model is None or not worth_asking(text):
        return "chat", text
    answer = ask_model(PROMPT.format(text=text.strip()[:300]))
    kind = read_verdict(answer or "")
    if not confirmed(kind, text):
        kind = "chat"
    return kind, ("" if kind == "chart" else text.strip())


def help_text() -> str:
    lines = [f"- **{name}**{' ' + arg if arg else ''}: {what}" for name, arg, what in COMMANDS]
    return ("There is one input. Use it for everything:\n\n"
            "- Ask a question and the AI on this PC answers.\n"
            "- Say what you want in your own words: read this chart, draw a fox in the snow, make my brief.\n"
            "- Drop a file onto me: a PDF is read, a recording is transcribed, a picture is described or read as a chart. "
            "Type upscale first and a dropped video or picture is made sharper instead.\n"
            "- Paste a screenshot with Ctrl + V.\n"
            "- Paste a wallet address, or what a wallet asks you to sign, and On-chain guard checks it.\n"
            "- Press F2 and speak.\n\n"
            "Or be exact with a command:\n\n" + "\n".join(lines))
