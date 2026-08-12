"""Mock STT: an RMS gate over incoming frames; after ~0.6 s of 'speech' followed
by ~0.5 s of silence it emits the NEXT scripted line as a final transcript.
Used by the keyless console demo lane (mic in → scripted words out).
"""

from __future__ import annotations

import math
from array import array

from livekit.agents import stt

from voiceagents.testing._compat import DEFAULT_API_CONNECT_OPTIONS, NOT_GIVEN, shortuuid

DEFAULT_SCRIPT = [
    "Aapke paas paneer mein kya options hain?",
    "Table book karna hai kal shaam ko.",
    "Bas, thank you!",
]


class MockSTT(stt.STT):
    def __init__(
        self,
        script: list[str] | None = None,
        *,
        language: str = "hi-IN",
        rms_threshold: int = 700,
        min_speech_s: float = 0.5,
        min_silence_s: float = 0.5,
    ) -> None:
        super().__init__(capabilities=stt.STTCapabilities(streaming=True, interim_results=False))
        self._script = list(script or DEFAULT_SCRIPT)
        self._idx = 0
        self._language = language
        self._rms_threshold = rms_threshold
        self._min_speech_s = min_speech_s
        self._min_silence_s = min_silence_s

    @property
    def model(self) -> str:
        return "mock-stt"

    def next_line(self) -> str:
        line = self._script[self._idx % len(self._script)]
        self._idx += 1
        return line

    def _final_event(self, text: str) -> stt.SpeechEvent:
        return stt.SpeechEvent(
            type=stt.SpeechEventType.FINAL_TRANSCRIPT,
            request_id=shortuuid("mockstt_"),
            alternatives=[stt.SpeechData(language=self._language, text=text)],
        )

    async def _recognize_impl(
        self, buffer, *, language=NOT_GIVEN, conn_options=DEFAULT_API_CONNECT_OPTIONS, **_kw
    ) -> stt.SpeechEvent:
        return self._final_event(self.next_line())

    def stream(
        self, *, language=NOT_GIVEN, conn_options=DEFAULT_API_CONNECT_OPTIONS, **_kwargs
    ) -> MockRecognizeStream:
        return MockRecognizeStream(stt=self, conn_options=conn_options)


class MockRecognizeStream(stt.RecognizeStream):
    async def _run(self) -> None:
        mock: MockSTT = self._stt  # type: ignore[assignment]
        speech_s = 0.0
        silence_s = 0.0
        speaking = False

        async for item in self._input_ch:
            if isinstance(item, self._FlushSentinel):
                continue
            frame = item
            samples = array("h")
            samples.frombytes(bytes(frame.data))
            if not samples:
                continue
            rms = math.sqrt(sum(s * s for s in samples) / len(samples))
            frame_s = frame.samples_per_channel / frame.sample_rate

            if rms >= mock._rms_threshold:
                speech_s += frame_s
                silence_s = 0.0
                if not speaking and speech_s >= 0.15:
                    speaking = True
                    self._event_ch.send_nowait(
                        stt.SpeechEvent(
                            type=stt.SpeechEventType.START_OF_SPEECH,
                            request_id=shortuuid("mockstt_"),
                        )
                    )
            else:
                silence_s += frame_s
                if speaking and silence_s >= mock._min_silence_s:
                    if speech_s >= mock._min_speech_s:
                        self._event_ch.send_nowait(mock._final_event(mock.next_line()))
                    self._event_ch.send_nowait(
                        stt.SpeechEvent(
                            type=stt.SpeechEventType.END_OF_SPEECH,
                            request_id=shortuuid("mockstt_"),
                        )
                    )
                    speaking = False
                    speech_s = 0.0
