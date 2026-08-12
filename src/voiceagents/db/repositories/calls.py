from __future__ import annotations

from sqlalchemy import update as sa_update
from sqlalchemy.ext.asyncio import AsyncSession

from voiceagents.db.models import Call


async def create(
    session: AsyncSession,
    *,
    agent_id: str,
    client_id: str,
    room_name: str,
    direction: str = "inbound",
    caller_number: str | None = None,
    callee_number: str | None = None,
) -> Call:
    call = Call(
        agent_id=agent_id,
        client_id=client_id,
        room_name=room_name,
        direction=direction,
        caller_number=caller_number,
        callee_number=callee_number,
    )
    session.add(call)
    await session.flush()
    return call


async def update(session: AsyncSession, call_id: str, **fields) -> None:
    await session.execute(sa_update(Call).where(Call.id == call_id).values(**fields))


async def get(session: AsyncSession, call_id: str) -> Call | None:
    return await session.get(Call, call_id)
