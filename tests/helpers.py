"""Shared test utilities."""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_migrate_module():
    """Import db/migrate.py (not a package) as a module."""
    spec = importlib.util.spec_from_file_location("db_migrate", ROOT / "db" / "migrate.py")
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


async def apply_sqlite_migrations(url: str) -> int:
    mod = load_migrate_module()
    return await mod._migrate_sqlite(url, False)


def sqlite_url(path: Path) -> str:
    return f"sqlite+aiosqlite:///{path.as_posix()}"


def load_seed_module():
    """Import db/seeds/seed.py (not a package) as a module."""
    spec = importlib.util.spec_from_file_location("db_seed", ROOT / "db" / "seeds" / "seed.py")
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod
