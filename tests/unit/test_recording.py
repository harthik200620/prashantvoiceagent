from __future__ import annotations

import pytest

from voiceagents.config import reset_settings_cache
from voiceagents.recording import start_recording


@pytest.fixture
def clean_settings(monkeypatch):
    reset_settings_cache()
    yield monkeypatch
    reset_settings_cache()


async def test_disabled_is_instant_noop(clean_settings):
    clean_settings.delenv("RECORDING_ENABLED", raising=False)
    reset_settings_cache()
    assert await start_recording("room-x") is None


async def test_enabled_without_livekit_env_degrades(clean_settings):
    clean_settings.setenv("RECORDING_ENABLED", "true")
    clean_settings.delenv("LIVEKIT_URL", raising=False)
    reset_settings_cache()
    assert await start_recording("room-x") is None  # warns, call continues unrecorded
