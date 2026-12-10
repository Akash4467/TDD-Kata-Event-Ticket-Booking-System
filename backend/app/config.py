"""Runtime configuration, read from environment variables (or a local .env file)."""

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://tickets:tickets@localhost:5432/tickets"
    # Required, no default: a guessable signing key would let anyone forge admin tokens.
    jwt_secret: str = Field(min_length=32)
    jwt_ttl_minutes: int = 60
    bcrypt_rounds: int = 12
