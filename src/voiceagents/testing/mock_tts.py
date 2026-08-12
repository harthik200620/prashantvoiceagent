"""Mock TTS: emits a quiet sine tone sized to the text (~50 ms/word) and records
every synthesized string so tests can assert the normalizer ran before speech.
"""

from __future__ import annotations

import math
from array import array

from livekit.agents import tts

from voiceagents.testing._compat import DEFAULT_API_CONNECT_OPTIONS, shortuuid


class MockTTS(tts.TTS):
    def __init__(self, *, sample_rate: int = 24000, seconds_per_word: float = 0.05) -> None:
        super().__init__(
            capabilities=tts.TTSCapabilities(streaming=False),
            sample_rate=sample_rate,
            num_channels=1,
        )
        self._seconds_per_word = seconds_per_word
        self.synthesized: list[str] = []

    @property
    def model(self) -> str:
        return "mock-tts"

    def synthesize(
        self, text: str, *, conn_options=DEFAULT_API_CONNECT_OPTIONS, **_kwargs
    ) -> MockChunkedStream:
        return MockChunkedStream(tts=self, input_text=text, conn_options=conn_options)


class MockChunkedStream(tts.ChunkedStream):
    async def _run(self, output_emitter: tts.AudioEmitter) -> None:
        mock: MockTTS = self._tts  # type: ignore[assignment]
        text = self.input_text
        mock.synthesized.append(text)

        sample_rate = mock.sample_rate
        output_emitter.initialize(
            request_id=shortuuid("mocktts_"),
            sample_rate=sample_rate,
            num_channels=1,
            mime_type="audio/pcm",
        )
        words = max(1, len(text.split()))
        duration_s = max(0.3, mock._seconds_per_word * words)
        total = int(sample_rate * duration_s)
        amplitude = 6000
        freq = 440.0
        pcm = array(
            "h",
            (
                int(amplitude * math.sin(2 * math.pi * freq * (i / sample_rate)))
                for i in range(total)
            ),
        )
        output_emitter.push(pcm.tobytes())
        output_emitter.flush()
