"""Dispatch/room metadata → tenant config from DB → AgentSession + TenantAgent.

Tenant resolution order:
  1. job metadata {"agent_id": ...} or {"agent_slug": "client/agent"}   (explicit dispatch)
  2. SIP called number (sip.trunkPhoneNumber / sip.calledNumber) → agents.inbound_number
  3. env DEFAULT_AGENT_SLUG                                            (console / dev)
"""

from __future__ import annotations

import json

import structlog
from livekit.agents import AgentSession

from voiceagents.agent.agent_config import AgentConfig
from voiceagents.agent.call_state import CallContext
from voiceagents.agent.prompts import build_instructions
from voiceagents.agent.provider_factory import (
    build_llm,
    build_stt,
    build_tts,
    resolve_turn_detection,
)
from voiceagents.agent.tenant_agent import TenantAgent
from voiceagents.config import get_settings
from voiceagents.db import get_db
from voiceagents.db.repositories import agents as agents_repo
from voiceagents.db.repositories import calls as calls_repo
from voiceagents.obs.logging import bind_call
from voiceagents.rag import Retriever, build_embeddings
from voiceagents.tools import tools_for

log = structlog.get_logger(__name__)


def parse_job_metadata(raw: str | None) -> dict:
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def extract_sip_info(room) -> dict:
    """{identity, caller, called} for the first SIP participant in the room, else {}."""
    try:
        participants = dict(room.remote_participants)
    except Exception:
        return {}
    for p in participants.values():
        attrs = dict(getattr(p, "attributes", None) or {})
        if any(k.startswith("sip.") for k in attrs):
            return {
                "identity": p.identity,
                "caller": attrs.get("sip.phoneNumber"),
                "called": attrs.get("sip.trunkPhoneNumber") or attrs.get("sip.calledNumber"),
            }
    return {}


async def resolve_agent_row(s, *, metadata: dict, called_number: str | None, default_ref: str):
    if metadata.get("agent_id"):
        row = await agents_repo.get(s, str(metadata["agent_id"]))
        if row is not None:
            return row
        log.warning("metadata agent_id not found", agent_id=metadata["agent_id"])
    if metadata.get("agent_slug"):
        row = await agents_repo.get_by_ref(s, str(metadata["agent_slug"]))
        if row is not None:
            return row
        log.warning("metadata agent_slug not found", agent_slug=metadata["agent_slug"])
    if called_number:
        row = await agents_repo.get_by_inbound_number(s, called_number)
        if row is not None:
            return row
    return await agents_repo.get_by_ref(s, default_ref)


async def build_call(ctx=None, *, prewarmed: dict | None = None):
    """Returns (AgentSession, TenantAgent, CallContext). ctx=None → console/test mode."""
    settings = get_settings()
    db = get_db()
    prewarmed = prewarmed or {}

    metadata = parse_job_metadata(getattr(getattr(ctx, "job", None), "metadata", None))
    sip = extract_sip_info(ctx.room) if ctx is not None else {}
    room_name = ctx.room.name if ctx is not None else "local"
    if sip:
        direction = "inbound"
    elif ctx is None or getattr(ctx, "is_fake_job", False):
        direction = "console"
    else:
        direction = "web"
    direction = str(metadata.get("direction", direction))

    async with db.session() as s:
        row = await resolve_agent_row(
            s,
            metadata=metadata,
            called_number=sip.get("called"),
            default_ref=settings.default_agent_slug,
        )
        if row is None:
            raise RuntimeError(
                "No agent found — run `uv run tasks.py migrate` then `uv run tasks.py seed`, "
                f"or check DEFAULT_AGENT_SLUG ({settings.default_agent_slug!r})."
            )
        cfg = AgentConfig.model_validate(row.provider_config or {})
        client_slug = row.client.slug
        agent_slug = row.slug
        client_id = row.client_id
        agent_id = row.id
        language = row.language
        tools_enabled = list(row.tools_enabled or [])
        voice_override = row.voice_id or ""
        persona_extra = row.persona_prompt or ""

        call = await calls_repo.create(
            s,
            agent_id=agent_id,
            client_id=client_id,
            room_name=room_name,
            direction=direction,
            caller_number=sip.get("caller"),
            callee_number=sip.get("called"),
        )
        call_id = call.id

    bind_call(call_id, agent=f"{client_slug}/{agent_slug}", direction=direction)
    log.info("call starting", room=room_name, caller=sip.get("caller"))

    embeddings = None if cfg.providers.embeddings.provider == "none" else build_embeddings()
    state = CallContext(
        call_id=call_id,
        client_id=client_id,
        agent_id=agent_id,
        client_slug=client_slug,
        agent_slug=agent_slug,
        room_name=room_name,
        direction=direction,
        cfg=cfg,
        tools_enabled=tools_enabled,
        language=language,
        db=db,
        retriever=Retriever(db, embeddings),
        caller_number=sip.get("caller"),
        callee_number=sip.get("called"),
        sip_participant_identity=sip.get("identity"),
        job_ctx=ctx,
    )

    session = AgentSession(
        stt=build_stt(cfg.providers.stt),
        llm=build_llm(cfg.providers.llm),
        tts=build_tts(cfg.providers.tts, voice_override),
        vad=prewarmed.get("vad"),
        turn_detection=resolve_turn_detection(cfg.latency, prewarmed),
        preemptive_generation=cfg.latency.preemptive_generation,
        min_endpointing_delay=cfg.latency.endpointing_min_delay,
        max_endpointing_delay=cfg.latency.endpointing_max_delay,
        min_interruption_duration=cfg.latency.interruption_min_duration,
        min_interruption_words=cfg.latency.interruption_min_words,
        false_interruption_timeout=cfg.latency.false_interruption_timeout,
        resume_false_interruption=cfg.latency.resume_false_interruption,
        allow_interruptions=True,
        user_away_timeout=cfg.latency.user_away_timeout,
        tts_text_transforms=["filter_markdown", "filter_emoji"],
        max_tool_steps=3,
        userdata=state,
    )
    from voiceagents.agent.metrics_recorder import MetricsRecorder

    recorder = MetricsRecorder()
    recorder.attach(session)
    state.metrics = recorder

    agent = TenantAgent(
        state=state,
        instructions=build_instructions(cfg, persona_extra=persona_extra),
        tools=tools_for(tools_enabled),
    )
    return session, agent, state
