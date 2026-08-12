"""Process-level settings loaded from environment / .env.

Per-tenant behavior lives in the DB (agents.provider_config JSONB) — see
voiceagents.agent.agent_config. Everything here is machine-scoped or secret.
"""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # core
    env: Literal["dev", "prod"] = "dev"
    log_level: str = "info"
    log_json: bool = False
    mock_providers: Literal["auto", "always", "never"] = "auto"
    default_agent_slug: str = "spice-route/reception"

    # livekit
    livekit_url: str = ""
    livekit_api_key: str = ""
    livekit_api_secret: str = ""
    livekit_agent_name: str = "voice-agent"
    livekit_sip_host: str = ""

    # database
    database_url: str = "sqlite+aiosqlite:///./dev.db"
    database_pooler_mode: Literal["direct", "session", "transaction"] = "direct"
    dashboard_database_url: str = ""

    # providers
    google_api_key: str = ""
    google_genai_use_vertexai: bool = False
    google_cloud_project: str = ""
    google_cloud_location: str = "asia-south1"
    sarvam_api_key: str = ""
    assemblyai_api_key: str = ""
    deepgram_api_key: str = ""
    inworld_api_key: str = ""
    inworld_voice_id: str = "Ashwin"
    embedding_model: str = "text-embedding-004"
    embedding_dim: int = 768

    # telephony
    plivo_auth_id: str = ""
    plivo_auth_token: str = ""
    plivo_trunk_domain: str = ""
    plivo_termination_username: str = ""
    plivo_termination_password: str = ""
    inbound_number_e164: str = ""

    # recording
    recording_enabled: bool = False
    s3_endpoint: str = ""
    s3_region: str = "auto"
    s3_bucket: str = "call-recordings"
    s3_access_key_id: str = ""
    s3_secret_access_key: str = ""
    recording_prefix: str = "recordings/"

    # observability
    langfuse_enabled: bool = False
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_host: str = "https://cloud.langfuse.com"

    # rate card
    rate_card_path: str = "config/rates.yaml"
    usd_inr: float = 88.0
    rate_telephony_inr_per_min: float | None = None

    # dashboard (documented here for completeness; consumed by the Next.js app)
    dashboard_token: str = "change-me"

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()


def reset_settings_cache() -> None:
    """Testing hook: force re-read of environment on next get_settings()."""
    get_settings.cache_clear()


def export_provider_env() -> None:
    """Bridge .env → os.environ for the LiveKit plugins.

    pydantic-settings reads .env into the Settings object WITHOUT exporting, but
    every LiveKit plugin (and google-genai) reads os.environ. Called once at
    worker startup; never overwrites variables already exported.
    """
    s = get_settings()
    mapping = {
        "LIVEKIT_URL": s.livekit_url,
        "LIVEKIT_API_KEY": s.livekit_api_key,
        "LIVEKIT_API_SECRET": s.livekit_api_secret,
        "SARVAM_API_KEY": s.sarvam_api_key,
        "ASSEMBLYAI_API_KEY": s.assemblyai_api_key,
        "DEEPGRAM_API_KEY": s.deepgram_api_key,
        "INWORLD_API_KEY": s.inworld_api_key,
        "GOOGLE_API_KEY": s.google_api_key,
        "GOOGLE_CLOUD_PROJECT": s.google_cloud_project,
        "GOOGLE_CLOUD_LOCATION": s.google_cloud_location,
        "GOOGLE_GENAI_USE_VERTEXAI": "true" if s.google_genai_use_vertexai else "",
    }
    for key, value in mapping.items():
        if value and not os.environ.get(key):
            os.environ[key] = str(value)
