"""Migrations apply cleanly to an empty database and can be fully rolled back."""

from alembic import command
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine

from tests.conftest import alembic_config


def _current_heads(url: str) -> set[str]:
    engine = create_engine(url)
    try:
        with engine.connect() as conn:
            return set(MigrationContext.configure(conn).get_current_heads())
    finally:
        engine.dispose()


def test_upgrade_to_head_and_back_to_base(test_database_url):
    config = alembic_config(test_database_url)
    expected_heads = set(ScriptDirectory.from_config(config).get_heads())

    command.downgrade(config, "base")
    assert _current_heads(test_database_url) == set()

    command.upgrade(config, "head")
    assert _current_heads(test_database_url) == expected_heads
