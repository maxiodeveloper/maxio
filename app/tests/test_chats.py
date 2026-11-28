import pytest

from maxio.ai import memory, pdf
from maxio.ai.chats import ChatStore, Chunk, Message
from maxio.ai.context import build_messages, doc_block, est_tokens


def make_pdf(pages: list[str]) -> bytes:
    """A minimal valid PDF with one line of Helvetica text per page."""
    objs = ["<< /Type /Catalog /Pages 2 0 R >>", None, "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    kids = []
    for text in pages:
        stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()
        objs.append(f"<< /Length {len(stream)} >>\nstream\n{stream.decode()}\nendstream")
        content_id = len(objs)
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                    f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content_id} 0 R >>")
        kids.append(f"{len(objs)} 0 R")
    objs[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>"
    out, offsets = b"%PDF-1.4\n", []
    for i, body in enumerate(objs, start=1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n{body}\nendobj\n".encode()
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += "".join(f"{o:010d} 00000 n \n" for o in offsets).encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()
    return out


@pytest.fixture
def store(tmp_path):
    s = ChatStore(tmp_path / "chats.db")
    yield s
    s.close()


def test_many_chats_titles_and_order(store):
    a = store.new_chat()
    b = store.new_chat()
    store.add_message(a, "user", "How do funding rates work on perpetual futures when the market is very bullish?")
    store.add_message(a, "assistant", "They go positive...")
    store.add_message(b, "user", "Short one")
    chats = store.chats()
    assert [c.id for c in chats] == [b, a]  # most recently active first
    assert store.chat(a).title.startswith("How do funding rates") and store.chat(a).title.endswith("…")
    assert store.chat(b).title == "Short one"
    assert [m.role for m in store.messages(a)] == ["user", "assistant"]
    store.delete_chat(a)
    assert store.messages(a) == [] and [c.id for c in store.chats()] == [b]


def test_memory_dedup_and_delete(store):
    assert store.add_memory("Trades BTC perpetuals on Binance")
    assert not store.add_memory("trades btc perpetuals on binance.")  # same fact
    assert not store.add_memory("")
    mems = store.memories()
    assert [m.text for m in mems] == ["Trades BTC perpetuals on Binance"]
    store.delete_memory(mems[0].id)
    assert store.memories() == []


def test_memories_survive_chat_deletion(store):
    c = store.new_chat()
    store.add_memory("Prefers short answers", c)
    store.delete_chat(c)
    assert [m.text for m in store.memories()] == ["Prefers short answers"]


def test_pdf_extract_chunk_and_store(store):
    data = make_pdf(["Bitcoin is a peer to peer electronic cash system", "Proof of work secures the chain"])
    pages = pdf.extract_pages(data)
    assert len(pages) == 2 and "peer to peer" in pages[0]
    chunks = pdf.chunk_pages(pages)
    assert [p for p, _ in chunks] == [1, 2]
    c = store.new_chat()
    store.add_document(c, "bitcoin.pdf", len(pages), chunks)
    assert store.documents(c)[0].pages == 2
    assert store.chunks(c)[1] == Chunk("bitcoin.pdf", 2, "Proof of work secures the chain")


def test_pdf_errors_are_readable():
    with pytest.raises(ValueError, match="Could not read"):
        pdf.extract_pages(b"not a pdf at all")
    with pytest.raises(pdf.ScannedPdf, match="no text"):
        pdf.extract_pages(make_pdf([""]))


def test_chunking_overlaps_and_stays_on_page():
    long_page = " ".join(f"word{i}" for i in range(1000))
    chunks = pdf.chunk_pages([long_page, "short"], size=500, overlap=50)
    assert all(len(t) <= 500 for _, t in chunks)
    assert chunks[-1] == (2, "short")
    first, second = chunks[0][1], chunks[1][1]
    assert first[-30:].split()[-1] in second  # overlap carries the boundary word


def test_rank_finds_the_right_page():
    texts = ["Tokenomics: total supply is 21 million coins.", "The team and roadmap.",
             "Mining difficulty adjusts every 2016 blocks."]
    assert pdf.rank(texts, "what is the total supply?", k=2)[0] == 0
    assert pdf.rank(texts, "how often does difficulty adjust", k=1) == [2]
    assert pdf.rank(texts, "zzz", k=2) == [0, 1]  # nothing matches: start of the document


def test_summary_detection_and_sections():
    assert pdf.is_summary_request("Summarize this whitepaper")
    assert pdf.is_summary_request("Give me the key points")
    assert not pdf.is_summary_request("what is the total supply?")
    secs = pdf.summary_sections([(1, "a" * 6000), (2, "b" * 6000), (3, "c" * 100)], size=9000)
    assert [(a, b) for a, b, _ in secs] == [(1, 1), (2, 3)]


def test_memory_parsing_is_strict():
    assert memory.parse_facts('Sure!\n```json\n["Trades ETH", "Uses Bybit"]\n```') == ["Trades ETH", "Uses Bybit"]
    assert memory.parse_facts("[]") == [] and memory.parse_facts("no json") == []
    leaky = '["My seed phrase is apple banana", "Password is hunter2", "Lives in Berlin"]'
    assert memory.parse_facts(leaky) == ["Lives in Berlin"]
    assert not memory.worth_checking("thanks")
    assert memory.worth_checking("remember this")
    assert memory.system_block([]) == "" and "Trades ETH" in memory.system_block(["Trades ETH"])


def test_context_keeps_newest_history_within_window():
    history = [Message(i, "user" if i % 2 else "assistant", "x" * 3000) for i in range(20)]
    msgs = build_messages("system", history, "latest question", context_tokens=8192)
    assert msgs[0]["role"] == "system" and msgs[-1] == {"role": "user", "content": "latest question"}
    kept = msgs[1:-1]
    assert 0 < len(kept) < 20
    assert sum(est_tokens(m["content"]) for m in msgs) < 8192 - 1000  # room left to answer
    # The newest turns are the ones kept.
    assert kept[-1]["content"] == history[-1].content


def test_doc_block_respects_budget_and_cites_pages():
    chunks = [Chunk("wp.pdf", i, "y" * 1500) for i in range(1, 20)]
    block = doc_block(chunks, budget=2000)
    assert "[wp.pdf, page 1]" in block and "[wp.pdf, page 19]" not in block
    assert est_tokens(block) < 2300
    assert doc_block([]) == ""
