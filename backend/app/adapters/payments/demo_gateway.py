"""Stand-in for a real payment provider: the token itself says whether the payment goes through."""

from decimal import Decimal
from uuid import UUID

from app.domain.errors import ValidationError
from app.ports.payment_gateway import PaymentGateway

_OUTCOMES = {"success": True, "declined": False}


class DemoPaymentGateway(PaymentGateway):
    def charge(self, reference: UUID, amount: Decimal, token: str) -> bool:
        if token not in _OUTCOMES:
            raise ValidationError("Payment outcome must be 'success' or 'declined'")
        return _OUTCOMES[token]
