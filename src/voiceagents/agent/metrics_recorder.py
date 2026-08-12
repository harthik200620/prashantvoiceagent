"""Per-call latency + provider-usage aggregation from AgentSession events.

Primary sources (verified against livekit-agents 1.6.9):
  conversation_item_added  -> item.metrics (MetricsReport): end_of_turn_delay,
                              transcription_delay, llm_node_ttft, tts_node_ttfb,
                              e2e_latency, playback_latency   [seconds]
  session_usage_updated    -> usage.model_usage: cumulative per provider/model
                              (tokens / audio seconds / characters)
"""

from __future__ import annotations

import statistics

import structlog

log = structlog.get_logger(__name__)

_TURN_FIELDS = (
    "end_of_turn_delay",
    "transcription_delay",
    "llm_node_ttft",
    "tts_node_ttfb",
    "e2e_latency",
    "playback_latency",
)

_FIELD_TO_COLUMN = {
    "end_of_turn_delay": "eou_ms",
    "transcription_delay": "stt_ms",
    "llm_node_ttft": "llm_ttft_ms",
    "tts_node_ttfb": "tts_ttfb_ms",
    "e2e_latency": "e2e_ms",
    "playback_latency": "playback_ms",
}


class MetricsRecorder:
    def __init__(self) -> None:
        self.turns: list[dict] = []
        self._model_usage: list = []

    def attach(self, session) -> None:
        session.on("conversation_item_added", self._on_item)
        session.on("session_usage_updated", self._on_usage)

    # -- event handlers (must be sync) --------------------------------------

    def _on_item(self, ev) -> None:
        try:
            item = ev.item
            if getattr(item, "role", None) != "assistant":
                return
            metrics = getattr(item, "metrics", None)
            if not metrics:
                return
            turn = {k: metrics.get(k) for k in _TURN_FIELDS}
            if any(v is not None for v in turn.values()):
                self.turns.append(turn)
        except Exception:
            log.warning("failed to record turn metrics", exc_info=True)

    def _on_usage(self, ev) -> None:
        try:
            self._model_usage = list(ev.usage.model_usage)  # cumulative snapshot
        except Exception:
            log.warning("failed to record usage", exc_info=True)

    # -- outputs -------------------------------------------------------------

    def usage_for_costing(self) -> dict[str, dict]:
        """Normalize model_usage into the metering shape keyed provider/model."""
        out: dict[str, dict] = {}
        for u in self._model_usage:
            model = (getattr(u, "model", "") or "unknown").lower()
            provider = (getattr(u, "provider", "") or "").lower()
            if not provider or provider == "unknown":
                provider = "mock" if "mock" in model else "unknown"
            key = f"{provider}/{model}"
            entry = out.setdefault(key, {})
            if getattr(u, "characters_count", None) is not None:  # TTS
                entry["characters"] = entry.get("characters", 0) + int(u.characters_count or 0)
            elif getattr(u, "audio_duration", None) is not None:  # STT
                entry["audio_seconds"] = entry.get("audio_seconds", 0.0) + float(
                    u.audio_duration or 0.0
                )
            else:  # LLM
                entry["input_tokens"] = entry.get("input_tokens", 0) + int(
                    getattr(u, "input_tokens", 0) or 0
                )
                entry["cached_input_tokens"] = entry.get("cached_input_tokens", 0) + int(
                    getattr(u, "input_cached_tokens", 0) or 0
                )
                entry["output_tokens"] = entry.get("output_tokens", 0) + int(
                    getattr(u, "output_tokens", 0) or 0
                )
        return out

    def latency_summary(self) -> dict:
        """p50/max per stage in ms + raw per-turn list (for the dashboard)."""
        summary: dict = {"turns": len(self.turns)}
        per_turn_ms: list[dict] = []
        for turn in self.turns:
            per_turn_ms.append(
                {
                    _FIELD_TO_COLUMN[k]: round(v * 1000)
                    for k, v in turn.items()
                    if v is not None and k in _FIELD_TO_COLUMN
                }
            )
        summary["per_turn"] = per_turn_ms
        for field, column in _FIELD_TO_COLUMN.items():
            values = [t[field] for t in self.turns if t.get(field) is not None]
            if values:
                summary[f"{column}_p50"] = round(statistics.median(values) * 1000)
                summary[f"{column}_max"] = round(max(values) * 1000)
        return summary
