from __future__ import annotations

import pytest

from tests.helpers import apply_sqlite_migrations, sqlite_url


@pytest.fixture
async def db(tmp_path):
    """A migrated, throwaway SQLite Database."""
    from voiceagents.db import Database

    url = sqlite_url(tmp_path / "test.db")
    await apply_sqlite_migrations(url)
    database = Database(url)
    try:
        yield database
    finally:
        await database.dispose()


@pytest.fixture
async def seeded_db(tmp_path):
    """A migrated + Spice-Route-seeded throwaway SQLite Database."""
    from tests.helpers import load_seed_module
    from voiceagents.db import Database

    url = sqlite_url(tmp_path / "seeded.db")
    await apply_sqlite_migrations(url)
    await load_seed_module().run(url)
    database = Database(url)
    try:
        yield database
    finally:
        await database.dispose()


@pytest.fixture
async def tenant(db):
    """A seeded (client_id, agent_id) pair on the db fixture."""
    from voiceagents.db.models import AgentRow, Client

    async with db.session() as s:
        client = Client(name="Spice Route", slug="spice-route")
        s.add(client)
        await s.flush()
        agent = AgentRow(
            client_id=client.id,
            name="Reception",
            slug="reception",
            provider_config={},
            tools_enabled=["search_kb", "book_table"],
            inbound_number="+911234567890",
        )
        s.add(agent)
        await s.flush()
        ids = (client.id, agent.id)
    return ids
