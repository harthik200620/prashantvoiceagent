from __future__ import annotations

from datetime import date as date_cls
from datetime import datetime, time, timedelta

from livekit.agents import RunContext, function_tool

from voiceagents.agent.call_state import CallContext
from voiceagents.agent.prompts import IST
from voiceagents.db.repositories import bookings as bookings_repo
from voiceagents.tools import register
from voiceagents.tools._common import PHONE_RE, clean_phone, code_prefix, say_filler

# without an open-hours model we clamp suggested alternatives to plausible service hours
_SUGGEST_MIN, _SUGGEST_MAX = 11 * 60, 22 * 60 + 30


async def _free_alternatives(s, state: CallContext, day, at: time, party_size: int) -> list[str]:
    b = state.cfg.booking
    loads = await bookings_repo.day_slot_loads(s, state.client_id, day, b.slot_minutes)
    lo, _ = bookings_repo.slot_bounds(at, b.slot_minutes)
    base = lo.hour * 60 + lo.minute
    out: list[str] = []
    for off in (-1, 1, -2, 2, 3):
        minutes = base + off * b.slot_minutes
        if not (_SUGGEST_MIN <= minutes <= _SUGGEST_MAX):
            continue
        slot = time(minutes // 60, minutes % 60)
        if loads.get(slot, 0) + party_size <= b.capacity_per_slot:
            out.append(slot.strftime("%H:%M"))
        if len(out) == 2:
            break
    return out


@register("book_table")
@function_tool
async def book_table(
    context: RunContext[CallContext],
    customer_name: str,
    phone: str,
    party_size: int,
    date: str,
    time_hhmm: str,
    special_requests: str = "",
) -> str:
    """Book a table once you have ALL of: caller name, 10-digit phone (repeated back),
    party size, date and time.

    Args:
        customer_name: caller's name.
        phone: 10-digit Indian mobile number.
        party_size: number of guests.
        date: YYYY-MM-DD (resolve "kal"/"tomorrow"/weekdays from TODAY yourself).
        time_hhmm: HH:MM in 24-hour time.
        special_requests: optional (window seat, birthday, Jain food, etc).
    """
    state = context.userdata
    b = state.cfg.booking

    digits = clean_phone(phone)
    if not PHONE_RE.match(digits):
        return "ERROR: phone must be a valid 10-digit Indian mobile. Ask the caller to repeat it."
    try:
        day = date_cls.fromisoformat(date.strip())
        at = time.fromisoformat(time_hhmm.strip())
    except ValueError:
        return "ERROR: date must be YYYY-MM-DD and time HH:MM (24-hour). Recompute from TODAY and retry."
    if party_size < 1:
        return "ERROR: party size must be at least 1."
    if party_size > b.max_party_size:
        return (
            f"LARGE_PARTY: bookings above {b.max_party_size} guests go to the banquet team. "
            "Offer to note their details via capture_lead with interest 'large party'."
        )
    today = datetime.now(IST).date()
    if day < today:
        return "ERROR: that date is in the past. Confirm the date with the caller."
    if day > today + timedelta(days=b.advance_days):
        return (
            f"ERROR: bookings open only {b.advance_days} days ahead. "
            "Offer the caller a closer date."
        )

    say_filler(context, state)
    async with state.db.session() as s:
        seats = await bookings_repo.seats_booked(s, state.client_id, day, at, b.slot_minutes)
        if seats + party_size > b.capacity_per_slot:
            alternatives = await _free_alternatives(s, state, day, at, party_size)
            alt = ", ".join(alternatives) if alternatives else "none nearby"
            return (
                f"FULL: that slot cannot take {party_size} more guests. "
                f"Free nearby slots: {alt}. Offer these, or the waitlist via capture_lead."
            )
        booking = await bookings_repo.create(
            s,
            client_id=state.client_id,
            agent_id=state.agent_id,
            call_id=state.call_id,
            customer_name=customer_name.strip(),
            customer_phone=digits,
            party_size=party_size,
            booking_date=day,
            booking_time=at,
            special_requests=special_requests.strip() or None,
            code_prefix=code_prefix(state),
        )
        code = booking.code

    state.disposition = "booked"
    return (
        f"BOOKED. Code {code}, {customer_name.strip()}, {party_size} guests, "
        f"{day.isoformat()} at {at.strftime('%H:%M')}. Read the code back to the caller."
    )


@register("lookup_booking")
@function_tool
async def lookup_booking(
    context: RunContext[CallContext], phone: str = "", booking_code: str = ""
) -> str:
    """Find an existing booking by its code (like SR-7K2M) or the phone number it was made with.

    Args:
        phone: 10-digit phone used for the booking (optional).
        booking_code: the booking code, if the caller has it (optional).
    """
    state = context.userdata
    if not phone and not booking_code:
        return "ERROR: ask the caller for their booking code or the phone number they booked with."
    async with state.db.session() as s:
        booking = None
        if booking_code:
            booking = await bookings_repo.find_by_code(s, state.client_id, booking_code)
        if booking is None and phone:
            booking = await bookings_repo.find_latest_by_phone(
                s, state.client_id, clean_phone(phone)
            )
    if booking is None:
        return "NOT_FOUND. Confirm the code or phone digits with the caller and retry once."
    return (
        f"FOUND: code {booking.code}, {booking.customer_name}, {booking.party_size} guests, "
        f"{booking.booking_date.isoformat()} at {booking.booking_time.strftime('%H:%M')}, "
        f"status {booking.status}."
    )
