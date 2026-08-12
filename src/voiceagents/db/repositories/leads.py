from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from voiceagents.db.models import Lead


async def create(
    session: AsyncSession,
    *,
    client_id: str,
    agent_id: str | None = None,
    call_id: str | None = None,
    name: str | None = None,
    phone: str | None = None,
    email: str | None = None,
    intent: str | None = None,
    notes: str | None = None,
) -> Lead:
    lead = Lead(
        client_id=client_id,
        agent_id=agent_id,
        call_id=call_id,
        name=name,
        phone=phone,
        email=email,
        intent=intent,
        notes=notes,
    )
    session.add(lead)
    await session.flush()
    return lead
