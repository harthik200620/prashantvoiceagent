"""Embeddings behind a tiny protocol. Keyless => None => lexical retrieval.

Gemini text-embedding-004 @ 768 dims matches kb_chunks vector(768) — keep
EMBEDDING_DIM and the migration in lock-step if you ever change models.
"""

from __future__ import annotations

import hashlib
import logging
import random
from typing import Literal, Protocol

from voiceagents.config import Settings, get_settings

log = logging.getLogger(__name__)

TaskType = Literal["document", "query"]


class EmbeddingsProvider(Protocol):
    name: str
    dim: int

    async def embed(
        self, texts: list[str], *, task: TaskType = "document"
    ) -> list[list[float]]: ...


class GeminiEmbeddings:
    """google-genai SDK (the LiveKit google plugin has no embeddings module)."""

    def __init__(self, api_key: str, model: str = "text-embedding-004", dim: int = 768) -> None:
        from google import genai

        self._client = genai.Client(api_key=api_key)
        self.name = f"google/{model}"
        self.model = model
        self.dim = dim

    async def embed(self, texts: list[str], *, task: TaskType = "document") -> list[list[float]]:
        from google.genai import types

        task_type = "RETRIEVAL_DOCUMENT" if task == "document" else "RETRIEVAL_QUERY"
        out: list[list[float]] = []
        for i in range(0, len(texts), 32):
            batch = texts[i : i + 32]
            resp = await self._client.aio.models.embed_content(
                model=self.model,
                contents=batch,
                config=types.EmbedContentConfig(
                    task_type=task_type, output_dimensionality=self.dim
                ),
            )
            out.extend([list(e.values) for e in resp.embeddings])
        return out


class FakeEmbeddings:
    """Deterministic hash-seeded vectors — for exercising the pgvector path in CI."""

    def __init__(self, dim: int = 768) -> None:
        self.name = "fake/deterministic"
        self.dim = dim

    async def embed(self, texts: list[str], *, task: TaskType = "document") -> list[list[float]]:
        vectors = []
        for text in texts:
            seed = int.from_bytes(hashlib.sha256(text.encode("utf-8")).digest()[:8], "big")
            rng = random.Random(seed)
            vectors.append([rng.uniform(-1, 1) for _ in range(self.dim)])
        return vectors


def build_embeddings(settings: Settings | None = None) -> EmbeddingsProvider | None:
    """Gemini when a key exists, else None (lexical retrieval)."""
    settings = settings or get_settings()
    if settings.google_api_key:
        return GeminiEmbeddings(
            settings.google_api_key, model=settings.embedding_model, dim=settings.embedding_dim
        )
    log.info("no GOOGLE_API_KEY — KB retrieval will be lexical (FTS/LIKE)")
    return None
