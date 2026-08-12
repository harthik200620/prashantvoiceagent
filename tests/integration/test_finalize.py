"""Finalize pipeline: transcripts + metrics + ₹ cost + mock summary, on every exit path."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta

from voiceagents.agent.finalize import finalize_call
from voiceagents.agent.prompts import IST
from voiceagents.db.repositories import calls as calls_repo
from voiceagents.db.repositories import transcripts as transcripts_repo
from voiceagents.testing import MockTurn

from .test_flows import start_flow


def _tomorrow() -> str:
    return (datetime.now(IST).date() + timedelta(days=1)).isoformat()


async def test_finalize_persists_everything(seeded_db):
    session, state = await start_flow(
        seeded_db,
        [
            MockTurn(
                match="book",
                tool=(
                    "book_table",
                    {
                        "customer_name": "Asha Rao",
                        "phone": "9898989898",
                        "party_size": 2,
                        "date": _tomorrow(),
                        "time_hhmm": "13:00",
                    },
                ),
            ),
            MockTurn(reply="Book ho gaya! Code note kar lijiye."),
        ],
    )
    await session.run(user_input="please book a table for two tomorrow 1 baje")
    await asyncio.sleep(1.1)  # ensure duration_s >= 1 so duration-based ₹ lines are non-zero
    await session.aclose()

    await finalize_call(state, session)

    async with seeded_db.session() as s:
        call = await calls_repo.get(s, state.call_id)
        turns = await transcripts_repo.for_call(s, state.call_id)

    assert call is not None
    assert call.ended_at is not None
    assert call.duration_s is not None and call.duration_s >= 1
    assert call.disposition == "booked"
    assert call.cost_inr is not None and float(call.cost_inr) > 0
    assert call.cost_breakdown  # per-line ₹ breakdown present
    assert call.provider_usage is not None
    assert call.latency_metrics is not None and "turns" in call.latency_metrics
    assert call.summary  # mock summary JSON produced a summary string
    roles = [t.role for t in turns]
    assert "user" in roles and "assistant" in roles


async def test_finalize_is_idempotent(seeded_db):
    session, state = await start_flow(seeded_db, [MockTurn(reply="Ji, boliye.")])
    await session.run(user_input="hello")
    await session.aclose()

    await finalize_call(state, session)
    async with seeded_db.session() as s:
        first = len(await transcripts_repo.for_call(s, state.call_id))

    await finalize_call(state, session)  # second call: no-op
    async with seeded_db.session() as s:
        second = len(await transcripts_repo.for_call(s, state.call_id))
    assert first == second and state.finalized


async def test_abnormal_disconnect_gets_summary_disposition(seeded_db):
    """Caller 'hangs up' (no end_call) → finalize still writes; summary fills disposition."""
    session, state = await start_flow(seeded_db, [MockTurn(reply="Namaste, boliye.")])
    await session.run(user_input="hello?")
    await session.aclose()  # simulated hangup — no tool set a disposition

    assert state.disposition is None
    await finalize_call(state, session)

    async with seeded_db.session() as s:
        call = await calls_repo.get(s, state.call_id)
    assert call is not None
    assert call.ended_at is not None
    assert call.disposition == "completed"  # from the mock summary JSON
