"""Config strings → STT/LLM/TTS instances with fallback chains and mock degradation.

MOCK_PROVIDERS:
  always -> every provider is a mock (keyless console demo)
  auto   -> a provider whose key/import is missing degrades to a mock (with a WARN)
  never  -> missing key/import raises ProviderUnavailable (production)

Constructor errors are wrapped as ProviderUnavailable so one misconfigured
provider degrades to its fallback chain instead of crashing the worker.
"""

from __future__ import annotations

import structlog
from livekit.agents import llm as lk_llm
from livekit.agents import stt as lk_stt
from livekit.agents import tts as lk_tts

from voiceagents.agent.agent_config import LatencyConfig, LLMConfig, STTConfig, TTSConfig
from voiceagents.config import get_settings

log = structlog.get_logger(__name__)


class ProviderUnavailable(RuntimeError):
    pass


def _require_key(value: str, name: str, env: str) -> None:
    if not value:
        raise ProviderUnavailable(f"{name}: set {env} in .env")


# ---------------------------------------------------------------- STT


def _stt_one(name: str, cfg: STTConfig) -> lk_stt.STT:
    s = get_settings()
    try:
        if name == "sarvam":
            _require_key(s.sarvam_api_key, "sarvam STT", "SARVAM_API_KEY")
            from livekit.plugins import sarvam

            return sarvam.STT(model=cfg.model or "saarika:v2.5", language=cfg.language or "hi-IN")
        if name == "assemblyai":
            _require_key(s.assemblyai_api_key, "assemblyai STT", "ASSEMBLYAI_API_KEY")
            from livekit.plugins import assemblyai

            return assemblyai.STT()
        if name == "deepgram":
            _require_key(s.deepgram_api_key, "deepgram STT", "DEEPGRAM_API_KEY")
            from livekit.plugins import deepgram

            return deepgram.STT(model="nova-3", language="multi")
        if name == "mock":
            from voiceagents.testing.mock_stt import MockSTT

            return MockSTT(language=cfg.language or "hi-IN")
    except ProviderUnavailable:
        raise
    except Exception as e:
        raise ProviderUnavailable(f"stt:{name} failed to construct: {e}") from e
    raise ProviderUnavailable(f"unknown stt provider: {name}")


# ---------------------------------------------------------------- LLM


def _llm_one(name: str, cfg: LLMConfig) -> lk_llm.LLM:
    s = get_settings()
    try:
        if name == "google":
            if not s.google_genai_use_vertexai:
                _require_key(s.google_api_key, "google LLM", "GOOGLE_API_KEY")
            from livekit.plugins import google

            return google.LLM(
                model=cfg.model or "gemini-2.5-flash-lite", temperature=cfg.temperature
            )
        if name == "sarvam":
            _require_key(s.sarvam_api_key, "sarvam LLM", "SARVAM_API_KEY")
            from livekit.plugins import sarvam

            return sarvam.LLM(model=cfg.model)
        if name == "openai":
            try:
                from livekit.plugins import openai
            except ImportError as e:
                raise ProviderUnavailable("openai LLM: install livekit-agents[openai]") from e
            return openai.LLM(model=cfg.model or "gpt-4.1-mini", temperature=cfg.temperature)
        if name == "anthropic":
            try:
                from livekit.plugins import anthropic
            except ImportError as e:
                raise ProviderUnavailable("anthropic LLM: install livekit-agents[anthropic]") from e
            return anthropic.LLM(model=cfg.model or "claude-haiku-4-5", temperature=cfg.temperature)
        if name == "mock":
            from voiceagents.testing.mock_llm import MockLLM

            return MockLLM()
    except ProviderUnavailable:
        raise
    except Exception as e:
        raise ProviderUnavailable(f"llm:{name} failed to construct: {e}") from e
    raise ProviderUnavailable(f"unknown llm provider: {name}")


# ---------------------------------------------------------------- TTS


def _tts_one(name: str, cfg: TTSConfig, voice_override: str = "") -> lk_tts.TTS:
    s = get_settings()
    voice = voice_override or cfg.voice or s.inworld_voice_id
    try:
        if name == "inworld":
            _require_key(s.inworld_api_key, "inworld TTS", "INWORLD_API_KEY")
            from livekit.plugins import inworld

            kwargs: dict = {"voice": voice}
            if cfg.model:
                kwargs["model"] = cfg.model
            return inworld.TTS(**kwargs)
        if name == "sarvam":
            _require_key(s.sarvam_api_key, "sarvam TTS", "SARVAM_API_KEY")
            from livekit.plugins import sarvam

            return sarvam.TTS(
                target_language_code=cfg.language or "hi-IN",
                model="bulbul:v2" if "bulbul" not in cfg.model else cfg.model,
            )
        if name == "mock":
            from voiceagents.testing.mock_tts import MockTTS

            return MockTTS()
    except ProviderUnavailable:
        raise
    except Exception as e:
        raise ProviderUnavailable(f"tts:{name} failed to construct: {e}") from e
    raise ProviderUnavailable(f"unknown tts provider: {name}")


# ---------------------------------------------------------------- chains


def _build_chain(kind: str, names: list[str], one, adapter_cls, mock_name: str = "mock"):
    mode = get_settings().mock_providers
    if mode == "always":
        return one(mock_name)

    chain = []
    for name in names:
        try:
            chain.append(one(name))
        except ProviderUnavailable as e:
            log.warning(f"{kind} provider unavailable, skipping", provider=name, reason=str(e))
    if not chain:
        if mode == "auto":
            log.warning(f"{kind}: no configured provider available — using mock", tried=names)
            return one(mock_name)
        raise ProviderUnavailable(f"{kind}: none of {names} available and MOCK_PROVIDERS=never")
    if len(chain) == 1:
        return chain[0]
    return adapter_cls(chain)


def build_stt(cfg: STTConfig) -> lk_stt.STT:
    return _build_chain(
        "stt", [cfg.provider, *cfg.fallback], lambda n: _stt_one(n, cfg), lk_stt.FallbackAdapter
    )


def build_llm(cfg: LLMConfig) -> lk_llm.LLM:
    return _build_chain(
        "llm", [cfg.provider, *cfg.fallback], lambda n: _llm_one(n, cfg), lk_llm.FallbackAdapter
    )


def build_tts(cfg: TTSConfig, voice_override: str = "") -> lk_tts.TTS:
    return _build_chain(
        "tts",
        [cfg.provider, *cfg.fallback],
        lambda n: _tts_one(n, cfg, voice_override),
        lk_tts.FallbackAdapter,
    )


def resolve_turn_detection(cfg: LatencyConfig, prewarmed: dict):
    """multilingual → prewarmed local model (Hindi-capable); else 'vad'/'stt' passthrough."""
    if cfg.turn_detection == "multilingual":
        model = prewarmed.get("turn_detector")
        if model is not None:
            return model
        log.warning("turn detector model unavailable — falling back to vad endpointing")
        return "vad"
    return cfg.turn_detection
