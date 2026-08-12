"""TenantAgent: scripted greeting (verbatim AI disclosure) + streaming TTS normalizer."""

from __future__ import annotations

from collections.abc import AsyncIterable

import structlog
from livekit.agents import Agent, ModelSettings

from voiceagents.agent.call_state import CallContext
from voiceagents.tts_norm import normalize_stream

log = structlog.get_logger(__name__)

DEFAULT_GREETING = (
    "Namaste! Main ek AI assistant bol rahi hoon. Main aapki kya madad kar sakti hoon?"
)


class TenantAgent(Agent):
    def __init__(self, *, state: CallContext, instructions: str, tools: list) -> None:
        super().__init__(instructions=instructions, tools=tools)
        self._state = state

    async def on_enter(self) -> None:
        # Scripted, not LLM-generated: the AI disclosure must be verbatim (TRAI).
        greeting = self._state.cfg.persona.greeting_text.strip() or DEFAULT_GREETING
        self.session.say(greeting, allow_interruptions=False)

    async def tts_node(self, text: AsyncIterable[str], model_settings: ModelSettings):
        normalized = normalize_stream(text)
        try:
            default = Agent.default.tts_node
        except AttributeError:  # older layout
            return super().tts_node(normalized, model_settings)
        return default(self, normalized, model_settings)
