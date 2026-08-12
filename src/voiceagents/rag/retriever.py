"""Query-time retrieval with per-query degradation: a Gemini outage must never
kill menu Q&A — embedding errors fall back to lexical search for that query.
"""

from __future__ import annotations

import logging

from voiceagents.db import Database
from voiceagents.db.repositories import kb
from voiceagents.rag.embeddings import EmbeddingsProvider

log = logging.getLogger(__name__)


class Retriever:
    def __init__(self, db: Database, embeddings: EmbeddingsProvider | None) -> None:
        self._db = db
        self._embeddings = embeddings

    async def search(self, client_id: str, query: str, k: int = 3) -> list[dict]:
        query_embedding: list[float] | None = None
        if self._embeddings is not None and self._db.dialect == "postgresql":
            try:
                query_embedding = (await self._embeddings.embed([query], task="query"))[0]
            except Exception:
                log.warning("query embedding failed — falling back to lexical", exc_info=True)
        async with self._db.session() as s:
            return await kb.search(s, client_id, query, query_embedding=query_embedding, k=k)


def format_results(results: list[dict]) -> str:
    """LLM-facing rendering of top-k chunks."""
    if not results:
        return "NO_RESULTS"
    lines = []
    for i, r in enumerate(results, 1):
        title = r.get("title") or ""
        prefix = f"{i}. {title}: " if title else f"{i}. "
        lines.append(prefix + " ".join(r["chunk"].split()))
    return "\n".join(lines)
