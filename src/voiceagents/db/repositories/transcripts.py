from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from voiceagents.db.models import Transcript


async def add_rows(session: AsyncSession, call_id: str, rows: Iterable[dict]) -> int:
    """rows: dicts with turn, role, text and optional ts/meta."""
    n = 0
    for row in rows:
        session.add(Transcript(call_id=call_id, **row))
        n += 1
    return n


async def for_call(session: AsyncSession, call_id: str) -> list[Transcript]:
    q = select(Transcript).where(Transcript.call_id == call_id).order_by(Transcript.turn)
    return list((await session.execute(q)).scalars().all())
