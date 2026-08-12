#!/usr/bin/env python3
"""Postgres + pgvector end-to-end smoke: migrate → seed → vector + FTS search.

Used by CI against a pgvector service container, and equally handy to verify a
fresh Supabase project by hand:

    uv run python scripts/ci/pg_smoke.py --url "postgresql+asyncpg://...:5432/postgres"
"""

from __future__ import annotations

import argparse
import asyncio
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="postgresql+asyncpg:// URL")
    args = parser.parse_args()

    migrate = _load(ROOT / "db" / "migrate.py", "db_migrate")
    seed = _load(ROOT / "db" / "seeds" / "seed.py", "db_seed")

    print("== migrate ==")
    await migrate._migrate_postgres(args.url, False)

    print("== seed (lexical) ==")
    result = await seed.run(args.url)
    assert result["kb_chunks"] >= 25, result

    from voiceagents.db import Database
    from voiceagents.db.repositories import kb
    from voiceagents.rag.embeddings import FakeEmbeddings

    db = Database(args.url)
    try:
        fake = FakeEmbeddings(dim=768)

        print("== FTS path (no embeddings stored yet) ==")
        async with db.session() as s:
            fts = await kb.search(s, result["client_id"], "butter chicken price")
        assert fts and "Butter Chicken" in (fts[0]["title"] or ""), fts[:1]
        print(f"   FTS top hit: {fts[0]['title']}")

        print("== vector path (backfill fake embeddings, then cosine search) ==")
        from sqlalchemy import select

        from voiceagents.db.models import KbChunk

        async with db.session() as s:
            chunks = (
                (await s.execute(select(KbChunk).where(KbChunk.client_id == result["client_id"])))
                .scalars()
                .all()
            )
            vectors = await fake.embed([c.chunk for c in chunks])
            for chunk, vec in zip(chunks, vectors, strict=True):
                chunk.embedding = vec

        async with db.session() as s:
            target = next(c for c in chunks if "Paneer Tikka" in (c.title or ""))
            qvec = (await fake.embed([target.chunk]))[0]  # same text → same vector → top hit
            hits = await kb.search(s, result["client_id"], "paneer", query_embedding=qvec)
        assert hits and hits[0]["title"] == "Paneer Tikka", hits[:1]
        print(f"   vector top hit: {hits[0]['title']} (score {hits[0]['score']:.3f})")
    finally:
        await db.dispose()

    print("PG SMOKE: ALL GREEN")


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main())
