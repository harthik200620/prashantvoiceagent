"""Per-call state, carried as AgentSession.userdata (typed RunContext[CallContext])."""

from __future__ import annotations

import time as time_mod
from dataclasses import dataclass, field
from typing import Any

from voiceagents.agent.agent_config import AgentConfig
from voiceagents.db import Database
from voiceagents.rag.retriever import Retriever


@dataclass
class CallContext:
    call_id: str
    client_id: str
    agent_id: str
    client_slug: str
    agent_slug: str
    room_name: str
    direction: str  # inbound | outbound | web | console
    cfg: AgentConfig
    tools_enabled: list[str]
    language: str  # hinglish | hi | en
    db: Database
    retriever: Retriever
    caller_number: str | None = None
    callee_number: str | None = None
    sip_participant_identity: str | None = None
    job_ctx: Any = None  # livekit JobContext (None in session.run tests)
    metrics: Any = None  # MetricsRecorder (attached by session_factory)
    recording_url: str | None = None
    disposition: str | None = None
    finalized: bool = False
    started_monotonic: float = field(default_factory=time_mod.monotonic)

    @property
    def lang(self) -> str:
        """Short language code for canned phrases (fillers, handoff lines)."""
        return "en" if self.language == "en" else "hi"
