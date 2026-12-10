"""Migrations apply cleanly to an empty database and can be fully rolled back."""

from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine
from alembic.runtime.migration import MigrationContext

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"


def _config(url: str) -> Config:
    config = Config(str(ALEMBIC_INI))
    config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    return config


def _current_heads(url: str) -> set[str]:
    engine = create_engine(url)
    try:
        with engine.connect() as conn:
            return set(MigrationContext.configure(conn).get_current_heads())
    finally:
        engine.dispose()


def test_upgrade_to_head_and_back_to_base(test_database_url):
    config = _config(test_database_url)
    expected_heads = set(ScriptDirectory.from_config(config).get_heads())

    command.downgrade(config, "base")
    command.upgrade(config, "head")
    assert _current_heads(test_database_url) == expected_heads

    command.downgrade(config, "base")
    assert _current_heads(test_database_url) == set()
