"""SQLAlchemy models. Source of truth for the schema is db/migrations/*.sql —
these models must match it; they never create tables themselves.
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, time
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    ForeignKey,
    Integer,
    Numeric,
    Text,
    Time,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from voiceagents.db.types import GUID, EmbeddingVector, JSONVariant, TZDateTime


def new_uuid() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class Client(Base):
    __tablename__ = "clients"

    id: Mapped[str] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(Text)
    slug: Mapped[str] = mapped_column(Text, unique=True)
    contact_email: Mapped[str | None] = mapped_column(Text)
    contact_phone: Mapped[str | None] = mapped_column(Text)
    billing_rate_inr_per_min: Mapped[Decimal] = mapped_column(
        Numeric(8, 2), default=Decimal("2.00")
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(TZDateTime(), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(TZDateTime(), default=utcnow, onupdate=utcnow)


class AgentRow(Base):
    """A tenant voice agent ("AgentRow" to avoid clashing with livekit.agents.Agent)."""

    __tablename__ = "agents"

    id: Mapped[str] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    client_id: Mapped[str] = mapped_column(GUID(), ForeignKey("clients.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(Text)
    slug: Mapped[str] = mapped_column(Text)
    persona_prompt: Mapped[str] = mapped_column(Text, default="")
    language: Mapped[str] = mapped_column(Text, default="hinglish")
    voice_id: Mapped[str | None] = mapped_column(Text)
    provider_config: Mapped[dict] = mapped_column(JSONVariant, default=dict)
    tools_enabled: Mapped[list] = mapped_column(JSONVariant, default=list)
    inbound_number: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(TZDateTime(), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(TZDateTime(), default=utcnow, onupdate=utcnow)

    client: Mapped[Client] = relationship(lazy="joined")


class Call(Base):
    __tablename__ = "calls"

    id: Mapped[str] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    agent_id: Mapped[str] = mapped_column(GUID(), ForeignKey("agents.id", ondelete="RESTRICT"))
    client_id: Mapped[str] = mapped_column(GUID(), ForeignKey("clients.id", ondelete="RESTRICT"))
    room_name: Mapped[str] = mapped_column(Text)
    direction: Mapped[str] = mapped_column(Text, default="inbound")
    caller_number: Mapped[str | None] = mapped_column(Text)
    callee_number: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime] = mapped_column(TZDateTime(), default=utcnow)
    ended_at: Mapped[datetime | None] = mapped_column(TZDateTime())
    duration_s: Mapped[int | None] = mapped_column(Integer)
    disposition: Mapped[str | None] = mapped_column(Text)
    summary: Mapped[str | None] = mapped_column(Text)
    cost_inr: Mapped[Decimal | None] = mapped_column(Numeric(10, 4))
    cost_breakdown: Mapped[dict | None] = mapped_column(JSONVariant)
    latency_metrics: Mapped[dict | None] = mapped_column(JSONVariant)
    provider_usage: Mapped[dict | None] = mapped_column(JSONVariant)
    recording_url: Mapped[str | None] = mapped_column(Text)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(TZDateTime(), default=utcnow)


class Transcript(Base):
    __tablename__ = "transcripts"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True
    )
    call_id: Mapped[str] = mapped_column(GUID(), ForeignKey("calls.id", ondelete="CASCADE"))
    turn: Mapped[int] = mapped_column(Integer)
    role: Mapped[str] = mapped_column(Text)
    text: Mapped[str] = mapped_column(Text)
    ts: Mapped[datetime] = mapped_column(TZDateTime(), default=utcnow)
    meta: Mapped[dict | None] = mapped_column(JSONVariant)


class Lead(Base):
    __tablename__ = "leads"

    id: Mapped[str] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    client_id: Mapped[str] = mapped_column(GUID(), ForeignKey("clients.id", ondelete="CASCADE"))
    agent_id: Mapped[str | None] = mapped_column(
        GUID(), ForeignKey("agents.id", ondelete="SET NULL")
    )
    call_id: Mapped[str | None] = mapped_column(GUID(), ForeignKey("calls.id", ondelete="SET NULL"))
    name: Mapped[str | None] = mapped_column(Text)
    phone: Mapped[str | None] = mapped_column(Text)
    email: Mapped[str | None] = mapped_column(Text)
    intent: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, default="new")
    created_at: Mapped[datetime] = mapped_column(TZDateTime(), default=utcnow)


class Booking(Base):
    __tablename__ = "bookings"

    id: Mapped[str] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    client_id: Mapped[str] = mapped_column(GUID(), ForeignKey("clients.id", ondelete="CASCADE"))
    agent_id: Mapped[str | None] = mapped_column(
        GUID(), ForeignKey("agents.id", ondelete="SET NULL")
    )
    call_id: Mapped[str | None] = mapped_column(GUID(), ForeignKey("calls.id", ondelete="SET NULL"))
    code: Mapped[str | None] = mapped_column(Text, unique=True)
    customer_name: Mapped[str] = mapped_column(Text)
    customer_phone: Mapped[str | None] = mapped_column(Text)
    party_size: Mapped[int] = mapped_column(Integer)
    booking_date: Mapped[date] = mapped_column(Date)
    booking_time: Mapped[time] = mapped_column(Time)
    status: Mapped[str] = mapped_column(Text, default="confirmed")
    special_requests: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(TZDateTime(), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(TZDateTime(), default=utcnow, onupdate=utcnow)


class KbChunk(Base):
    __tablename__ = "kb_chunks"
    # NOTE: the Postgres `fts` generated column is intentionally NOT mapped —
    # the database computes it; inserts must never include it.

    id: Mapped[str] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    client_id: Mapped[str] = mapped_column(GUID(), ForeignKey("clients.id", ondelete="CASCADE"))
    source: Mapped[str | None] = mapped_column(Text)
    title: Mapped[str | None] = mapped_column(Text)
    chunk: Mapped[str] = mapped_column(Text)
    content_hash: Mapped[str | None] = mapped_column(Text)
    meta: Mapped[dict | None] = mapped_column(JSONVariant)
    embedding: Mapped[list | None] = mapped_column(EmbeddingVector(768))
    created_at: Mapped[datetime] = mapped_column(TZDateTime(), default=utcnow)
