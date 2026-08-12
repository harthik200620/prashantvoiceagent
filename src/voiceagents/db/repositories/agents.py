from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from voiceagents.db.models import AgentRow, Client


async def get_by_ref(session: AsyncSession, ref: str) -> AgentRow | None:
    """Resolve "client-slug/agent-slug" (or bare "agent-slug") to an active agent.

    The joined client row is eager-loaded (AgentRow.client, lazy="joined").
    """
    if "/" in ref:
        client_slug, agent_slug = ref.split("/", 1)
    else:
        client_slug, agent_slug = None, ref
    q = (
        select(AgentRow)
        .join(Client, AgentRow.client_id == Client.id)
        .where(AgentRow.slug == agent_slug, AgentRow.is_active.is_(True))
    )
    if client_slug:
        q = q.where(Client.slug == client_slug)
    return (await session.execute(q)).scalars().first()


async def get(session: AsyncSession, agent_id: str) -> AgentRow | None:
    return await session.get(AgentRow, agent_id)


async def get_by_inbound_number(session: AsyncSession, number: str) -> AgentRow | None:
    """Match an inbound DID (E.164). Tolerates a missing '+' from the SIP layer."""
    candidates = {number}
    if not number.startswith("+"):
        candidates.add("+" + number)
    q = select(AgentRow).where(
        AgentRow.inbound_number.in_(candidates), AgentRow.is_active.is_(True)
    )
    return (await session.execute(q)).scalars().first()
