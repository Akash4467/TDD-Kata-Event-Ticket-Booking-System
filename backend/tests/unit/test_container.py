"""Composition root: the one place that picks concrete adapters for the ports."""

from fastapi.testclient import TestClient

from app.adapters.db.unit_of_work import SqlAlchemyUnitOfWork
from app.adapters.system_clock import SystemClock
from app.config import Settings
from app.container import Container
from app.domain.errors import NotFoundError
from app.main import create_app

SETTINGS = Settings(
    database_url="postgresql+psycopg://u:p@localhost:5432/unused",
    jwt_secret="test-secret-that-is-at-least-32-bytes",
)


def test_container_wires_concrete_adapters():
    container = Container(SETTINGS)

    assert isinstance(container.clock, SystemClock)
    assert isinstance(container.new_unit_of_work(), SqlAlchemyUnitOfWork)


def test_each_unit_of_work_is_new():
    container = Container(SETTINGS)

    assert container.new_unit_of_work() is not container.new_unit_of_work()


def test_create_app_uses_given_container_and_maps_domain_errors():
    container = Container(SETTINGS)
    app = create_app(container)

    @app.get("/missing")
    def missing():
        raise NotFoundError("Event not found")

    response = TestClient(app).get("/missing")

    assert app.state.container is container
    assert response.status_code == 404
    assert response.json() == {"detail": "Event not found"}
