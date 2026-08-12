"""KB storage + search with graceful degradation:

Postgres + query embedding  -> pgvector cosine distance
Postgres, no embedding      -> tsvector FTS ('simple' config — Hinglish-safe)
SQLite (tests / keyless dev)-> tokenized in-Python scoring over the tenant's
                               chunks (tenant KBs are ~30 rows; a scan is fine)
"""

from __future__ import annotations

import re

from sqlalchemy import delete, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from voiceagents.db.models import KbChunk

# function words that carry no lexical signal in menu/FAQ queries (en + hinglish)
_STOPWORDS = {
    "a",
    "an",
    "the",
    "is",
    "are",
    "of",
    "for",
    "in",
    "on",
    "at",
    "to",
    "do",
    "you",
    "your",
    "me",
    "my",
    "we",
    "what",
    "which",
    "how",
    "much",
    "many",
    "there",
    "have",
    "ka",
    "ki",
    "ke",
    "ko",
    "se",
    "hai",
    "hain",
    "kya",
    "kitna",
    "kitne",
    "kitni",
    "aap",
    "aapke",
    "apke",
    "mein",
    "wala",
    "wali",
    "milega",
    "milta",
    "chahiye",
}

_VECTOR_SQL = text(
    """
    SELECT id, source, title, chunk, meta,
           1 - (embedding <=> CAST(:emb AS vector)) AS score
    FROM kb_chunks
    WHERE client_id = CAST(:cid AS uuid) AND embedding IS NOT NULL
    ORDER BY embedding <=> CAST(:emb AS vector)
    LIMIT :k
    """
)

_FTS_SQL = text(
    """
    SELECT id, source, title, chunk, meta,
           ts_rank(fts, websearch_to_tsquery('simple', :q)) AS score
    FROM kb_chunks
    WHERE client_id = CAST(:cid AS uuid)
      AND fts @@ websearch_to_tsquery('simple', :q)
    ORDER BY score DESC
    LIMIT :k
    """
)


def _tokens(query: str) -> list[str]:
    return [
        t
        for t in re.findall(r"\w+", query.lower(), flags=re.UNICODE)
        if len(t) >= 2 and t not in _STOPWORDS
    ]


def _lexical_score(tokens: list[str], query: str, title: str, chunk: str) -> float:
    title_l, chunk_l = title.lower(), chunk.lower()
    score = 0.0
    for t in tokens:
        score += 2.0 * title_l.count(t) + chunk_l.count(t)
    q = query.strip().lower()
    if len(q) >= 4 and q in chunk_l:
        score += 3.0
    return score


async def search(
    session: AsyncSession,
    client_id: str,
    query: str,
    query_embedding: list[float] | None = None,
    k: int = 3,
) -> list[dict]:
    dialect = session.get_bind().dialect.name

    if dialect == "postgresql":
        if query_embedding is not None:
            emb = "[" + ",".join(f"{x:g}" for x in query_embedding) + "]"
            rows = (
                await session.execute(_VECTOR_SQL, {"emb": emb, "cid": client_id, "k": k})
            ).mappings()
        else:
            rows = (
                await session.execute(_FTS_SQL, {"q": query, "cid": client_id, "k": k})
            ).mappings()
        return [dict(r) for r in rows]

    # SQLite: scan + score in Python
    chunks = (
        (await session.execute(select(KbChunk).where(KbChunk.client_id == client_id)))
        .scalars()
        .all()
    )
    tokens = _tokens(query)
    if not tokens:
        return []
    scored = []
    for c in chunks:
        s = _lexical_score(tokens, query, c.title or "", c.chunk)
        if s > 0:
            scored.append(
                {
                    "id": c.id,
                    "source": c.source,
                    "title": c.title,
                    "chunk": c.chunk,
                    "meta": c.meta,
                    "score": s,
                }
            )
    scored.sort(key=lambda r: r["score"], reverse=True)
    return scored[:k]


async def sync_chunks(
    session: AsyncSession, client_id: str, source: str, items: list[dict]
) -> tuple[int, int]:
    """Idempotent upsert keyed on (client_id, content_hash) within one source.

    items: dicts with title, chunk, content_hash and optional meta, embedding.
    Returns (inserted, deleted_stale).
    """
    existing = (
        await session.execute(
            select(KbChunk.id, KbChunk.content_hash).where(
                KbChunk.client_id == client_id, KbChunk.source == source
            )
        )
    ).all()
    new_hashes = {it["content_hash"] for it in items}
    stale_ids = [row_id for row_id, h in existing if h not in new_hashes]
    if stale_ids:
        await session.execute(delete(KbChunk).where(KbChunk.id.in_(stale_ids)))
    existing_hashes = {h for _, h in existing if h in new_hashes}
    inserted = 0
    for it in items:
        if it["content_hash"] in existing_hashes:
            continue
        session.add(
            KbChunk(
                client_id=client_id,
                source=source,
                title=it.get("title"),
                chunk=it["chunk"],
                content_hash=it["content_hash"],
                meta=it.get("meta"),
                embedding=it.get("embedding"),
            )
        )
        inserted += 1
    return inserted, len(stale_ids)


async def count_for_client(session: AsyncSession, client_id: str) -> int:
    q = select(KbChunk.id).where(KbChunk.client_id == client_id)
    return len((await session.execute(q)).all())
