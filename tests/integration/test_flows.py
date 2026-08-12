"""End-to-end conversation flows through a real AgentSession — keyless.

MockLLM drives scripted tool calls; the tools hit the seeded SQLite tenant;
`session.run(user_input=...)` + the expect API assert the event sequence.
"""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from livekit.agents import AgentSession
from sqlalchemy import select

from tests.helpers import load_seed_module
from voiceagents.agent.agent_config import AgentConfig
from voiceagents.agent.call_state import CallContext
from voiceagents.agent.prompts import IST, build_instructions
from voiceagents.agent.tenant_agent import TenantAgent
from voiceagents.db.models import Booking, Lead
from voiceagents.db.repositories import agents as agents_repo
from voiceagents.db.repositories import calls as calls_repo
from voiceagents.rag import Retriever
from voiceagents.testing import MockLLM, MockTurn
from voiceagents.tools import tools_for


async def start_flow(seeded_db, script: list[MockTurn]):
    """Build state + text-only AgentSession over the seeded tenant."""
    async with seeded_db.session() as s:
        row = await agents_repo.get_by_ref(s, "spice-route/reception")
        assert row is not None
        cfg = AgentConfig.model_validate(row.provider_config or {})
        call = await calls_repo.create(
            s,
            agent_id=row.id,
            client_id=row.client_id,
            room_name="flow-test",
            direction="console",
        )
        state = CallContext(
            call_id=call.id,
            client_id=row.client_id,
            agent_id=row.id,
            client_slug="spice-route",
            agent_slug="reception",
            room_name="flow-test",
            direction="console",
            cfg=cfg,
            tools_enabled=list(row.tools_enabled or []),
            language=row.language,
            db=seeded_db,
            retriever=Retriever(seeded_db, None),
        )
        persona_extra = row.persona_prompt or ""

    session = AgentSession(llm=MockLLM(script), userdata=state)
    from voiceagents.agent.metrics_recorder import MetricsRecorder

    recorder = MetricsRecorder()
    recorder.attach(session)
    state.metrics = recorder
    agent = TenantAgent(
        state=state,
        instructions=build_instructions(cfg, persona_extra=persona_extra),
        tools=tools_for(state.tools_enabled),
    )
    await session.start(agent)
    return session, state


@pytest.fixture
def tomorrow_iso() -> str:
    return (datetime.now(IST).date() + timedelta(days=1)).isoformat()


async def test_menu_question_calls_search_kb(seeded_db):
    session, state = await start_flow(
        seeded_db,
        [
            MockTurn(match="paneer", tool=("search_kb", {"query": "paneer dishes price"})),
            MockTurn(reply="Ji, Paneer Tikka teen sau bees rupaye ka hai."),
        ],
    )
    try:
        result = await session.run(user_input="Aapke paas paneer mein kya hai?")
        result.expect.next_event().is_function_call(name="search_kb")
        output_ev = result.expect.next_event()
        output_ev.is_function_call_output()
        result.expect.next_event().is_message(role="assistant")
        result.expect.no_more_events()

        fnc_out = output_ev.event().item.output
        assert "Paneer Tikka" in fnc_out
        assert "320" in fnc_out
    finally:
        await session.aclose()


async def test_booking_happy_path_writes_row(seeded_db, tomorrow_iso):
    session, state = await start_flow(
        seeded_db,
        [
            MockTurn(
                match="book",
                tool=(
                    "book_table",
                    {
                        "customer_name": "Rahul Verma",
                        "phone": "+91 98765 43210",
                        "party_size": 4,
                        "date": tomorrow_iso,
                        "time_hhmm": "15:00",
                    },
                ),
            ),
            MockTurn(reply="Ho gaya! Aapka table book ho gaya hai."),
        ],
    )
    try:
        result = await session.run(user_input="Please book a table for four tomorrow 3 baje.")
        result.expect.next_event().is_function_call(name="book_table")
        out = result.expect.next_event()
        out.is_function_call_output()
        assert out.event().item.output.startswith("BOOKED. Code SR-")
        assert state.disposition == "booked"

        async with seeded_db.session() as s:
            row = (
                (await s.execute(select(Booking).where(Booking.customer_phone == "9876543210")))
                .scalars()
                .first()
            )
        assert row is not None
        assert row.party_size == 4
        assert row.call_id == state.call_id
    finally:
        await session.aclose()


