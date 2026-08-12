from __future__ import annotations

import pytest
import yaml
from pydantic import ValidationError

from tests.helpers import ROOT
from voiceagents.agent.agent_config import AgentConfig


def test_empty_config_gets_full_defaults():
    cfg = AgentConfig.model_validate({})
    assert cfg.providers.stt.provider == "sarvam"
    assert cfg.providers.llm.model == "gemini-2.5-flash-lite"
    assert cfg.providers.tts.provider == "inworld"
    assert cfg.latency.turn_detection == "multilingual"
    assert cfg.booking.slot_minutes == 30
    assert cfg.transfer.mode == "cold"


def test_tenant_yaml_provider_config_validates():
    data = yaml.safe_load(
        (ROOT / "db" / "seeds" / "spice_route" / "tenant.yaml").read_text(encoding="utf-8")
    )
    cfg = AgentConfig.model_validate(data["agent"]["provider_config"])
    assert cfg.persona.display_name == "Ananya"
    assert cfg.booking.capacity_per_slot == 20
    assert cfg.providers.stt.fallback == ["deepgram"]
    assert cfg.providers.tts.fallback == ["sarvam"]


def test_invalid_values_rejected():
    with pytest.raises(ValidationError):
        AgentConfig.model_validate({"booking": {"capacity_per_slot": 0}})
    with pytest.raises(ValidationError):
        AgentConfig.model_validate({"providers": {"llm": {"temperature": 5.0}}})


def test_unknown_keys_are_ignored():
    cfg = AgentConfig.model_validate(
        {"providers": {"stt": {"provider": "sarvam", "future_knob": 42}}, "brand_new_area": {}}
    )
    assert cfg.providers.stt.provider == "sarvam"
