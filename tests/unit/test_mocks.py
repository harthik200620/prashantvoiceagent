from __future__ import annotations

from livekit import rtc
from livekit.agents import llm as lk_llm

from voiceagents.testing import MockLLM, MockSTT, MockTTS, MockTurn


def _ctx_with_user(text: str) -> lk_llm.ChatContext:
    ctx = lk_llm.ChatContext.empty()
    ctx.add_message(role="user", content=text)
    return ctx


async def test_mock_llm_streams_tool_call_then_reply_then_usage():
    mock = MockLLM(
        [
            MockTurn(match="paneer", tool=("search_kb", {"query": "paneer"})),
            MockTurn(reply="Paneer Tikka teen sau bees rupaye ka hai."),
        ]
    )

    stream = mock.chat(chat_ctx=_ctx_with_user("Aapke paas paneer hai?"))
    chunks = [c async for c in stream]
    await stream.aclose()

    tool_chunks = [c for c in chunks if c.delta and c.delta.tool_calls]
    usage_chunks = [c for c in chunks if c.usage]
    assert len(tool_chunks) == 1
    assert tool_chunks[0].delta.tool_calls[0].name == "search_kb"
    assert usage_chunks and usage_chunks[-1].usage.total_tokens > 0

    # follow-up consumes the next scripted entry (match=None)
    stream2 = mock.chat(chat_ctx=_ctx_with_user("(tool result) batao"))
    chunks2 = [c async for c in stream2]
    await stream2.aclose()
    text = "".join(c.delta.content for c in chunks2 if c.delta and c.delta.content)
    assert "teen sau bees" in text


async def test_mock_llm_finalize_prompt_returns_summary_json():
    mock = MockLLM()
    stream = mock.chat(
        chat_ctx=_ctx_with_user("Write a summary and disposition as JSON for this call.")
    )
    chunks = [c async for c in stream]
    await stream.aclose()
    text = "".join(c.delta.content for c in chunks if c.delta and c.delta.content)
    assert '"disposition"' in text


async def test_mock_tts_emits_audio_and_captures_text():
    mock = MockTTS()
    stream = mock.synthesize("Namaste! Aapka table book ho gaya.")
    frames: list[rtc.AudioFrame] = []
    async for ev in stream:
        frames.append(ev.frame)
    await stream.aclose()

    assert mock.synthesized == ["Namaste! Aapka table book ho gaya."]
    total_s = sum(f.samples_per_channel / f.sample_rate for f in frames)
    assert total_s > 0.2


async def test_mock_stt_batch_recognize_pops_script():
    mock = MockSTT(["pehla", "doosra"])
    frame = rtc.AudioFrame(
        data=b"\x00\x00" * 480, sample_rate=48000, num_channels=1, samples_per_channel=480
    )
    ev1 = await mock.recognize(buffer=frame)
    ev2 = await mock.recognize(buffer=frame)
    assert ev1.alternatives[0].text == "pehla"
    assert ev2.alternatives[0].text == "doosra"
    assert ev1.alternatives[0].language == "hi-IN"
