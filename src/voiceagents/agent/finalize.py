"""End-of-call pipeline. Registered as a job shutdown callback so it runs on
EVERY exit path: end_call, caller hangup, transfer, SIGTERM drain, exception.

Order matters: transcripts + metrics + cost are persisted FIRST; the LLM summary
runs after and its failure can never lose the metering row. Idempotent via
state.finalized; bounded by a 15s timeout.
"""

from __future__ import annotations

import asyncio
import json
import re
import time as time_mod
from datetime import UTC, datetime

import structlog

from voiceagents.agent.call_state import CallContext
from voiceagents.db.repositories import calls as calls_repo
from voiceagents.db.repositories import transcripts as transcripts_repo
from voiceagents.metering import compute_cost
from voiceagents.obs import langfuse as langfuse_obs

log = structlog.get_logger(__name__)

DISPOSITIONS = (
    "booked",
    "lead_captured",
    "completed",
    "transferred",
    "transfer_requested",
    "transfer_failed",
    "not_interested",
    "no_response",
    "other",
)


def _transcript_rows(session) -> list[dict]:
    rows: list[dict] = []
    history = getattr(session, "history", None)
    items = list(getattr(history, "items", []) or []) if history is not None else []
    turn = 0
    for item in items:
        role = getattr(item, "role", None)
        if role not in ("user", "assistant"):
            continue
        text = getattr(item, "text_content", None) or ""
        if not text.strip():
            continue
        meta = {"interrupted": True} if getattr(item, "interrupted", False) else None
        rows.append({"turn": turn, "role": role, "text": text.strip(), "meta": meta})
        turn += 1
    return rows


async def _summarize(state: CallContext, rows: list[dict]) -> tuple[str | None, str | None]:
    """One non-streaming LLM call → {"summary", "disposition"}; never raises."""
    if not rows:
        return None, None
    try:
        from livekit.agents.llm import ChatContext

        from voiceagents.agent.provider_factory import build_llm

        convo = "\n".join(f"{r['role']}: {r['text']}" for r in rows[-40:])
        prompt = (
            "You are a call analyst. Given this restaurant phone conversation, return STRICT "
            'JSON only: {"summary": "<max 80 words>", "disposition": '
            f'"{"|".join(DISPOSITIONS)}"}}.\n\nCONVERSATION:\n{convo}'
        )
        llm_ = build_llm(state.cfg.providers.llm)
        ctx = ChatContext.empty()
        ctx.add_message(role="user", content=prompt)
        stream = llm_.chat(chat_ctx=ctx)
        text = "".join([c.delta.content async for c in stream if c.delta and c.delta.content])
        await stream.aclose()

        match = re.search(r"\{.*\}", text, re.DOTALL)
        if not match:
            return text.strip()[:400] or None, None
        data = json.loads(match.group(0))
        summary = str(data.get("summary") or "").strip()[:1000] or None
        disposition = data.get("disposition")
        if disposition not in DISPOSITIONS:
            disposition = None
        return summary, disposition
    except Exception:
        log.warning("summary generation failed (metrics already persisted)", exc_info=True)
        return None, None


async def _finalize_inner(state: CallContext, session) -> None:
    ended_at = datetime.now(UTC)
    duration_s = int(max(0.0, time_mod.monotonic() - state.started_monotonic))

    rows = _transcript_rows(session) if session is not None else []
    recorder = state.metrics
    usage = recorder.usage_for_costing() if recorder is not None else {}
    latency = recorder.latency_summary() if recorder is not None else {}

    duration_lines = (
        ("telephony/plivo", "infra/self")
        if state.direction in ("inbound", "outbound")
        else ("infra/self",)
    )
    cost_inr, breakdown = compute_cost(usage, duration_s, duration_lines=duration_lines)

    fields: dict = {
        "ended_at": ended_at,
        "duration_s": duration_s,
        "disposition": state.disposition,
        "cost_inr": cost_inr,
        "cost_breakdown": breakdown,
        "latency_metrics": latency,
        "provider_usage": usage,
    }
    if state.recording_url:
        fields["recording_url"] = state.recording_url

    # 1) metrics persist FIRST — must survive any later failure
    async with state.db.session() as s:
        if rows:
            await transcripts_repo.add_rows(s, state.call_id, rows)
        await calls_repo.update(s, state.call_id, **fields)

    # 2) summary (separate transaction; a failure here loses nothing)
    summary, llm_disposition = await _summarize(state, rows)
    if summary or (llm_disposition and not state.disposition):
        async with state.db.session() as s:
            update: dict = {}
            if summary:
                update["summary"] = summary
            if llm_disposition and not state.disposition:
                update["disposition"] = llm_disposition
            await calls_repo.update(s, state.call_id, **update)

    # 3) observability flush (no-op unless LANGFUSE_ENABLED)
    langfuse_obs.flush_call(
        state,
        summary=summary,
        cost_inr=float(cost_inr),
        breakdown=breakdown,
        latency=latency,
        usage=usage,
        transcript_rows=rows,
    )
    log.info(
        "call finalized",
        call_id=state.call_id,
        duration_s=duration_s,
        cost_inr=float(cost_inr),
        turns=latency.get("turns", 0),
        disposition=state.disposition or llm_disposition,
    )


async def finalize_call(state: CallContext, session=None) -> None:
    if state.finalized:
        return
    state.finalized = True
    try:
        async with asyncio.timeout(15):
            await _finalize_inner(state, session)
    except TimeoutError:
        log.error("finalize timed out", call_id=state.call_id)
    except Exception:
        log.exception("finalize failed", call_id=state.call_id)
