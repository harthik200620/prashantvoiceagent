"""Shared helpers for function tools."""

from __future__ import annotations

import contextlib
import random
import re

import structlog

from voiceagents.agent.call_state import CallContext
from voiceagents.agent.prompts import FILLERS

log = structlog.get_logger(__name__)

PHONE_RE = re.compile(r"^[6-9]\d{9}$")


def clean_phone(raw: str) -> str:
    """Normalize to bare 10 digits: strips +91/91/0 prefixes, spaces, dashes."""
    digits = re.sub(r"\D", "", raw or "")
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    if len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    return digits


def code_prefix(state: CallContext) -> str:
    initials = "".join(word[0] for word in state.client_slug.split("-") if word)
    return (initials[:2].upper() or "BK") if initials else "BK"


def say_filler(context, state: CallContext) -> None:
    """Non-blocking verbal ack while a slow tool (DB write / transfer) runs."""
    with contextlib.suppress(Exception):
        context.session.say(random.choice(FILLERS[state.lang]), add_to_chat_ctx=False)
