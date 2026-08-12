from __future__ import annotations

from voiceagents.db.repositories import kb

CHUNKS = [
    {
        "title": "Paneer Tikka",
        "chunk": "Paneer Tikka — ₹320 — starters, veg. Char-grilled cottage cheese with mint chutney.",
        "content_hash": "h1",
        "meta": {"price_inr": 320},
    },
    {
        "title": "Butter Chicken",
        "chunk": "Butter Chicken — ₹420 — mains, non-veg. Creamy tomato gravy, best with naan.",
        "content_hash": "h2",
        "meta": {"price_inr": 420},
    },
    {
        "title": "समय / Hours",
        "chunk": "Restaurant timing: 12 baje se 11 baje tak. सोमवार को बंद. Monday closed.",
        "content_hash": "h3",
        "meta": None,
    },
]


async def _seed_chunks(db, client_id):
    async with db.session() as s:
        inserted, deleted = await kb.sync_chunks(s, client_id, "kb/menu.md", CHUNKS)
    return inserted, deleted


async def test_sync_chunks_idempotent_and_prunes_stale(db, tenant):
    client_id, _ = tenant
    inserted, deleted = await _seed_chunks(db, client_id)
    assert (inserted, deleted) == (3, 0)
    inserted, deleted = await _seed_chunks(db, client_id)
    assert (inserted, deleted) == (0, 0)  # re-run is a no-op

    async with db.session() as s:
        inserted, deleted = await kb.sync_chunks(s, client_id, "kb/menu.md", CHUNKS[:2])
        assert (inserted, deleted) == (0, 1)  # stale chunk pruned
        assert await kb.count_for_client(s, client_id) == 2


async def test_lexical_search_ranks_relevant_chunk_first(db, tenant):
    client_id, _ = tenant
    await _seed_chunks(db, client_id)
    async with db.session() as s:
        results = await kb.search(s, client_id, "paneer tikka price kitne ka hai")
        assert results and results[0]["title"] == "Paneer Tikka"
        assert results[0]["meta"] == {"price_inr": 320}

        top1 = await kb.search(s, client_id, "chicken", k=1)
        assert len(top1) == 1 and top1[0]["title"] == "Butter Chicken"

        devanagari = await kb.search(s, client_id, "सोमवार बंद?")
        assert devanagari and devanagari[0]["title"] == "समय / Hours"

        assert await kb.search(s, client_id, "of the is") == []  # stopwords only
        assert await kb.search(s, client_id, "quantum physics") == []  # no match
