"""Every domain error maps to one HTTP status, with its message as the response detail."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.errors import DomainErrorHandler
from app.domain.errors import (
    AuthenticationError,
    ConflictError,
    DomainError,
    ForbiddenError,
    NotFoundError,
    UnavailableError,
    ValidationError,
)


class SeatTakenError(ConflictError):
    """A subclass, to prove mapping follows inheritance."""


@pytest.mark.parametrize(
    ("error", "status"),
    [
        (ValidationError("bad"), 422),
        (AuthenticationError("bad"), 401),
        (ForbiddenError("bad"), 403),
        (NotFoundError("bad"), 404),
        (ConflictError("bad"), 409),
        (SeatTakenError("bad"), 409),
        (UnavailableError("bad"), 503),
    ],
)
def test_status_for_each_error(error, status):
    assert DomainErrorHandler().status_for(error) == status


def test_base_domain_error_cannot_be_raised_directly():
    with pytest.raises(TypeError):
        DomainError("too vague")


def test_error_message_is_kept():
    assert NotFoundError("Event not found").message == "Event not found"


def test_handler_returns_status_and_detail_over_http():
    app = FastAPI()
    DomainErrorHandler().register(app)

    @app.get("/boom")
    def boom():
        raise SeatTakenError("Seat A1 is already taken")

    response = TestClient(app).get("/boom")

    assert response.status_code == 409
    assert response.json() == {"detail": "Seat A1 is already taken"}