async def test_full_slot_offers_alternatives_then_waitlist(seeded_db):
    seed = load_seed_module()
    saturday = seed.next_weekday("saturday", datetime.now(IST).date()).isoformat()
    session, state = await start_flow(
        seeded_db,
        [
            MockTurn(
                match="saturday",
                tool=(
                    "book_table",
                    {
                        "customer_name": "Meera",
                        "phone": "9812345678",
                        "party_size": 2,
                        "date": saturday,
                        "time_hhmm": "19:35",
                    },
                ),
            ),
            MockTurn(reply="Woh slot full hai, main alternatives batati hoon."),
            MockTurn(
                match="waitlist",
                tool=(
                    "capture_lead",
                    {
                        "name": "Meera",
                        "phone": "9812345678",
                        "interest": f"waitlist {saturday} 19:30",
                    },
                ),
            ),
            MockTurn(reply="Waitlist par daal diya, team call karegi."),
        ],
    )
    try:
        result = await session.run(user_input="Book for saturday 7:30 pm, two people")
        result.expect.next_event().is_function_call(name="book_table")
        out = result.expect.next_event()
        out.is_function_call_output()
        assert out.event().item.output.startswith("FULL")
        assert "waitlist" in out.event().item.output

        result2 = await session.run(user_input="Ok, waitlist please")
        result2.expect.next_event().is_function_call(name="capture_lead")
        lead_out = result2.expect.next_event()
        lead_out.is_function_call_output()
        assert lead_out.event().item.output.startswith("SAVED")
        assert state.disposition == "lead_captured"

        async with seeded_db.session() as s:
            lead = (
                (await s.execute(select(Lead).where(Lead.phone == "9812345678"))).scalars().first()
            )
        assert lead is not None and "waitlist" in (lead.intent or "")
    finally:
        await session.aclose()


async def test_invalid_phone_returns_error_and_no_row(seeded_db, tomorrow_iso):
    session, state = await start_flow(
        seeded_db,
        [
            MockTurn(
                match="book",
                tool=(
                    "book_table",
                    {
                        "customer_name": "X",
                        "phone": "12345",
                        "party_size": 2,
                        "date": tomorrow_iso,
                        "time_hhmm": "20:00",
                    },
                ),
            ),
            MockTurn(reply="Number theek se bataiye please."),
        ],
    )
    try:
        result = await session.run(user_input="book please")
        result.expect.next_event().is_function_call(name="book_table")
        out = result.expect.next_event()
        out.is_function_call_output()
        assert out.event().item.output.startswith("ERROR: phone")
        assert state.disposition is None

        async with seeded_db.session() as s:
            rows = (
                (await s.execute(select(Booking).where(Booking.customer_name == "X")))
                .scalars()
                .all()
            )
        assert rows == []
    finally:
        await session.aclose()


async def test_transfer_without_sip_degrades_gracefully(seeded_db):
    session, state = await start_flow(
        seeded_db,
        [
            MockTurn(match="manager", tool=("transfer_to_human", {"reason": "caller asked"})),
            MockTurn(reply="Main aapka number note kar leti hoon, team call karegi."),
        ],
    )
    try:
        result = await session.run(user_input="I want to talk to the manager")
        result.expect.next_event().is_function_call(name="transfer_to_human")
        out = result.expect.next_event()
        out.is_function_call_output()
        assert out.event().item.output.startswith("TRANSFER_UNAVAILABLE")
        assert state.disposition == "transfer_requested"
    finally:
        await session.aclose()


async def test_end_call_sets_disposition_and_shuts_down(seeded_db):
    session, state = await start_flow(
        seeded_db,
        [
            MockTurn(match="thank", tool=("end_call", {"reason": "completed"})),
        ],
    )
    try:
        result = await session.run(user_input="Bas, thank you!")
        result.expect.next_event().is_function_call(name="end_call")
        assert state.disposition == "completed"
    finally:
        await session.aclose()


async def test_lookup_booking_by_seeded_phone(seeded_db):
    session, state = await start_flow(
        seeded_db,
        [
            MockTurn(match="booking", tool=("lookup_booking", {"phone": "9876500001"})),
            MockTurn(reply="Mil gayi aapki booking."),
        ],
    )
    try:
        result = await session.run(user_input="Meri booking check karo, number 9876500001")
        result.expect.next_event().is_function_call(name="lookup_booking")
        out = result.expect.next_event()
        out.is_function_call_output()
        assert out.event().item.output.startswith("FOUND: code SR-")
        assert "Sharma" in out.event().item.output
    finally:
        await session.aclose()
