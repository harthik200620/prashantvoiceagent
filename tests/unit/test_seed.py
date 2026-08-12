from __future__ import annotations

from datetime import date, time

from tests.helpers import apply_sqlite_migrations, load_seed_module, sqlite_url
from voiceagents.db import Database
from voiceagents.db.repositories import agents as agents_repo
from voiceagents.db.repositories import bookings as bookings_repo


async def test_seed_creates_tenant_and_near_capacity_slots(tmp_path):
    url = sqlite_url(tmp_path / "seed.db")
    await apply_sqlite_migrations(url)
    seed = load_seed_module()

    result = await seed.run(url)
    assert result["kb_chunks"] >= 25
    assert result["bookings_added"] == 8
    assert result["embedded"] is False  # keyless

    # idempotent second run
    again = await seed.run(url)
    assert again["bookings_added"] == 0
    assert again["kb_chunks"] == result["kb_chunks"]

    db = Database(url)
    try:
        async with db.session() as s:
            agent = await agents_repo.get_by_ref(s, "spice-route/reception")
            assert agent is not None
            assert len(agent.tools_enabled) == 6
            assert "Ananya" in agent.persona_prompt
            assert agent.provider_config["providers"]["stt"]["provider"] == "sarvam"
            capacity = agent.provider_config["booking"]["capacity_per_slot"]

            today = date.today()
            saturday = seed.next_weekday("saturday", today)
            friday = seed.next_weekday("friday", today)
            client_id = agent.client_id

            sat_1930 = await bookings_repo.seats_booked(s, client_id, saturday, time(19, 35), 30)
            fri_1930 = await bookings_repo.seats_booked(s, client_id, friday, time(19, 35), 30)
        assert sat_1930 == capacity  # Saturday 19:30 is FULL (refusal demo)
        assert fri_1930 == 15  # Friday 19:30 has 5 covers left of 20
    finally:
        await db.dispose()


def test_next_weekday_strictly_future():
    seed = load_seed_module()
    monday = date(2026, 8, 10)
    assert seed.next_weekday("monday", monday) == date(2026, 8, 17)
    assert seed.next_weekday("friday", monday) == date(2026, 8, 14)
