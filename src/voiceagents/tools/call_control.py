from __future__ import annotations

import contextlib

import structlog
from livekit.agents import RunContext, function_tool

from voiceagents.agent.call_state import CallContext
from voiceagents.agent.prompts import HANDOFF_LINE
from voiceagents.tools import register

log = structlog.get_logger(__name__)

_DISPOSITIONS = {
    "completed": "completed",
    "booked": "booked",
    "not_interested": "not_interested",
    "no_response": "no_response",
}


@register("transfer_to_human")
@function_tool
async def transfer_to_human(context: RunContext[CallContext], reason: str) -> str:
    """Transfer the caller to a human. Use when the caller asks for a person or
    manager, is upset, or you could not help after two attempts.

    Args:
        reason: short reason for the transfer (logged).
    """
    state = context.userdata
    target = state.cfg.transfer.phone_number
    if state.job_ctx is None or state.sip_participant_identity is None or not target:
        state.disposition = state.disposition or "transfer_requested"
        log.info("transfer requested but unavailable", reason=reason, target=bool(target))
        return (
            "TRANSFER_UNAVAILABLE in this mode. Apologize and offer to note their number "
            "for a priority callback (capture_lead)."
        )

    handle = context.session.say(HANDOFF_LINE[state.lang], allow_interruptions=False)
    with contextlib.suppress(Exception):
        await handle.wait_for_playout()

    try:
        from livekit import api as lk_api

        await state.job_ctx.api.sip.transfer_sip_participant(
            lk_api.TransferSIPParticipantRequest(
                room_name=state.room_name,
                participant_identity=state.sip_participant_identity,
                transfer_to=f"tel:{target}",
                play_dialtone=True,
            )
        )
    except Exception as e:
        state.disposition = "transfer_failed"
        log.warning("SIP REFER transfer failed", error=str(e), reason=reason)
        return "TRANSFER_FAILED. Apologize and capture a callback number instead (capture_lead)."
    state.disposition = "transferred"
    return "TRANSFERRING. The caller is being connected now; do not say anything more."


@register("end_call")
@function_tool
async def end_call(context: RunContext[CallContext], reason: str = "completed") -> str:
    """End the call AFTER you have said a short goodbye sentence.

    Args:
        reason: one of completed | booked | not_interested | no_response.
    """
    state = context.userdata
    state.disposition = state.disposition or _DISPOSITIONS.get(reason, "completed")
    context.session.shutdown(drain=True)
    return "Call ending."
