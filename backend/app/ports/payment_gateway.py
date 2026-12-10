from abc import ABC, abstractmethod
from decimal import Decimal
from uuid import UUID


class PaymentGateway(ABC):
    """Takes the money for a booking. A real one (e.g. Stripe) would receive a card token."""

    @abstractmethod
    def charge(self, reference: UUID, amount: Decimal, token: str) -> bool:
        """True if approved, False if declined."""
