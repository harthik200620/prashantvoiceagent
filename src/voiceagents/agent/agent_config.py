"""Pydantic schema for agents.provider_config JSONB.

Everything is defaulted so `{}` is a valid config; unknown keys are ignored so
older workers tolerate newer configs.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class _Cfg(BaseModel):
    model_config = ConfigDict(extra="ignore")


class STTConfig(_Cfg):
    provider: str = "sarvam"
    model: str = "saarika:v2.5"
    language: str = "hi-IN"
    fallback: list[str] = Field(default_factory=list)


class LLMConfig(_Cfg):
    provider: str = "google"
    model: str = "gemini-2.5-flash-lite"
    temperature: float = Field(default=0.5, ge=0.0, le=2.0)
    fallback: list[str] = Field(default_factory=list)


class TTSConfig(_Cfg):
    provider: str = "inworld"
    model: str = "inworld-tts-1.5-mini"
    voice: str = ""  # agents.voice_id column overrides this when set
    language: str = ""
    fallback: list[str] = Field(default_factory=list)


class EmbeddingsConfig(_Cfg):
    provider: str = "gemini"  # gemini | none


class ProvidersConfig(_Cfg):
    stt: STTConfig = Field(default_factory=STTConfig)
    llm: LLMConfig = Field(default_factory=LLMConfig)
    tts: TTSConfig = Field(default_factory=TTSConfig)
    embeddings: EmbeddingsConfig = Field(default_factory=EmbeddingsConfig)


class PersonaConfig(_Cfg):
    display_name: str = "Asha"
    business_name: str = "the business"
    city: str = ""
    language_policy: str = "hinglish"  # hinglish | hi | en
    greeting_text: str = ""
    facts: dict[str, str] = Field(default_factory=dict)


class LatencyConfig(_Cfg):
    turn_detection: str = "multilingual"  # multilingual | vad | stt
    endpointing_min_delay: float = Field(default=0.35, ge=0.0)
    endpointing_max_delay: float = Field(default=2.5, ge=0.1)
    preemptive_generation: bool = True
    interruption_min_duration: float = Field(default=0.4, ge=0.0)
    interruption_min_words: int = Field(default=0, ge=0)
    false_interruption_timeout: float = Field(default=2.0, ge=0.1)
    resume_false_interruption: bool = True
    user_away_timeout: float = Field(default=15.0, ge=1.0)
    thinking_audio: bool = False


class TransferConfig(_Cfg):
    phone_number: str = ""
    mode: str = "cold"  # cold | warm (warm is phase-2)


class BookingConfig(_Cfg):
    slot_minutes: int = Field(default=30, ge=5, le=240)
    capacity_per_slot: int = Field(default=20, ge=1)
    max_party_size: int = Field(default=12, ge=1)
    advance_days: int = Field(default=14, ge=1)


class AgentConfig(_Cfg):
    providers: ProvidersConfig = Field(default_factory=ProvidersConfig)
    persona: PersonaConfig = Field(default_factory=PersonaConfig)
    latency: LatencyConfig = Field(default_factory=LatencyConfig)
    transfer: TransferConfig = Field(default_factory=TransferConfig)
    booking: BookingConfig = Field(default_factory=BookingConfig)
