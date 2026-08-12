"""Agent worker entrypoint.

    uv run python -m voiceagents.worker console         # local terminal audio, no server
    uv run python -m voiceagents.worker dev             # connect to LIVEKIT_URL (hot reload)
    uv run python -m voiceagents.worker start           # production mode
    uv run python -m voiceagents.worker download-files  # pre-download VAD/turn-detector weights

Keyless demo: MOCK_PROVIDERS=always (or auto with no keys) + seeded SQLite.
"""

from __future__ import annotations

import importlib

import structlog
from livekit.agents import AgentServer, JobContext, JobProcess, cli

from voiceagents.config import export_provider_env, get_settings
from voiceagents.obs.logging import configure_logging

log = structlog.get_logger(__name__)

configure_logging()
export_provider_env()

# LiveKit plugins MUST be imported (= registered) on the MAIN thread; job runners
# execute on worker threads where a first import raises. Import everything we may
# construct now — provider_factory's imports then resolve to these modules.
from livekit.plugins import silero  # noqa: E402

for _plugin in ("sarvam", "assemblyai", "deepgram", "google", "inworld"):
    try:
        importlib.import_module(f"livekit.plugins.{_plugin}")
    except Exception as e:  # pragma: no cover - only hit on broken installs
        log.warning("plugin failed to import", plugin=_plugin, error=str(e))

try:
    from livekit.plugins.turn_detector.multilingual import MultilingualModel
except Exception as e:
    log.warning("turn detector plugin unavailable", error=str(e))
    MultilingualModel = None  # type: ignore[assignment]


def prewarm(proc: JobProcess) -> None:
    proc.userdata["vad"] = silero.VAD.load()
    proc.userdata["turn_detector"] = None
    if MultilingualModel is not None:
        try:
            proc.userdata["turn_detector"] = MultilingualModel()
        except Exception as e:
            log.warning(
                "turn detector prewarm failed — endpointing falls back to VAD", error=str(e)
            )


server = AgentServer(setup_fnc=prewarm)


@server.rtc_session(agent_name=get_settings().livekit_agent_name)
async def entrypoint(ctx: JobContext) -> None:
    from voiceagents.agent.finalize import finalize_call
    from voiceagents.agent.session_factory import build_call

    await ctx.connect()
    session, agent, state = await build_call(ctx, prewarmed=dict(ctx.proc.userdata))

    async def _finalize() -> None:
        # livekit inspects the callback's __code__ — functools.partial won't do
        await finalize_call(state, session)

    ctx.add_shutdown_callback(_finalize)

    from voiceagents.recording import start_recording

    state.recording_url = await start_recording(state.room_name)
    await session.start(agent=agent, room=ctx.room)


def main() -> None:
    cli.run_app(server)


if __name__ == "__main__":
    main()
