from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from voiceagents.db.models import Client


async def get_by_slug(session: AsyncSession, slug: str) -> Client | None:
    return (await session.execute(select(Client).where(Client.slug == slug))).scalars().first()


async def get(session: AsyncSession, client_id: str) -> Client | None:
    return await session.get(Client, client_id)
