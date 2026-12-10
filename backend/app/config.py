"""Runtime configuration, read from environment variables (or a local .env file)."""

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseSettings(BaseSettings):
    """Just what migrations need, so `alembic upgrade` doesn't require app secrets."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://tickets:tickets@127.0.0.1:5432/tickets"


class Settings(DatabaseSettings):
    # Required, no default: a guessable signing key would let anyone forge admin tokens.
    jwt_secret: str = Field(min_length=32)
    jwt_ttl_minutes: int = 60
    bcrypt_rounds: int = 12
    elasticsearch_url: str = "http://127.0.0.1:9200"
    elasticsearch_index: str = "events"
    elasticsearch_refresh_on_write: bool = False
    redis_url: str = "redis://127.0.0.1:6379/0"
    hold_ttl_seconds: int = 300  # 5-minute seat hold
