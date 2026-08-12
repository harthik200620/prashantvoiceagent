"""TTS text normalization: ₹/numbers/dates/times/phones → words, en + hi.

Hooked into the agent via TenantAgent.tts_node (streaming) and usable directly
(normalize_text) for tests and one-off strings. Language is detected per clause:
Devanagari present → Hindi rules, else English (right for Latin-script Hinglish).
"""

from collections.abc import AsyncIterable, AsyncIterator

from voiceagents.tts_norm.rules import (
    _flush_point,
    detect_lang,
    normalize_clause,
    split_segments,
)

__all__ = ["detect_lang", "normalize_clause", "normalize_stream", "normalize_text"]


def normalize_text(text: str, lang: str | None = None) -> str:
    """Normalize a complete string (segmented internally, per-clause language)."""
    return "".join(normalize_clause(seg, lang) for seg in split_segments(text))


async def normalize_stream(
    chunks: AsyncIterable[str], lang: str | None = None
) -> AsyncIterator[str]:
    """Normalize an LLM token stream with at most one clause of buffering."""
    buf = ""
    async for chunk in chunks:
        buf += chunk
        while True:
            cut = _flush_point(buf)
            if cut is None:
                break
            seg, buf = buf[:cut], buf[cut:]
            yield normalize_clause(seg, lang)
    if buf:
        yield normalize_clause(buf, lang)
