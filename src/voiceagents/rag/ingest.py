"""Markdown → kb_chunks ingestion.

Chunking: heading-aware. Bullet lines shaped like a menu item
("- **Name** — ₹price — details") become one chunk each (title = item name,
meta carries price/veg/category). Remaining section prose accumulates into
~1400-char chunks. Upserts are idempotent via (client_id, content_hash).

CLI:
    uv run python -m voiceagents.rag.ingest --client-slug spice-route \
        --dir db/seeds/spice_route/kb [--url sqlite+aiosqlite:///./dev.db]
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import re
import sys
from pathlib import Path

from voiceagents.db import Database
from voiceagents.db.repositories import clients as clients_repo
from voiceagents.db.repositories import kb as kb_repo
from voiceagents.rag.embeddings import EmbeddingsProvider, build_embeddings

MAX_CHUNK_CHARS = 1400
ITEM_RE = re.compile(r"^[-*]\s+\*\*(?P<name>[^*]+)\*\*\s*[—-]\s*(?P<rest>.+)$")
PRICE_RE = re.compile(r"₹\s*([\d,]+)")
HEADING_RE = re.compile(r"^(#{1,3})\s+(.*)$")


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _item_meta(name: str, rest: str, section: str) -> dict:
    meta: dict = {"category": section.lower()} if section else {}
    m = PRICE_RE.search(rest)
    if m:
        meta["price_inr"] = int(m.group(1).replace(",", ""))
    low = rest.lower()
    if "non-veg" in low or "non veg" in low:
        meta["veg"] = False
    elif "veg" in low:
        meta["veg"] = True
    return meta


def chunk_markdown(text: str) -> list[dict]:
    """Returns [{title, chunk, meta, content_hash}]."""
    chunks: list[dict] = []
    section = ""
    buf: list[str] = []

    def flush_buf() -> None:
        nonlocal buf
        prose = " ".join(" ".join(buf).split())
        buf = []
        if not prose:
            return
        for start in range(0, len(prose), MAX_CHUNK_CHARS):
            piece = prose[start : start + MAX_CHUNK_CHARS]
            title = section or None
            chunks.append(
                {
                    "title": title,
                    "chunk": piece,
                    "meta": {"category": section.lower()} if section else None,
                    "content_hash": _hash(f"{title}|{piece}"),
                }
            )

    for raw_line in text.splitlines():
        line = raw_line.rstrip()
        h = HEADING_RE.match(line)
        if h:
            flush_buf()
            if len(h.group(1)) > 1:  # keep h2/h3 as the live section; ignore the doc h1
                section = h.group(2).strip()
            continue
        item = ITEM_RE.match(line.strip())
        if item:
            flush_buf()
            name = item.group("name").strip()
            rest = item.group("rest").strip()
            body = f"{name} — {rest}"
            if section:
                body += f" (category: {section})"
            chunks.append(
                {
                    "title": name,
                    "chunk": body,
                    "meta": _item_meta(name, rest, section),
                    "content_hash": _hash(f"{name}|{body}"),
                }
            )
            continue
        if line.strip():
            buf.append(line.strip())
        elif buf:
            buf.append(" ")
    flush_buf()
    return chunks


async def ingest_dir(
    db: Database,
    client_id: str,
    directory: Path,
    embeddings: EmbeddingsProvider | None = None,
) -> dict[str, tuple[int, int]]:
    """Ingest every .md file in `directory`. Returns {source: (inserted, deleted)}."""
    results: dict[str, tuple[int, int]] = {}
    for md in sorted(directory.glob("*.md")):
        items = chunk_markdown(md.read_text(encoding="utf-8"))
        if embeddings is not None and items:
            vectors = await embeddings.embed([c["chunk"] for c in items], task="document")
            for item, vec in zip(items, vectors, strict=True):
                item["embedding"] = vec
        source = f"kb/{md.name}"
        async with db.session() as s:
            results[source] = await kb_repo.sync_chunks(s, client_id, source, items)
    return results


async def _main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client-slug", required=True)
    parser.add_argument("--dir", required=True)
    parser.add_argument("--url", default=None)
    args = parser.parse_args()

    db = Database(args.url) if args.url else Database()
    try:
        async with db.session() as s:
            client = await clients_repo.get_by_slug(s, args.client_slug)
            if client is None:
                raise SystemExit(f"client not found: {args.client_slug} (run the seed first)")
            client_id = client.id
        embeddings = build_embeddings()
        if embeddings is None:
            print("no GOOGLE_API_KEY -> lexical-only mode (no embeddings stored)")
        results = await ingest_dir(db, client_id, Path(args.dir), embeddings)
        for source, (inserted, deleted) in results.items():
            print(f"{source}: +{inserted} / -{deleted}")
    finally:
        await db.dispose()


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(_main())
