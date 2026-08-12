"""Env-gated Langfuse Cloud facade. No-op unless LANGFUSE_ENABLED + keys set
and the optional dependency is installed (uv sync --extra observability).
"""

from __future__ import annotations

import structlog

from voiceagents.config import get_settings

log = structlog.get_logger(__name__)


def flush_call(state, *, summary, cost_inr, breakdown, latency, usage, transcript_rows) -> None:
    s = get_settings()
    if not (s.langfuse_enabled and s.langfuse_public_key and s.langfuse_secret_key):
        return
    try:
        from langfuse import Langfuse
    except ImportError:
        log.warning("LANGFUSE_ENABLED but langfuse not installed — uv sync --extra observability")
        return
    try:
        client = Langfuse(
            public_key=s.langfuse_public_key,
            secret_key=s.langfuse_secret_key,
            host=s.langfuse_host,
        )
        client.trace(
            id=state.call_id,
            name=f"call:{state.client_slug}/{state.agent_slug}",
            input={"direction": state.direction, "caller": state.caller_number},
            output=summary,
            metadata={
                "cost_inr": cost_inr,
                "cost_breakdown": breakdown,
                "latency": latency,
                "usage": usage,
                "disposition": state.disposition,
                "turns": [f"{r['role']}: {r['text']}" for r in transcript_rows[-20:]],
            },
        )
        client.flush()
    except Exception:
        log.warning("langfuse flush failed", exc_info=True)
