"""Async engine/session factory with the Supabase pooler quirks handled.

- transaction pooler (port 6543 / Supavisor "transaction" mode) breaks asyncpg
  prepared statements -> disable statement caches + NullPool.
- pgvector's asyncpg codec is registered on connect (best-effort: before the
  vector extension exists, registration is skipped and vector queries fail loudly).
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from voiceagents.config import get_settings


class Database:
    def __init__(self, url: str | None = None, pooler_mode: str | None = None) -> None:
        settings = get_settings()
        self.url = url or settings.database_url
        pooler = pooler_mode or settings.database_pooler_mode
        kwargs: dict = {}
        if self.url.startswith("postgresql") and pooler == "transaction":
            kwargs["poolclass"] = NullPool
            kwargs["connect_args"] = {
                "statement_cache_size": 0,
                "prepared_statement_cache_size": 0,
            }
        self.engine: AsyncEngine = create_async_engine(self.url, **kwargs)
        if self.url.startswith("postgresql"):
            self._register_pgvector()
        self.session_factory = async_sessionmaker(
            self.engine, expire_on_commit=False, class_=AsyncSession
        )

    @property
    def dialect(self) -> str:
        return "postgresql" if self.url.startswith("postgresql") else "sqlite"

    def _register_pgvector(self) -> None:
        from sqlalchemy import event

        @event.listens_for(self.engine.sync_engine, "connect")
        def _on_connect(dbapi_connection, _record):
            try:
                from pgvector.asyncpg import register_vector

                dbapi_connection.run_async(register_vector)
            except Exception:
                # vector extension not installed yet (pre-migration): skip quietly;
                # actual vector queries will still raise a clear error.
                pass

    @asynccontextmanager
    async def session(self) -> AsyncIterator[AsyncSession]:
        """One transaction per block: commits on success, rolls back on error."""
        async with self.session_factory() as s:
            async with s.begin():
                yield s

    async def dispose(self) -> None:
        await self.engine.dispose()


_db: Database | None = None


def get_db() -> Database:
    global _db
    if _db is None:
        _db = Database()
    return _db


def set_db(db: Database | None) -> None:
    """Testing hook: inject a Database bound to a temp URL (or None to reset)."""
    global _db
    _db = db
