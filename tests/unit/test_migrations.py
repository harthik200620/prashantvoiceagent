from __future__ import annotations

import aiosqlite

from tests.helpers import ROOT, load_migrate_module

EXPECTED_TABLES = {
    "clients",
    "agents",
    "calls",
    "transcripts",
    "leads",
    "bookings",
    "kb_chunks",
    "schema_migrations",
}


async def test_sqlite_migrations_apply_and_are_idempotent(tmp_path):
    mod = load_migrate_module()
    db_path = tmp_path / "m.db"
    url = f"sqlite+aiosqlite:///{db_path.as_posix()}"

    applied = await mod._migrate_sqlite(url, False)
    assert applied == 3
    assert await mod._migrate_sqlite(url, False) == 0  # idempotent

    async with aiosqlite.connect(db_path) as conn:
        rows = await conn.execute_fetchall("SELECT name FROM sqlite_master WHERE type='table'")
    names = {r[0] for r in rows}
    assert EXPECTED_TABLES <= names

    # embedding column from 0002 exists
    async with aiosqlite.connect(db_path) as conn:
        cols = await conn.execute_fetchall("PRAGMA table_info(kb_chunks)")
    assert "embedding" in {c[1] for c in cols}


def test_postgres_files_mirror_sqlite_files():
    pg = sorted(p.name for p in (ROOT / "db" / "migrations" / "postgres").glob("*.sql"))
    sq = sorted(p.name for p in (ROOT / "db" / "migrations" / "sqlite").glob("*.sql"))
    assert pg == sq
    assert len(pg) == 3


def test_postgres_files_contain_expected_features():
    pg_dir = ROOT / "db" / "migrations" / "postgres"
    text_0002 = (pg_dir / "0002_kb_vector_fts.sql").read_text(encoding="utf-8")
    assert "vector(768)" in text_0002
    assert "to_tsvector('simple'" in text_0002
    text_0003 = (pg_dir / "0003_indexes.sql").read_text(encoding="utf-8")
    assert "hnsw" in text_0003
    assert "gin" in text_0003
