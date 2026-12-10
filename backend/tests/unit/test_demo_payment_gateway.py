"""The demo gateway approves or declines based on the outcome the user picks."""

from decimal import Decimal
from uuid import uuid4

import pytest

from app.adapters.payments.demo_gateway import DemoPaymentGateway
from app.domain.errors import ValidationError


@pytest.fixture
def gateway():
    return DemoPaymentGateway()


def test_success_token_is_approved(gateway):
    assert gateway.charge(uuid4(), Decimal("50.00"), token="success") is True


def test_declined_token_is_declined(gateway):
    assert gateway.charge(uuid4(), Decimal("50.00"), token="declined") is False


def test_unknown_token_is_rejected(gateway):
    with pytest.raises(ValidationError):
        gateway.charge(uuid4(), Decimal("50.00"), token="maybe")
