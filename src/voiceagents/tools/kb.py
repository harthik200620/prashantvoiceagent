from __future__ import annotations

from livekit.agents import RunContext, function_tool

from voiceagents.agent.call_state import CallContext
from voiceagents.rag.retriever import format_results
from voiceagents.tools import register


@register("search_kb")
@function_tool
async def search_kb(context: RunContext[CallContext], query: str) -> str:
    """Search the restaurant's menu, prices, timings, address, policies and FAQ.
    ALWAYS call this before stating any fact about the business — never answer
    menu or price questions from memory.

    Args:
        query: what the caller wants to know, e.g. "paneer dishes price" or "parking".
    """
    state = context.userdata
    results = await state.retriever.search(state.client_id, query, k=3)
    if not results:
        return (
            "NO_RESULTS. Tell the caller you will get this confirmed by the restaurant, "
            "and offer to note their number for a callback (capture_lead)."
        )
    return format_results(results)
