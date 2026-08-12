"""Env-gated call recording via LiveKit egress (room-composite, audio-only OGG).

RECORDING_ENABLED=false -> instant no-op (the default; keyless dev has no egress).
With S3_* set the file lands in R2/S3; without, it lands on the egress host disk.
Requires the egress service (infra/docker-compose.prod.yml, profile "recording").
"""

from __future__ import annotations

import structlog

from voiceagents.config import get_settings

log = structlog.get_logger(__name__)


async def start_recording(room_name: str) -> str | None:
    """Kick off egress for the room; returns the eventual recording URL/path or None."""
    s = get_settings()
    if not s.recording_enabled:
        return None
    if not (s.livekit_url and s.livekit_api_key and s.livekit_api_secret):
        log.warning("RECORDING_ENABLED but LiveKit API env is incomplete — skipping recording")
        return None
    try:
        from livekit import api

        filepath = f"{s.recording_prefix}{room_name}.ogg"
        output_kwargs: dict = {
            "file_type": api.EncodedFileType.OGG,
            "filepath": filepath,
        }
        if s.s3_endpoint and s.s3_access_key_id:
            output_kwargs["s3"] = api.S3Upload(
                access_key=s.s3_access_key_id,
                secret=s.s3_secret_access_key,
                region=s.s3_region,
                endpoint=s.s3_endpoint,
                bucket=s.s3_bucket,
                force_path_style=True,
            )
        request = api.RoomCompositeEgressRequest(
            room_name=room_name,
            audio_only=True,
            file_outputs=[api.EncodedFileOutput(**output_kwargs)],
        )
        lkapi = api.LiveKitAPI()
        try:
            await lkapi.egress.start_room_composite_egress(request)
        finally:
            await lkapi.aclose()
        url = f"s3://{s.s3_bucket}/{filepath}" if s.s3_endpoint else filepath
        log.info("recording started", room=room_name, output=url)
        return url
    except Exception:
        log.warning("failed to start recording — call continues unrecorded", exc_info=True)
        return None
