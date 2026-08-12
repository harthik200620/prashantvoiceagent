from __future__ import annotations

from livekit.agents import RunContext, function_tool

from voiceagents.agent.call_state import CallContext
from voiceagents.db.repositories import leads as leads_repo
from voiceagents.tools import register
from voiceagents.tools._common import PHONE_RE, clean_phone


@register("capture_lead")
@function_tool
async def capture_lead(
    context: RunContext[CallContext], name: str, phone: str, interest: str, notes: str = ""
) -> str:
    """Save the caller's details for a callback: waitlist, banquet/large party,
    delivery query, or anything the restaurant must confirm.

    Args:
        name: caller's name.
        phone: 10-digit phone for the callback.
        interest: what they want, e.g. "waitlist 2026-08-15 20:00" or "large party 25 guests".
        notes: optional extra context.
    """
    state = context.userdata
    digits = clean_phone(phone)
    if not PHONE_RE.match(digits):
        return "ERROR: need a valid 10-digit phone for the callback. Ask the caller to repeat it."
    async with state.db.session() as s:
        await leads_repo.create(
            s,
            client_id=state.client_id,
            agent_id=state.agent_id,
            call_id=state.call_id,
            name=name.strip(),
            phone=digits,
            intent=interest.strip(),
            notes=notes.strip() or None,
        )
    if not state.disposition:
        state.disposition = "lead_captured"
    return "SAVED. Confirm to the caller that the team will call them back."
