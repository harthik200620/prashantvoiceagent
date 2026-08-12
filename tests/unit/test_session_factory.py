from __future__ import annotations

import pytest
from livekit.agents import AgentSession

from tests.helpers import apply_sqlite_migrations, load_seed_module, sqlite_url
from voiceagents.agent.session_factory import (
    build_call,
    parse_job_metadata,
    resolve_agent_row,
)
from voiceagents.config import reset_settings_cache
from voiceagents.db import Database, set_db
from voiceagents.db.repositories import calls as calls_repo


def test_parse_job_metadata_tolerates_garbage():
    assert parse_job_metadata(None) == {}
    assert parse_job_metadata("") == {}
    assert parse_job_metadata("not json") == {}
    assert parse_job_metadata('["list"]') == {}
    assert parse_job_metadata('{"agent_slug": "a/b"}') == {"agent_slug": "a/b"}


async def test_resolution_precedence(db, tenant):
    client_id, agent_id = tenant
    async with db.session() as s:
        by_id = await resolve_agent_row(
            s, metadata={"agent_id": agent_id}, called_number=None, default_ref="missing/none"
        )
        by_slug = await resolve_agent_row(
            s,
            metadata={"agent_slug": "spice-route/reception"},
            called_number=None,
            default_ref="missing/none",
        )
        by_number = await resolve_agent_row(
            s, metadata={}, called_number="911234567890", default_ref="missing/none"
        )
        by_default = await resolve_agent_row(
            s, metadata={}, called_number=None, default_ref="spice-route/reception"
        )
        nothing = await resolve_agent_row(
            s, metadata={}, called_number=None, default_ref="missing/none"
        )
    assert by_id is not None and by_id.id == agent_id
    assert by_slug is not None and by_slug.id == agent_id
    assert by_number is not None and by_number.id == agent_id
    assert by_default is not None and by_default.id == agent_id
    assert nothing is None


@pytest.fixture
async def seeded_global_db(tmp_path, monkeypatch):
    """Seeded Spice Route on a temp SQLite, installed as the process-global DB."""
    url = sqlite_url(tmp_path / "console.db")
    await apply_sqlite_migrations(url)
    seed = load_seed_module()
    await seed.run(url)
    monkeypatch.setenv("MOCK_PROVIDERS", "always")
    monkeypatch.setenv("DATABASE_URL", url)
    reset_settings_cache()
    database = Database(url)
    set_db(database)
    try:
        yield database
    finally:
        set_db(None)
        await database.dispose()
        reset_settings_cache()


async def test_build_call_console_mode_end_to_end(seeded_global_db):
    session, agent, state = await build_call(None, prewarmed={})

    assert isinstance(session, AgentSession)
    assert state.direction == "console"
    assert state.client_slug == "spice-route"
    assert state.cfg.booking.capacity_per_slot == 20
    assert "Spice Route" in agent.instructions
    assert "TODAY:" in agent.instructions

    async with seeded_global_db.session() as s:
        call = await calls_repo.get(s, state.call_id)
        assert call is not None
        assert call.direction == "console"
        assert call.room_name == "local"
