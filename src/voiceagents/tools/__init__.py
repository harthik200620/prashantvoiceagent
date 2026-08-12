"""Function-tool registry. agents.tools_enabled (DB) selects the subset per tenant."""

from __future__ import annotations

TOOL_REGISTRY: dict = {}


def register(name: str):
    def deco(fn):
        TOOL_REGISTRY[name] = fn
        return fn

    return deco


def tools_for(names: list[str]) -> list:
    missing = [n for n in names if n not in TOOL_REGISTRY]
    if missing:
        import structlog

        structlog.get_logger(__name__).warning("unknown tools in tools_enabled", missing=missing)
    return [TOOL_REGISTRY[n] for n in names if n in TOOL_REGISTRY]


def _load() -> None:
    # importing the modules populates TOOL_REGISTRY via @register
    from voiceagents.tools import booking, call_control, kb, leads  # noqa: F401


try:
    _load()
except ImportError:  # tool modules land in a later build step
    pass
