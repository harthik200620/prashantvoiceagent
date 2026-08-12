#!/usr/bin/env python3
"""Plain-SQL migration runner for Postgres (asyncpg) and SQLite (aiosqlite).

Files live in db/migrations/<dialect>/NNNN_name.sql and are applied in name order.
Applied versions are tracked in schema_migrations. Postgres migrations run inside
a transaction; SQLite scripts are wrapped in BEGIN/COMMIT (throwaway dev/test DBs).

Usage:
    uv run python db/migrate.py [--url sqlite+aiosqlite:///./dev.db] [--dry-run]
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"


def _strip_driver(url: str) -> str:
    return url.replace("+asyncpg", "").replace("+aiosqlite", "")


def _dialect(url: str) -> str:
    if url.startswith("sqlite"):
        return "sqlite"
    if url.startswith("postgres"):
        return "postgres"
    raise SystemExit(f"unsupported DATABASE_URL dialect: {url}")


def _sqlite_path(url: str) -> str:
    # sqlite:///./dev.db -> ./dev.db ; sqlite:////abs/path -> /abs/path ; :memory: passthrough
    raw = _strip_driver(url)
    path = raw.split("///", 1)[1] if "///" in raw else raw.split("://", 1)[1]
    return path or ":memory:"


def _pending(dialect: str, applied: set[str]) -> list[Path]:
    folder = MIGRATIONS_DIR / dialect
    files = sorted(p for p in folder.glob("*.sql"))
    return [p for p in files if p.name not in applied]


async def _migrate_sqlite(url: str, dry_run: bool) -> int:
    import aiosqlite

    path = _sqlite_path(url)
    async with aiosqlite.connect(path) as db:
        await db.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations (version TEXT PRIMARY KEY, applied_at TEXT NOT NULL)"
        )
        await db.commit()
        rows = await db.execute_fetchall("SELECT version FROM schema_migrations")
        applied = {r[0] for r in rows}
        pending = _pending("sqlite", applied)
        for f in pending:
            if dry_run:
                print(f"pending: {f.name}")
                continue
            script = f.read_text(encoding="utf-8")
            stamp = datetime.now(UTC).isoformat()
            await db.executescript(
                "BEGIN;\n"
                + script
                + f"\nINSERT INTO schema_migrations (version, applied_at) VALUES ('{f.name}', '{stamp}');\nCOMMIT;"
            )
            print(f"applied: {f.name}")
        return len(pending)


async def _migrate_postgres(url: str, dry_run: bool) -> int:
    import asyncpg

    conn = await asyncpg.connect(_strip_driver(url))
    try:
        await conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations (version TEXT PRIMARY KEY, applied_at TIMESTAMPTZ NOT NULL)"
        )
        rows = await conn.fetch("SELECT version FROM schema_migrations")
        applied = {r["version"] for r in rows}
        pending = _pending("postgres", applied)
        for f in pending:
            if dry_run:
                print(f"pending: {f.name}")
                continue
            script = f.read_text(encoding="utf-8")
            async with conn.transaction():
                await conn.execute(script)
                await conn.execute(
                    "INSERT INTO schema_migrations (version, applied_at) VALUES ($1, now())", f.name
                )
            print(f"applied: {f.name}")
        return len(pending)
    finally:
        await conn.close()


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--url", default=None, help="database URL (default: env DATABASE_URL or ./dev.db)"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="list pending migrations without applying"
    )
    args = parser.parse_args()

    url = args.url or os.environ.get("DATABASE_URL") or "sqlite+aiosqlite:///./dev.db"
    dialect = _dialect(url)
    n = await (
        _migrate_sqlite(url, args.dry_run)
        if dialect == "sqlite"
        else _migrate_postgres(url, args.dry_run)
    )
    if n == 0:
        print(f"up to date ({dialect})")
    elif args.dry_run:
        print(f"{n} pending ({dialect})")
    else:
        print(f"done: {n} applied ({dialect})")


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main())
