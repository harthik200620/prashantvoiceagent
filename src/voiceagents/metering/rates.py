"""₹ cost metering from a YAML rate card + normalized provider usage.

Usage dict shape (produced by the metrics recorder):
    {
      "sarvam/saarika:v2.5":          {"audio_seconds": 120.0},
      "google/gemini-2.5-flash-lite": {"input_tokens": 5000, "cached_input_tokens": 3000,
                                        "output_tokens": 900},
      "inworld/inworld-tts-1.5-mini": {"characters": 850},
    }

Unknown provider/model keys cost ₹0 with a WARN — metering must never crash finalize.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import yaml

from voiceagents.config import get_settings

log = logging.getLogger(__name__)

_QUANT = Decimal("0.0001")
_card_cache: dict[str, RateCard] = {}


@dataclass(frozen=True)
class RateCard:
    usd_inr: float
    rates: dict[str, dict]


def load_rate_card(path: str | None = None) -> RateCard:
    """Load config/rates.yaml; env USD_INR / RATE_TELEPHONY_INR_PER_MIN override entries."""
    settings = get_settings()
    p = str(path or settings.rate_card_path)
    if p in _card_cache:
        return _card_cache[p]

    data: dict = {}
    fp = Path(p)
    if fp.exists():
        data = yaml.safe_load(fp.read_text(encoding="utf-8")) or {}
    else:
        log.warning("rate card not found at %s — all provider costs will be ₹0", fp)

    usd_inr = float(data.get("usd_inr", 88.0))
    if "usd_inr" in settings.model_fields_set:  # env USD_INR explicitly set
        usd_inr = settings.usd_inr

    rates = {str(k).lower(): dict(v) for k, v in (data.get("rates") or {}).items()}
    if settings.rate_telephony_inr_per_min is not None:
        rates.setdefault("telephony/plivo", {"unit": "minute"})
        rates["telephony/plivo"]["inr_per_min"] = settings.rate_telephony_inr_per_min
        rates["telephony/plivo"].pop("usd_per_min", None)

    card = RateCard(usd_inr=usd_inr, rates=rates)
    _card_cache[p] = card
    return card


def reset_rate_card_cache() -> None:
    _card_cache.clear()


def _to_inr(card: RateCard, usd: float | None, inr: float | None) -> Decimal:
    if inr is not None:
        return Decimal(str(inr))
    if usd is not None:
        return Decimal(str(usd)) * Decimal(str(card.usd_inr))
    return Decimal("0")


def _line_cost(
    card: RateCard, line: dict, usage: dict, call_seconds: float
) -> tuple[Decimal, float]:
    """Returns (inr, qty) for one rate line."""
    unit = line.get("unit")
    if unit == "audio_minute":
        minutes = float(usage.get("audio_seconds", 0.0)) / 60.0
        per_min = _to_inr(card, line.get("usd_per_min"), line.get("inr_per_min"))
        return per_min * Decimal(str(minutes)), minutes

    if unit == "tokens":
        tokens_in = int(usage.get("input_tokens", 0))
        cached = min(int(usage.get("cached_input_tokens", 0)), tokens_in)
        tokens_out = int(usage.get("output_tokens", 0))
        in_rate = _to_inr(card, line.get("usd_in_per_1m"), line.get("inr_in_per_1m")) / Decimal(
            1_000_000
        )
        out_rate = _to_inr(card, line.get("usd_out_per_1m"), line.get("inr_out_per_1m")) / Decimal(
            1_000_000
        )
        mult = Decimal(str(line.get("cached_in_multiplier", 1.0)))
        inr = (
            Decimal(tokens_in - cached) * in_rate
            + Decimal(cached) * in_rate * mult
            + Decimal(tokens_out) * out_rate
        )
        return inr, float(tokens_in + tokens_out)

    if unit == "characters":
        chars = int(usage.get("characters", 0))
        if "inr_per_1k_chars" in line:
            rate = Decimal(str(line["inr_per_1k_chars"])) / Decimal(1000)
        else:
            rate = _to_inr(card, line.get("usd_per_1m_chars"), None) / Decimal(1_000_000)
        return Decimal(chars) * rate, float(chars)

    if unit == "minute":
        minutes = float(usage.get("minutes", call_seconds / 60.0))
        per_min = _to_inr(card, line.get("usd_per_min"), line.get("inr_per_min"))
        return per_min * Decimal(str(minutes)), minutes

    return Decimal("0"), 0.0


def compute_cost(
    usage: dict[str, dict],
    call_seconds: float,
    card: RateCard | None = None,
    duration_lines: tuple[str, ...] = ("infra/self",),
) -> tuple[Decimal, dict]:
    """Total ₹ + per-line breakdown.

    duration_lines are minute-unit card entries applied from call duration even when
    absent from usage (telephony for SIP calls, infra amortization for all calls).
    """
    card = card or load_rate_card()
    breakdown: dict[str, dict] = {}
    total = Decimal("0")

    for key, u in usage.items():
        line = card.rates.get(key.lower())
        if line is None:
            log.warning("no rate-card entry for %r — costing ₹0", key)
            breakdown[key] = {"unit": "unknown", "qty": 0.0, "inr": 0.0}
            continue
        inr, qty = _line_cost(card, line, u, call_seconds)
        breakdown[key] = {
            "unit": line.get("unit"),
            "qty": round(qty, 3),
            "inr": float(inr.quantize(_QUANT, ROUND_HALF_UP)),
        }
        total += inr

    for key in duration_lines:
        if key in usage:
            continue
        line = card.rates.get(key)
        if not line or line.get("unit") != "minute":
            continue
        inr, qty = _line_cost(card, line, {}, call_seconds)
        breakdown[key] = {
            "unit": "minute",
            "qty": round(qty, 3),
            "inr": float(inr.quantize(_QUANT, ROUND_HALF_UP)),
        }
        total += inr

    return total.quantize(_QUANT, ROUND_HALF_UP), breakdown
