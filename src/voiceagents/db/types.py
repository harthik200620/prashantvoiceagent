"""Cross-dialect column types: Postgres gets the real thing, SQLite a degradation.

Python-side representations are dialect-independent so repositories and tools
never branch on the backend: ids are str, timestamps are aware-UTC datetimes,
embeddings are list[float].
"""

from __future__ import annotations

import json
from datetime import UTC

from sqlalchemy import types
from sqlalchemy.dialects import postgresql


class GUID(types.TypeDecorator):
    """uuid on Postgres, 36-char TEXT on SQLite; Python side is always str."""

    impl = types.String(36)
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(postgresql.UUID(as_uuid=False))
        return dialect.type_descriptor(types.String(36))

    def process_bind_param(self, value, dialect):
        return None if value is None else str(value)

    def process_result_value(self, value, dialect):
        return None if value is None else str(value)


class TZDateTime(types.TypeDecorator):
    """timestamptz on Postgres; naive-UTC storage on SQLite. Python side: aware UTC."""

    impl = types.DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            value = value.replace(tzinfo=UTC)
        value = value.astimezone(UTC)
        if dialect.name == "sqlite":
            return value.replace(tzinfo=None)
        return value

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value


class EmbeddingVector(types.TypeDecorator):
    """pgvector Vector on Postgres; JSON text on SQLite. Python side: list[float] | None."""

    impl = types.Text
    cache_ok = True

    def __init__(self, dim: int = 768):
        super().__init__()
        self.dim = dim

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            from pgvector.sqlalchemy import Vector

            return dialect.type_descriptor(Vector(self.dim))
        return dialect.type_descriptor(types.Text())

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if dialect.name == "postgresql":
            return value  # pgvector's own type handles binding
        return json.dumps([float(x) for x in value])

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        if dialect.name == "postgresql":
            return list(value)
        return json.loads(value)


# jsonb on Postgres, generic JSON (TEXT) on SQLite
JSONVariant = types.JSON().with_variant(postgresql.JSONB(), "postgresql")
