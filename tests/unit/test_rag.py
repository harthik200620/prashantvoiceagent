from __future__ import annotations

from pathlib import Path

from tests.helpers import ROOT
from voiceagents.rag import FakeEmbeddings, Retriever, format_results
from voiceagents.rag.ingest import chunk_markdown, ingest_dir

KB_DIR = ROOT / "db" / "seeds" / "spice_route" / "kb"

SAMPLE = """# Menu

## Starters
- **Paneer Tikka** — ₹320 — veg, medium spice. Char-grilled cottage cheese.
- **Chicken 65** — ₹340 — non-veg, spicy. Crispy fried chicken.

## Timings
Open daily 12 to 11. Monday closed.
"""


def test_chunk_markdown_items_and_prose():
    chunks = chunk_markdown(SAMPLE)
    by_title = {c["title"]: c for c in chunks}
    assert by_title["Paneer Tikka"]["meta"] == {
        "category": "starters",
        "price_inr": 320,
        "veg": True,
    }
    assert by_title["Chicken 65"]["meta"]["veg"] is False
    assert "Timings" in by_title
    assert "Monday closed" in by_title["Timings"]["chunk"]
    # hashes are stable across runs
    assert [c["content_hash"] for c in chunk_markdown(SAMPLE)] == [
        c["content_hash"] for c in chunks
    ]


def test_real_kb_files_yield_enough_chunks():
    total = sum(len(chunk_markdown(p.read_text(encoding="utf-8"))) for p in KB_DIR.glob("*.md"))
    assert total >= 25


async def test_ingest_dir_idempotent(db, tenant):
    client_id, _ = tenant
    first = await ingest_dir(db, client_id, KB_DIR)
    assert sum(ins for ins, _ in first.values()) >= 25
    second = await ingest_dir(db, client_id, KB_DIR)
    assert all((ins, dele) == (0, 0) for ins, dele in second.values())


class _ExplodingEmbeddings:
    name = "boom"
    dim = 768

    async def embed(self, texts, *, task="document"):
        raise RuntimeError("embeddings down")


async def test_retriever_lexical_path_tolerates_embedding_provider(db, tenant):
    client_id, _ = tenant
    await ingest_dir(db, client_id, KB_DIR)
    retriever = Retriever(db, _ExplodingEmbeddings())  # sqlite → embed never called
    results = await retriever.search(client_id, "butter chicken price")
    assert results and results[0]["title"] == "Butter Chicken"
    rendered = format_results(results)
    assert rendered.startswith("1. Butter Chicken")
    assert format_results([]) == "NO_RESULTS"


async def test_fake_embeddings_deterministic():
    fake = FakeEmbeddings(dim=8)
    a1, b1 = await fake.embed(["alpha", "beta"])
    a2, _ = await fake.embed(["alpha", "gamma"])
    assert a1 == a2
    assert a1 != b1
    assert len(a1) == 8


def _kb_paths_exist():
    assert KB_DIR.exists(), f"missing {KB_DIR}"


def test_kb_dir_exists():
    _kb_paths_exist()
    assert len(list(KB_DIR.glob("*.md"))) == 3
    assert (Path(KB_DIR.parent) / "tenant.yaml").exists()
