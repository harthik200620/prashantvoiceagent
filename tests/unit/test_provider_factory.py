from __future__ import annotations

import pytest
from livekit.agents import stt as lk_stt

from voiceagents.agent.agent_config import LatencyConfig, LLMConfig, STTConfig, TTSConfig
from voiceagents.agent.provider_factory import (
    ProviderUnavailable,
    build_llm,
    build_stt,
    build_tts,
    resolve_turn_detection,
)
from voiceagents.config import reset_settings_cache
from voiceagents.testing import MockLLM, MockSTT, MockTTS

PROVIDER_KEYS = [
    "SARVAM_API_KEY",
    "ASSEMBLYAI_API_KEY",
    "DEEPGRAM_API_KEY",
    "INWORLD_API_KEY",
    "GOOGLE_API_KEY",
]


@pytest.fixture
def keyless(monkeypatch):
    for key in PROVIDER_KEYS:
        monkeypatch.delenv(key, raising=False)
    reset_settings_cache()
    yield monkeypatch
    reset_settings_cache()


def test_always_mode_returns_mocks(keyless):
    keyless.setenv("MOCK_PROVIDERS", "always")
    reset_settings_cache()
    assert isinstance(build_stt(STTConfig()), MockSTT)
    assert isinstance(build_llm(LLMConfig()), MockLLM)
    assert isinstance(build_tts(TTSConfig()), MockTTS)


def test_auto_mode_degrades_to_mocks_without_keys(keyless):
    keyless.setenv("MOCK_PROVIDERS", "auto")
    reset_settings_cache()
    assert isinstance(build_stt(STTConfig(fallback=["deepgram"])), MockSTT)
    assert isinstance(build_llm(LLMConfig()), MockLLM)
    assert isinstance(build_tts(TTSConfig(fallback=["sarvam"])), MockTTS)


def test_never_mode_raises_without_keys(keyless):
    keyless.setenv("MOCK_PROVIDERS", "never")
    reset_settings_cache()
    with pytest.raises(ProviderUnavailable):
        build_stt(STTConfig())


def test_explicit_mock_chain_wraps_in_fallback_adapter(keyless):
    keyless.setenv("MOCK_PROVIDERS", "never")  # explicit "mock" in config is still allowed
    reset_settings_cache()
    built = build_stt(STTConfig(provider="mock", fallback=["mock"]))
    assert isinstance(built, lk_stt.FallbackAdapter)


def test_turn_detection_resolution():
    sentinel = object()
    cfg = LatencyConfig()
    assert resolve_turn_detection(cfg, {"turn_detector": sentinel}) is sentinel
    assert resolve_turn_detection(cfg, {}) == "vad"  # model unavailable → vad
    assert resolve_turn_detection(LatencyConfig(turn_detection="stt"), {}) == "stt"
