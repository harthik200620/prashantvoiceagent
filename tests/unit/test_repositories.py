from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from voiceagents.db.repositories import agents, calls, leads, transcripts


async def test_call_lifecycle(db, tenant):
    client_id, agent_id = tenant
    async with db.session() as s:
        call = await calls.create(
            s,
            agent_id=agent_id,
            client_id=client_id,
            room_name="call-test-1",
            direction="console",
            caller_number="+919876543210",
        )
        call_id = call.id

    async with db.session() as s:
        await calls.update(
            s,
            call_id,
            ended_at=datetime.now(UTC),
            duration_s=95,
            disposition="booked",
            summary="Booked a table for 4.",
            cost_inr=Decimal("1.2345"),
            cost_breakdown={"llm": 0.2},
            latency_metrics={"e2e_ms_p50": 850},
        )
        await transcripts.add_rows(
            s,
            call_id,
            [
                {"turn": 0, "role": "assistant", "text": "Namaste!"},
                {"turn": 1, "role": "user", "text": "Table chahiye"},
            ],
        )

    async with db.session() as s:
        row = await calls.get(s, call_id)
        assert row is not None
        assert row.disposition == "booked"
        assert row.duration_s == 95
        assert row.cost_breakdown == {"llm": 0.2}
        assert row.started_at.tzinfo is not None  # aware UTC round-trip
        turns = await transcripts.for_call(s, call_id)
        assert [t.role for t in turns] == ["assistant", "user"]


async def test_agent_lookup_by_ref_and_number(db, tenant):
    client_id, agent_id = tenant
    async with db.session() as s:
        by_full = await agents.get_by_ref(s, "spice-route/reception")
        by_bare = await agents.get_by_ref(s, "reception")
        by_num = await agents.get_by_inbound_number(s, "911234567890")  # SIP strips '+'
        missing = await agents.get_by_ref(s, "spice-route/nope")
    assert by_full is not None and by_full.id == agent_id
    assert by_full.client.slug == "spice-route"  # eager-loaded client
    assert by_bare is not None and by_bare.id == agent_id
    assert by_num is not None and by_num.id == agent_id
    assert missing is None


async def test_lead_create(db, tenant):
    client_id, agent_id = tenant
    async with db.session() as s:
        lead = await leads.create(
            s,
            client_id=client_id,
            agent_id=agent_id,
            name="Rahul",
            phone="9876543210",
            intent="waitlist 20:00",
        )
        assert lead.status == "new"
