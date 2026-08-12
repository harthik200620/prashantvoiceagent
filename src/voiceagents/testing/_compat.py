"""Version-tolerant imports for livekit-agents internals used by the mocks."""

from __future__ import annotations

import uuid

try:
    from livekit.agents import DEFAULT_API_CONNECT_OPTIONS, NOT_GIVEN
except ImportError:  # older/newer layouts
    from livekit.agents.types import DEFAULT_API_CONNECT_OPTIONS, NOT_GIVEN  # type: ignore

try:
    from livekit.agents.utils import shortuuid
except ImportError:

    def shortuuid(prefix: str = "") -> str:
        return prefix + uuid.uuid4().hex[:12]


__all__ = ["DEFAULT_API_CONNECT_OPTIONS", "NOT_GIVEN", "shortuuid"]
