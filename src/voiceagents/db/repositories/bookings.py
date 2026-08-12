from __future__ import annotations

import secrets
from datetime import date, time

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from voiceagents.db.models import Booking

ACTIVE_STATUSES = ("tentative", "confirmed")
# unambiguous alphabet for spoken booking codes (no 0/O, 1/I/L)
_CODE_ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"


def make_code(prefix: str = "BK", length: int = 4) -> str:
    body = "".join(secrets.choice(_CODE_ALPHABET) for _ in range(length))
    return f"{prefix}-{body}"


def slot_bounds(at: time, slot_minutes: int) -> tuple[time, time]:
    """Floor a time to its slot window [start, end)."""
    total = at.hour * 60 + at.minute
    start = (total // slot_minutes) * slot_minutes
    end = start + slot_minutes
    end_t = time(23, 59, 59) if end >= 24 * 60 else time(end // 60, end % 60)
    return time(start // 60, start % 60), end_t


async def seats_booked(
    session: AsyncSession, client_id: str, day: date, at: time, slot_minutes: int
) -> int:
    lo, hi = slot_bounds(at, slot_minutes)
    q = select(func.coalesce(func.sum(Booking.party_size), 0)).where(
        Booking.client_id == client_id,
        Booking.booking_date == day,
        Booking.booking_time >= lo,
        Booking.booking_time < hi,
        Booking.status.in_(ACTIVE_STATUSES),
    )
    return int((await session.execute(q)).scalar_one())


async def day_slot_loads(
    session: AsyncSession, client_id: str, day: date, slot_minutes: int
) -> dict[time, int]:
    """Party-size totals per slot for one day (for suggesting alternatives)."""
    q = select(Booking.booking_time, Booking.party_size).where(
        Booking.client_id == client_id,
        Booking.booking_date == day,
        Booking.status.in_(ACTIVE_STATUSES),
    )
    loads: dict[time, int] = {}
    for t, p in (await session.execute(q)).all():
        lo, _ = slot_bounds(t, slot_minutes)
        loads[lo] = loads.get(lo, 0) + p
    return loads


async def create(
    session: AsyncSession,
    *,
    client_id: str,
    agent_id: str | None,
    call_id: str | None,
    customer_name: str,
    customer_phone: str | None,
    party_size: int,
    booking_date: date,
    booking_time: time,
    special_requests: str | None = None,
    code_prefix: str = "BK",
    status: str = "confirmed",
) -> Booking:
    booking = Booking(
        client_id=client_id,
        agent_id=agent_id,
        call_id=call_id,
        code=make_code(code_prefix),
        customer_name=customer_name,
        customer_phone=customer_phone,
        party_size=party_size,
        booking_date=booking_date,
        booking_time=booking_time,
        special_requests=special_requests,
        status=status,
    )
    session.add(booking)
    await session.flush()
    return booking


async def find_by_code(session: AsyncSession, client_id: str, code: str) -> Booking | None:
    q = select(Booking).where(
        Booking.client_id == client_id, func.upper(Booking.code) == code.strip().upper()
    )
    return (await session.execute(q)).scalars().first()


async def find_latest_by_phone(session: AsyncSession, client_id: str, phone: str) -> Booking | None:
    """Most relevant booking for a phone number: next upcoming, else most recent."""
    q = (
        select(Booking)
        .where(
            Booking.client_id == client_id,
            Booking.customer_phone == phone,
            Booking.status.in_(ACTIVE_STATUSES),
        )
        .order_by(Booking.booking_date.desc(), Booking.booking_time.desc())
    )
    rows = list((await session.execute(q)).scalars().all())
    if not rows:
        return None
    today = date.today()
    upcoming = [b for b in rows if b.booking_date >= today]
    return upcoming[-1] if upcoming else rows[0]
