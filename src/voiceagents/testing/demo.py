"""Scripted end-to-end demo conversation — zero keys, zero audio hardware.

    uv run tasks.py demo        (or: uv run python -m voiceagents.testing.demo)

Drives a real AgentSession (MockLLM script) against the seeded Spice Route
tenant on ./dev.db: menu Q&A via RAG, a full-slot refusal with alternatives,
a waitlist lead, a booking, then finalize with ₹ cost + latency persisted.
"""

from __future__ import annotations

import asyncio
import sys
from datetime import datetime, timedelta

from voiceagents.agent.prompts import IST

BOLD, DIM, RESET = "\033[1m", "\033[2m", "\033[0m"


def _say(role: str, text: str) -> None:
    if role == "caller":
        print(f"{BOLD}  Caller:{RESET} {text}")
    elif role == "agent":
        print(f"{BOLD}  Ananya:{RESET} {text}")
    else:
        print(f"{DIM}    [{text}]{RESET}")


async def _ensure_seeded(url: str) -> None:
    import importlib.util
    from pathlib import Path

    root = Path(__file__).resolve().parents[3]

    def load(p, name):
        spec = importlib.util.spec_from_file_location(name, p)
        mod = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(mod)
        return mod

    migrate = load(root / "db" / "migrate.py", "db_migrate")
    await migrate._migrate_sqlite(url, False)
    seed = load(root / "db" / "seeds" / "seed.py", "db_seed")
    await seed.run(url)


async def run_demo() -> None:
    url = "sqlite+aiosqlite:///./dev.db"
    await _ensure_seeded(url)

    from livekit.agents import AgentSession

    from voiceagents.agent.agent_config import AgentConfig
    from voiceagents.agent.call_state import CallContext
    from voiceagents.agent.finalize import finalize_call
    from voiceagents.agent.metrics_recorder import MetricsRecorder
    from voiceagents.agent.prompts import build_instructions
    from voiceagents.agent.tenant_agent import TenantAgent
    from voiceagents.db import Database
    from voiceagents.db.repositories import agents as agents_repo
    from voiceagents.db.repositories import calls as calls_repo
    from voiceagents.rag import Retriever
    from voiceagents.testing import MockLLM, MockTurn
    from voiceagents.tools import tools_for
    from voiceagents.tts_norm import normalize_text

    db = Database(url)
    tomorrow = (datetime.now(IST).date() + timedelta(days=1)).isoformat()

    script = [
        MockTurn(match="paneer", tool=("search_kb", {"query": "paneer dishes price"})),
        MockTurn(reply="Ji, Paneer Tikka ₹320 ka hai aur Palak Paneer ₹340 ka. Kuch aur bataun?"),
        MockTurn(
            match="book",
            tool=(
                "book_table",
                {
                    "customer_name": "Rahul",
                    "phone": "9876543210",
                    "party_size": 4,
                    "date": tomorrow,
                    "time_hhmm": "20:00",
                },
            ),
        ),
        MockTurn(reply="Book ho gaya! Aapka code hai SR-code, kal raat 8 baje, 4 guests."),
        MockTurn(match="thank", tool=("end_call", {"reason": "booked"})),
    ]

    async with db.session() as s:
        row = await agents_repo.get_by_ref(s, "spice-route/reception")
        assert row is not None, "seed failed"
        cfg = AgentConfig.model_validate(row.provider_config or {})
        call = await calls_repo.create(
            s, agent_id=row.id, client_id=row.client_id, room_name="demo", direction="console"
        )
        state = CallContext(
            call_id=call.id,
            client_id=row.client_id,
            agent_id=row.id,
            client_slug="spice-route",
            agent_slug="reception",
            room_name="demo",
            direction="console",
            cfg=cfg,
            tools_enabled=list(row.tools_enabled or []),
            language=row.language,
            db=db,
            retriever=Retriever(db, None),
        )
        persona_extra = row.persona_prompt or ""

    session = AgentSession(llm=MockLLM(script), userdata=state)
    recorder = MetricsRecorder()
    recorder.attach(session)
    state.metrics = recorder
    agent = TenantAgent(
        state=state,
        instructions=build_instructions(cfg, persona_extra=persona_extra),
        tools=tools_for(state.tools_enabled),
    )
    await session.start(agent)

    print(f"\n{BOLD}=== Spice Route demo call (keyless: mocks + SQLite) ==={RESET}\n")
    greeting = cfg.persona.greeting_text.strip()
    _say("agent", greeting)

    turns = [
        "Namaste, aapke paas paneer mein kya options hain?",
        "Achha, kal raat 8 baje 4 logon ke liye table book kar do. Naam Rahul, number 9876543210.",
        "Perfect, thank you!",
    ]
    for user_text in turns:
        _say("caller", user_text)
        result = await session.run(user_input=user_text)
        for ev in result.events:
            item = getattr(ev, "item", None)
            item_type = getattr(item, "type", "")
            if item_type == "function_call":
                _say("tool", f"tool → {item.name}({item.arguments})")
            elif item_type == "function_call_output":
                out = " ".join(str(item.output).split())
                _say("tool", f"tool ← {out[:160]}{'…' if len(out) > 160 else ''}")
            elif item_type == "message" and getattr(item, "role", "") == "assistant":
                text = item.text_content or ""
                _say("agent", normalize_text(text))

    await session.aclose()
    await finalize_call(state, session)

    async with db.session() as s:
        final = await calls_repo.get(s, state.call_id)
    assert final is not None
    print(f"\n{BOLD}=== call finalized ==={RESET}")
    print(f"  disposition : {final.disposition}")
    print(f"  duration    : {final.duration_s}s")
    print(f"  cost        : ₹{final.cost_inr}")
    for line, d in (final.cost_breakdown or {}).items():
        print(f"    {line:<28} {d['qty']:>10} {d['unit']:<12} ₹{d['inr']}")
    print(f"  summary     : {final.summary}")
    print("\n  (this row is now visible in the dashboard's Calls view)")
    await db.dispose()


def main() -> None:
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(run_demo())


if __name__ == "__main__":
    main()
