"""Read PDFs locally and find the parts that answer a question.

Text comes out page by page (pypdf, pure Python), is cut into overlapping
chunks that remember their page, and is ranked with a small BM25 so the model
only sees the relevant pages. Whole-document summaries go through
``summary_sections`` instead (see service.py: map, then reduce).
"""

from __future__ import annotations

import io
import math
import re
from collections import Counter

CHUNK_CHARS = 1400
OVERLAP_CHARS = 150
SECTION_CHARS = 9000  # one "map" step of a whole-document summary (~2.5k tokens)

_WORD = re.compile(r"[\w$%.-]+", re.UNICODE)
_STOP = set("""a an the and or of to in on for with is are was were be by as at it this that from
into about what which how why when who""".split())
_SUMMARY = re.compile(r"\b(summar|tl;?dr|overview|key points|main points|gist|recap)", re.I)


SCAN_PAGES = 6  # a scan is read page by page with the vision model, about 20 s each
SCAN_WIDTH = 1300  # pixels: enough for body text, small enough to stay quick


class ScannedPdf(ValueError):
    """The PDF has no text layer: its pages are pictures."""


def render_pages(data: bytes, limit: int = SCAN_PAGES, width: int = SCAN_WIDTH) -> tuple[list[bytes], int]:
    """The first ``limit`` pages as PNG pictures, and how many pages the PDF has."""
    import pypdfium2

    try:
        doc = pypdfium2.PdfDocument(data)
        total = len(doc)
        pictures = []
        for index in range(min(total, limit)):
            page = doc[index]
            image = page.render(scale=width / max(page.get_width(), 1)).to_pil().convert("RGB")
            buf = io.BytesIO()
            image.save(buf, "PNG")
            pictures.append(buf.getvalue())
        doc.close()
    except Exception as exc:
        raise ValueError(f"Could not open the pages of this PDF ({exc.__class__.__name__})") from exc
    return pictures, total


def extract_pages(data: bytes) -> list[str]:
    """Plain text of every page. Raises ScannedPdf for image-only PDFs, ValueError for unreadable ones."""
    from pypdf import PdfReader

    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            reader.decrypt("")  # many "protected" PDFs open with an empty password
        pages = [(p.extract_text() or "") for p in reader.pages]
    except Exception as exc:
        raise ValueError(f"Could not read this PDF ({exc.__class__.__name__})") from exc
    pages = [" ".join(t.split()) for t in pages]
    if not any(pages):
        raise ScannedPdf("This PDF is scanned pictures with no text in it. Drop it onto the maxio core "
                         "and it is read with the vision model")
    return pages


def chunk_pages(pages: list[str], size: int = CHUNK_CHARS, overlap: int = OVERLAP_CHARS) -> list[tuple[int, str]]:
    """[(page number from 1, text)], cut at word boundaries, never across pages."""
    out: list[tuple[int, str]] = []
    for number, text in enumerate(pages, start=1):
        start = 0
        while start < len(text):
            end = min(len(text), start + size)
            if end < len(text):
                space = text.rfind(" ", start + size // 2, end)
                end = space if space > 0 else end
            piece = text[start:end].strip()
            if piece:
                out.append((number, piece))
            if end >= len(text):
                break
            start = max(end - overlap, start + 1)
    return out


def _terms(text: str) -> list[str]:
    return [w for w in (m.lower().strip(".-") for m in _WORD.findall(text)) if len(w) > 1 and w not in _STOP]


def rank(chunks: list[str], question: str, k: int = 6) -> list[int]:
    """Indexes of the k chunks that best match the question (BM25), best first.
    Falls back to the opening chunks when nothing matches (e.g. "what is this about?")."""
    q = set(_terms(question))
    docs = [Counter(_terms(c)) for c in chunks]
    if not chunks:
        return []
    avg = sum(sum(d.values()) for d in docs) / len(docs) or 1
    df = Counter(t for d in docs for t in set(d) if t in q)
    n = len(docs)
    scores = []
    for i, d in enumerate(docs):
        length = sum(d.values()) or 1
        s = 0.0
        for t in q:
            if d[t]:
                idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
                s += idf * d[t] * 2.2 / (d[t] + 1.2 * (0.25 + 0.75 * length / avg))
        scores.append(s)
    order = sorted(range(n), key=lambda i: (-scores[i], i))
    if scores[order[0]] <= 0:
        return list(range(min(k, n)))
    return [i for i in order[:k] if scores[i] > 0]


def is_summary_request(question: str) -> bool:
    return bool(_SUMMARY.search(question))


def summary_sections(chunks: list[tuple[int, str]], size: int = SECTION_CHARS) -> list[tuple[int, int, str]]:
    """Group chunks into sections for the map step: [(first page, last page, text)]."""
    sections, buf, first, last = [], [], None, None
    used = 0
    for page, text in chunks:
        if buf and used + len(text) > size:
            sections.append((first, last, "\n".join(buf)))
            buf, used, first = [], 0, None
        buf.append(text)
        used += len(text)
        first = page if first is None else first
        last = page
    if buf:
        sections.append((first, last, "\n".join(buf)))
    return sections
