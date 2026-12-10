"""Shared fixtures. Integration and API tests run against a real Postgres test database
(started by docker-compose), created and migrated automatically."""

import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.adapters.db.database import Base, Database
from app.adapters.db.unit_of_work import SqlAlchemyUnitOfWork
from app.adapters.redis.seat_lock import RedisSeatLock
from app.adapters.search.elasticsearch_index import ElasticsearchEventIndex
from elasticsearch import Elasticsearch
from redis import Redis
from app.config import Settings
from app.container import Container
from app.main import create_app
from app.services.hold_releaser import HoldReleaser
from fastapi.testclient import TestClient

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://tickets:tickets@127.0.0.1:5432/tickets_test",
)
TEST_JWT_SECRET = "test-secret-that-is-at-least-32-bytes"
ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"

TEST_ELASTICSEARCH_URL = os.environ.get("TEST_ELASTICSEARCH_URL", "http://127.0.0.1:9200")
TEST_SEARCH_INDEX = "events_test"
TEST_REDIS_URL = os.environ.get("TEST_REDIS_URL", "redis://127.0.0.1:6379/15")  # db 15 = tests only

# Settings() reads these, so anything built from the environment points at the test setup.
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["ELASTICSEARCH_URL"] = TEST_ELASTICSEARCH_URL
os.environ["ELASTICSEARCH_INDEX"] = TEST_SEARCH_INDEX
os.environ["ELASTICSEARCH_REFRESH_ON_WRITE"] = "true"  # searches see writes immediately
os.environ["REDIS_URL"] = TEST_REDIS_URL
os.environ.setdefault("JWT_SECRET", TEST_JWT_SECRET)
os.environ.setdefault("BCRYPT_ROUNDS", "4")


def alembic_config(url: str) -> Config:
    config = Config(str(ALEMBIC_INI))
    config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    return config


def _ensure_database_exists(url: str) -> None:
    target = make_url(url)
    admin = create_engine(target.set(database="postgres"), isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as conn:
            exists = conn.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :name"),
                {"name": target.database},
            ).scalar()
            if not exists:
                conn.execute(text(f'CREATE DATABASE "{target.database}"'))
    finally:
        admin.dispose()


@pytest.fixture(scope="session")
def test_database_url() -> str:
    _ensure_database_exists(TEST_DATABASE_URL)
    command.upgrade(alembic_config(TEST_DATABASE_URL), "head")
    return TEST_DATABASE_URL


@pytest.fixture(scope="session")
def database(test_database_url):
    db = Database(test_database_url)
    yield db
    db.dispose()


@pytest.fixture
def clean_database(database):
    """Empties every application table after the test."""
    yield database
    tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
    if tables:
        with database.engine.begin() as conn:
            conn.execute(text(f"TRUNCATE {tables} CASCADE"))


@pytest.fixture
def uow(clean_database):
    return SqlAlchemyUnitOfWork(clean_database.session_factory)


@pytest.fixture
def clean_search():
    """Empties the test search index after the test (keeps its mapping)."""
    client = Elasticsearch(TEST_ELASTICSEARCH_URL)
    yield client
    if client.indices.exists(index=TEST_SEARCH_INDEX):
        client.delete_by_query(
            index=TEST_SEARCH_INDEX, query={"match_all": {}}, refresh=True, conflicts="proceed"
        )
    client.close()


@pytest.fixture
def search_index(clean_search):
    return ElasticsearchEventIndex(clean_search, TEST_SEARCH_INDEX, refresh_on_write=True)


@pytest.fixture
def redis_client():
    """Test Redis database, emptied after the test."""
    client = Redis.from_url(TEST_REDIS_URL, decode_responses=True)
    yield client
    client.flushdb()
    client.close()


@pytest.fixture
def seat_lock(redis_client):
    return RedisSeatLock(redis_client)


@pytest.fixture
def holds_for(clean_database, seat_lock):
    """Builds a HoldReleaser on the test database and Redis, using the given clock."""
    return lambda clock: HoldReleaser(
        uow=SqlAlchemyUnitOfWork(clean_database.session_factory), lock=seat_lock, clock=clock
    )


@pytest.fixture
def container(clean_database, clean_search, redis_client):
    container = Container(Settings())
    yield container
    container.close()


@pytest.fixture
def client(container):
    with TestClient(create_app(container)) as test_client:
        yield test_client


def _bearer(container, email: str) -> dict[str, str]:
    token = container.auth_service().login(email, "s3cret-pass")
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def user_headers(container):
    container.auth_service().register("user@example.com", "s3cret-pass")
    return _bearer(container, "user@example.com")


@pytest.fixture
def admin_headers(container):
    container.auth_service().create_admin("admin@example.com", "s3cret-pass")
    return _bearer(container, "admin@example.com")
