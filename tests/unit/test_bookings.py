from __future__ import annotations

from datetime import date, time

from voiceagents.db.repositories import bookings


def test_slot_bounds_floor():
    assert bookings.slot_bounds(time(19, 45), 30) == (time(19, 30), time(20, 0))
    assert bookings.slot_bounds(time(19, 30), 30) == (time(19, 30), time(20, 0))
    assert bookings.slot_bounds(time(23, 45), 30) == (time(23, 30), time(23, 59, 59))


def test_make_code_unambiguous():
    code = bookings.make_code("SR")
    assert code.startswith("SR-") and len(code) == 7
    assert not any(c in code[3:] for c in "01OIL")


async def test_capacity_accounting(db, tenant):
    client_id, agent_id = tenant
    day = date(2026, 8, 14)

    async with db.session() as s:
        await bookings.create(
            s,
            client_id=client_id,
            agent_id=agent_id,
            call_id=None,
            customer_name="A",
            customer_phone="9876543210",
            party_size=4,
            booking_date=day,
            booking_time=time(19, 30),
            code_prefix="SR",
        )
        await bookings.create(
            s,
            client_id=client_id,
            agent_id=agent_id,
            call_id=None,
            customer_name="B",
            customer_phone="9876500000",
            party_size=3,
            booking_date=day,
            booking_time=time(19, 45),
            code_prefix="SR",  # same slot as 19:30
        )
        await bookings.create(
            s,
            client_id=client_id,
            agent_id=agent_id,
            call_id=None,
            customer_name="C",
            customer_phone="9876511111",
            party_size=2,
            booking_date=day,
            booking_time=time(21, 0),
            code_prefix="SR",
            status="cancelled",  # must not count
        )

    async with db.session() as s:
        assert await bookings.seats_booked(s, client_id, day, time(19, 40), 30) == 7
        assert await bookings.seats_booked(s, client_id, day, time(21, 5), 30) == 0
        loads = await bookings.day_slot_loads(s, client_id, day, 30)
    assert loads == {time(19, 30): 7}


async def test_find_by_code_and_phone(db, tenant):
    client_id, agent_id = tenant
    async with db.session() as s:
        b = await bookings.create(
            s,
            client_id=client_id,
            agent_id=agent_id,
            call_id=None,
            customer_name="Meera",
            customer_phone="9812345678",
            party_size=2,
            booking_date=date(2099, 1, 1),
            booking_time=time(20, 0),
            code_prefix="SR",
        )
        code = b.code

    async with db.session() as s:
        assert code is not None
        by_code = await bookings.find_by_code(s, client_id, code.lower())  # case-insensitive
        by_phone = await bookings.find_latest_by_phone(s, client_id, "9812345678")
        nothing = await bookings.find_by_code(s, client_id, "SR-ZZZZ")
    assert by_code is not None and by_code.customer_name == "Meera"
    assert by_phone is not None and by_phone.id == by_code.id
    assert nothing is None
