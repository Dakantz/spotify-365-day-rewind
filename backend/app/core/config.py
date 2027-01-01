"""Application settings, loaded from environment variables (and an optional .env file)."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Database (same DATABASE_URL the Prisma backend used; the driver prefix is normalised)
    database_url: str = "postgresql://postgres:postgres@localhost:5433/365-rewind"

    # Redis for the arq job queue and the artwork cache
    redis_url: str = "redis://localhost:6380/0"

    # Auth
    jwt_secret: str = "change-me"
    jwt_ttl_days: int = 30

    # Spotify app credentials
    spotify_client_id: str = ""
    spotify_client_secret: str = ""
    spotify_api_url: str = "https://api.spotify.com/v1"
    spotify_accounts_url: str = "https://accounts.spotify.com"
    spotify_scopes: list[str] = Field(
        default=[
            "user-read-playback-state",
            "user-read-currently-playing",
            "playlist-modify-public",
            "playlist-modify-private",
            "user-read-email",
            "user-library-read",
            "user-read-recently-played",
            "user-top-read",
        ]
    )

    # Frontend origin(s) allowed by CORS
    cors_origins: list[str] = Field(default=["http://localhost:5173"])
    public_url: str = "http://localhost:5173"

    # Mail
    smtp_host: str = ""
    smtp_port: int = 465
    smtp_user: str = ""
    smtp_pass: str = ""
    smtp_address: str = "rewind@localhost"
    smtp_name: str = "365 days of rewind"
    smtp_tls: bool = True

    # Jobs
    sync_interval_minutes: int = 5
    export_dir: str = "/tmp/rewind-exports"

    # Audio features estimated from 30 s previews (app/audio). Disable to skip all analysis.
    audio_analysis_enabled: bool = True
    audio_analysis_batch: int = 200  # songs per backlog run (cron at :07 and :37)
    audio_analysis_processes: int = 2  # CPU worker processes for decoding/feature extraction

    @property
    def async_database_url(self) -> str:
        url = self.database_url
        for prefix in ("postgresql+asyncpg://", "postgresql://", "postgres://"):
            if url.startswith(prefix):
                return "postgresql+asyncpg://" + url[len(prefix) :]
        return url


@lru_cache
def get_settings() -> Settings:
    return Settings()
