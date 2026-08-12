from __future__ import annotations

from decimal import Decimal

import pytest

from voiceagents.config import reset_settings_cache
from voiceagents.metering.rates import RateCard, compute_cost, load_rate_card, reset_rate_card_cache

CARD = RateCard(
    usd_inr=88.0,
    rates={
        "google/gemini-2.5-flash-lite": {
            "unit": "tokens",
            "usd_in_per_1m": 0.10,
            "usd_out_per_1m": 0.40,
            "cached_in_multiplier": 0.25,
        },
        "sarvam/bulbul:v3": {"unit": "characters", "inr_per_1k_chars": 3.0},
        "assemblyai/universal-streaming": {"unit": "audio_minute", "usd_per_min": 0.0025},
        "telephony/plivo": {"unit": "minute", "inr_per_min": 0.60},
        "infra/self": {"unit": "minute", "inr_per_min": 0.10},
    },
)


def test_llm_token_cost_with_cache_discount():
    usage = {
        "google/gemini-2.5-flash-lite": {
            "input_tokens": 10_000,
            "cached_input_tokens": 6_000,
            "output_tokens": 1_000,
        }
    }
    total, breakdown = compute_cost(usage, 0, CARD, duration_lines=())
    # usd: (4000*0.10 + 6000*0.10*0.25 + 1000*0.40)/1e6 = 0.00095 -> ₹0.0836
    assert total == Decimal("0.0836")
    assert breakdown["google/gemini-2.5-flash-lite"]["inr"] == 0.0836


def test_tts_characters_inr_per_1k():
    total, _ = compute_cost({"sarvam/bulbul:v3": {"characters": 850}}, 0, CARD, duration_lines=())
    assert total == Decimal("2.5500")


def test_stt_audio_minutes_usd():
    total, _ = compute_cost(
        {"assemblyai/universal-streaming": {"audio_seconds": 120}}, 0, CARD, duration_lines=()
    )
    assert total == Decimal("0.4400")  # 2 min * $0.0025 * 88


def test_duration_lines_from_call_seconds():
    total, breakdown = compute_cost({}, 180, CARD, duration_lines=("telephony/plivo", "infra/self"))
    assert breakdown["telephony/plivo"]["inr"] == 1.8
    assert breakdown["infra/self"]["inr"] == 0.3
    assert total == Decimal("2.1000")


def test_unknown_model_costs_zero_not_crash():
    total, breakdown = compute_cost(
        {"acme/unknown-model": {"characters": 10_000}}, 60, CARD, duration_lines=()
    )
    assert total == Decimal("0.0000")
    assert breakdown["acme/unknown-model"]["unit"] == "unknown"


@pytest.fixture
def clean_settings(monkeypatch):
    reset_settings_cache()
    reset_rate_card_cache()
    yield monkeypatch
    reset_settings_cache()
    reset_rate_card_cache()


def test_env_overrides(clean_settings, tmp_path):
    card_file = tmp_path / "rates.yaml"
    card_file.write_text(
        'usd_inr: 88.0\nrates:\n  "telephony/plivo": {unit: minute, inr_per_min: 0.60}\n',
        encoding="utf-8",
    )
    clean_settings.setenv("USD_INR", "100.0")
    clean_settings.setenv("RATE_TELEPHONY_INR_PER_MIN", "0.45")
    card = load_rate_card(str(card_file))
    assert card.usd_inr == 100.0
    assert card.rates["telephony/plivo"]["inr_per_min"] == 0.45


def test_real_rate_card_loads_and_prices_a_hindi_call(clean_settings):
    """The shipped config/rates.yaml prices the plan's Stack A call ≈ ₹1.6/min."""
    card = load_rate_card("config/rates.yaml")
    usage = {
        "sarvam/saarika:v2.5": {"audio_seconds": 60},
        "google/gemini-2.5-flash-lite": {"input_tokens": 18_000, "output_tokens": 300},
        "inworld/inworld-tts-1.5-mini": {"characters": 500},
    }
    total, _ = compute_cost(usage, 60, card, duration_lines=("telephony/plivo", "infra/self"))
    assert Decimal("1.2") < total < Decimal("2.0")
