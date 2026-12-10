"""Unit of Work: changes persist only on commit; anything else rolls back."""

import pytest
from sqlalchemy import text

from app.adapters.db.unit_of_work import SqlAlchemyUnitOfWork
from app.ports.unit_of_work import UnitOfWork


@pytest.fixture
def probe_table(database):
    with database.engine.begin() as conn:
        conn.execute(text("DROP TABLE IF EXISTS uow_probe"))
        conn.execute(text("CREATE TABLE uow_probe (value TEXT)"))
    yield
    with database.engine.begin() as conn:
        conn.execute(text("DROP TABLE uow_probe"))


def _insert(uow: SqlAlchemyUnitOfWork, value: str) -> None:
    uow.session.execute(text("INSERT INTO uow_probe (value) VALUES (:v)"), {"v": value})


def _stored_values(database) -> list[str]:
    with database.engine.connect() as conn:
        return list(conn.execute(text("SELECT value FROM uow_probe")).scalars())


def test_unit_of_work_is_abstract():
    with pytest.raises(TypeError):
        UnitOfWork()


def test_commit_persists_changes(database, probe_table):
    with SqlAlchemyUnitOfWork(database.session_factory) as uow:
        _insert(uow, "kept")
        uow.commit()

    assert _stored_values(database) == ["kept"]


def test_leaving_without_commit_discards_changes(database, probe_table):
    with SqlAlchemyUnitOfWork(database.session_factory) as uow:
        _insert(uow, "dropped")

    assert _stored_values(database) == []


def test_error_inside_rolls_back_and_propagates(database, probe_table):
    with pytest.raises(RuntimeError):
        with SqlAlchemyUnitOfWork(database.session_factory) as uow:
            _insert(uow, "dropped")
            raise RuntimeError("boom")

    assert _stored_values(database) == []
