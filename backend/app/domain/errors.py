"""Domain error hierarchy. Services raise these; the API layer maps them to HTTP statuses.

Specific errors (e.g. DuplicateEventCodeError) subclass one of the five categories below,
so they get the right status without touching the API layer.
"""


class DomainError(Exception):
    """Base for every business-rule failure. Abstract: raise one of the categories instead."""

    def __new__(cls, *args, **kwargs):
        if cls is DomainError:
            raise TypeError("DomainError is abstract; raise a specific category")
        return super().__new__(cls, *args, **kwargs)

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class ValidationError(DomainError):
    """Input breaks a business rule (e.g. invalid ticket count)."""


class AuthenticationError(DomainError):
    """Bad credentials, or a missing or invalid token."""


class ForbiddenError(DomainError):
    """Authenticated, but not allowed (e.g. not admin, not the booking owner)."""


class NotFoundError(DomainError):
    """The requested resource does not exist."""


class ConflictError(DomainError):
    """The request clashes with current state (duplicate, seat taken, already cancelled)."""


class UnavailableError(DomainError):
    """A supporting service (e.g. search) is temporarily down; retrying later may work."""


class DuplicateEmailError(ConflictError):
    def __init__(self) -> None:
        super().__init__("Email is already registered")


class DuplicateEventCodeError(ConflictError):
    def __init__(self, code: str) -> None:
        super().__init__(f"Event code '{code}' already exists")


class SeatUnavailableError(ConflictError):
    def __init__(self) -> None:
        super().__init__("One or more selected seats are no longer available")


class EventStartedError(ConflictError):
    def __init__(self) -> None:
        super().__init__("This event has already started")


class InvalidBookingStateError(ConflictError):
    """The booking's current status doesn't allow this action (e.g. cancelling twice)."""


class HoldExpiredError(ConflictError):
    def __init__(self) -> None:
        super().__init__("Your seat hold has expired, please book again")
