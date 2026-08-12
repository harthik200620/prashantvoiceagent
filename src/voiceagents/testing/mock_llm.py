"""Deterministic scripted LLM against the real livekit base classes.

Script entries are consumed IN ORDER; each fires once. An entry with match=None
matches any input, so tool-call → follow-up-reply pairs stay deterministic:

    [MockTurn(match="paneer", tool=("search_kb", {"query": "paneer"})),
     MockTurn(reply="Paneer Tikka teen sau bees rupaye ka hai.")]

Every response ends with a CompletionUsage chunk so the ₹ cost path is testable
without any API key.
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass

from livekit.agents import llm

from voiceagents.testing._compat import DEFAULT_API_CONNECT_OPTIONS, shortuuid

DEFAULT_REPLY = "Theek hai, main madad karti hoon."
DEFAULT_SUMMARY_JSON = json.dumps(
    {"summary": "Mock call: caller interacted with the demo agent.", "disposition": "completed"}
)


@dataclass
class MockTurn:
    match: str | None = None  # lowercase substring matched against the last user message
    reply: str | None = None
    tool: tuple[str, dict] | None = None  # (tool_name, args)


def _last_user_text(chat_ctx) -> str:
    for item in reversed(list(getattr(chat_ctx, "items", []) or [])):
        if getattr(item, "role", None) != "user":
            continue
        text = getattr(item, "text_content", None)
        if text:
            return text
        content = getattr(item, "content", None)
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            return " ".join(str(c) for c in content if isinstance(c, str))
    return ""


class MockLLM(llm.LLM):
    def __init__(
        self,
        script: list[MockTurn] | None = None,
        *,
        default_reply: str = DEFAULT_REPLY,
        chunk_delay_s: float = 0.003,
    ) -> None:
        super().__init__()
        self._script = list(script or [])
        self._cursor = 0
        self._default_reply = default_reply
        self._chunk_delay_s = chunk_delay_s
        self.seen_inputs: list[str] = []

    @property
    def model(self) -> str:
        return "mock-llm"

    def next_turn(self, user_text: str) -> MockTurn:
        low = user_text.lower()
        while self._cursor < len(self._script):
            turn = self._script[self._cursor]
            if turn.match is None or turn.match.lower() in low:
                self._cursor += 1
                return turn
            # scripted entry doesn't match this input: fall through to default
            break
        if "summary" in low and "disposition" in low:
            # finalize's post-call summarization prompt in mock mode
            return MockTurn(reply=DEFAULT_SUMMARY_JSON)
        return MockTurn(reply=self._default_reply)

    def chat(
        self,
        *,
        chat_ctx,
        tools=None,
        conn_options=DEFAULT_API_CONNECT_OPTIONS,
        **_kwargs,
    ) -> MockLLMStream:
        return MockLLMStream(self, chat_ctx=chat_ctx, tools=tools or [], conn_options=conn_options)


class MockLLMStream(llm.LLMStream):
    def __init__(self, mock: MockLLM, *, chat_ctx, tools, conn_options) -> None:
        super().__init__(mock, chat_ctx=chat_ctx, tools=tools, conn_options=conn_options)
        self._mock = mock

    async def _run(self) -> None:
        user_text = _last_user_text(self._chat_ctx)
        self._mock.seen_inputs.append(user_text)
        turn = self._mock.next_turn(user_text)
        rid = shortuuid("mockllm_")

        completion_chars = 0
        if turn.tool is not None:
            name, args = turn.tool
            self._event_ch.send_nowait(
                llm.ChatChunk(
                    id=rid,
                    delta=llm.ChoiceDelta(
                        role="assistant",
                        tool_calls=[
                            llm.FunctionToolCall(
                                name=name,
                                arguments=json.dumps(args),
                                call_id=shortuuid("call_"),
                            )
                        ],
                    ),
                )
            )
        if turn.reply:
            words = turn.reply.split(" ")
            for i, word in enumerate(words):
                text = word + (" " if i < len(words) - 1 else "")
                completion_chars += len(text)
                self._event_ch.send_nowait(
                    llm.ChatChunk(id=rid, delta=llm.ChoiceDelta(role="assistant", content=text))
                )
                if self._mock._chunk_delay_s:
                    await asyncio.sleep(self._mock._chunk_delay_s)

        prompt_tokens = max(
            1, sum(len(str(getattr(i, "content", ""))) for i in self._chat_ctx.items) // 4
        )
        completion_tokens = max(1, completion_chars // 4)
        self._event_ch.send_nowait(
            llm.ChatChunk(
                id=rid,
                usage=llm.CompletionUsage(
                    completion_tokens=completion_tokens,
                    prompt_tokens=prompt_tokens,
                    prompt_cached_tokens=0,
                    total_tokens=prompt_tokens + completion_tokens,
                ),
            )
        )
