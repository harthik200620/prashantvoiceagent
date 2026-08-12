#!/usr/bin/env python3
"""Seed the Spice Route demo tenant (idempotent; --fresh wipes tenant data first).

Usage:
    uv run python db/seeds/seed.py [--url sqlite+aiosqlite:///./dev.db] [--fresh]
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from datetime import date, time, timedelta
from pathlib import Path

import yaml
from sqlalchemy import delete, select

SEED_DIR = Path(__file__).resolve().parent / "spice_route"

WEEKDAYS = {
    "monday": 0,
    "tuesday": 1,
    "wednesday": 2,
    "thursday": 3,
    "friday": 4,
    "saturday": 5,
    "sunday": 6,
}


def next_weekday(name: str, today: date) -> date:
    """Strictly-future next occurrence of a weekday."""
    target = WEEKDAYS[name.lower()]
    return today + timedelta(days=(target - today.weekday() - 1) % 7 + 1)


async def run(url: str | None = None, fresh: bool = False) -> dict:
    from voiceagents.db import Database
    from voiceagents.db.models import AgentRow, Booking, Client, KbChunk, Lead
    from voiceagents.db.repositories import agents as agents_repo
    from voiceagents.db.repositories import bookings as bookings_repo
    from voiceagents.db.repositories import clients as clients_repo
    from voiceagents.db.repositories import kb as kb_repo
    from voiceagents.rag.embeddings import build_embeddings
    from voiceagents.rag.ingest import ingest_dir

    data = yaml.safe_load((SEED_DIR / "tenant.yaml").read_text(encoding="utf-8"))
    c_spec, a_spec = data["client"], data["agent"]
    persona_prompt = ""
    if a_spec.get("persona_file"):
        persona_prompt = (SEED_DIR / a_spec["persona_file"]).read_text(encoding="utf-8")

    db = Database(url) if url else Database()
    try:
        async with db.session() as s:
            client = await clients_repo.get_by_slug(s, c_spec["slug"])
            if client is None:
                client = Client(
                    name=c_spec["name"],
                    slug=c_spec["slug"],
                    contact_phone=c_spec.get("contact_phone"),
                    billing_rate_inr_per_min=c_spec.get("billing_rate_inr_per_min", 2.0),
                )
                s.add(client)
                await s.flush()
            else:
                client.name = c_spec["name"]
                client.contact_phone = c_spec.get("contact_phone")

            agent = await agents_repo.get_by_ref(s, f"{c_spec['slug']}/{a_spec['slug']}")
            if agent is None:
                agent = AgentRow(client_id=client.id, slug=a_spec["slug"], name=a_spec["name"])
                s.add(agent)
            agent.name = a_spec["name"]
            agent.language = a_spec.get("language", "hinglish")
            agent.persona_prompt = persona_prompt
            agent.provider_config = a_spec.get("provider_config", {})
            agent.tools_enabled = a_spec.get("tools_enabled", [])
            # never clobber values set after go-live with empty seed placeholders
            if a_spec.get("voice_id"):
                agent.voice_id = a_spec["voice_id"]
            if a_spec.get("inbound_number"):
                agent.inbound_number = a_spec["inbound_number"]
            await s.flush()
            client_id, agent_id = client.id, agent.id

        if fresh:
            async with db.session() as s:
                for model in (Booking, Lead, KbChunk):
                    await s.execute(delete(model).where(model.client_id == client_id))

        today = date.today()
        bookings_added = 0
        async with db.session() as s:
            for b in data.get("bookings", []):
                if "next_weekday" in b:
                    day = next_weekday(b["next_weekday"], today)
                else:
                    day = today + timedelta(days=int(b.get("days_ahead", 1)))
                at = time.fromisoformat(b["time"])
                exists = (
                    await s.execute(
                        select(Booking.id).where(
                            Booking.client_id == client_id,
                            Booking.customer_name == b["name"],
                            Booking.booking_date == day,
                            Booking.booking_time == at,
                        )
                    )
                ).first()
                if exists:
                    continue
                await bookings_repo.create(
                    s,
                    client_id=client_id,
                    agent_id=agent_id,
                    call_id=None,
                    customer_name=b["name"],
                    customer_phone=b.get("phone"),
                    party_size=int(b["party_size"]),
                    booking_date=day,
                    booking_time=at,
                    code_prefix="SR",
                )
                bookings_added += 1

        embeddings = build_embeddings()
        ingest_results = await ingest_dir(db, client_id, SEED_DIR / "kb", embeddings)
        async with db.session() as s:
            chunk_count = await kb_repo.count_for_client(s, client_id)

        return {
            "client_id": client_id,
            "agent_id": agent_id,
            "bookings_added": bookings_added,
            "kb_chunks": chunk_count,
            "kb_files": {k: v for k, v in ingest_results.items()},
            "embedded": embeddings is not None,
        }
    finally:
        await db.dispose()


async def _main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=None)
    parser.add_argument("--fresh", action="store_true", help="wipe tenant bookings/leads/KB first")
    args = parser.parse_args()
    result = await run(args.url, args.fresh)
    mode = "with Gemini embeddings" if result["embedded"] else "lexical-only (no GOOGLE_API_KEY)"
    print(
        f"seeded Spice Route: {result['kb_chunks']} KB chunks ({mode}), "
        f"+{result['bookings_added']} bookings"
    )
    for source, (ins, dele) in result["kb_files"].items():
        print(f"  {source}: +{ins} / -{dele}")


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(_main())
