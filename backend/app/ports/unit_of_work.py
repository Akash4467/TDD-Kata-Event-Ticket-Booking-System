from abc import ABC, abstractmethod

from app.ports.repositories import BookingRepository, EventRepository, SeatRepository, UserRepository


class UnitOfWork(ABC):
    """One atomic business transaction. Use as a context manager:

        with uow:
            uow.users.add(user)
            uow.commit()

    Leaving the block without commit (or with an exception) rolls everything back.
    Repositories are exposed as attributes so they all share the same transaction.
    """

    users: UserRepository
    events: EventRepository
    seats: SeatRepository
    bookings: BookingRepository

    def __enter__(self) -> "UnitOfWork":
        return self

    def __exit__(self, *exc_info) -> None:
        # Rolling back after a commit is a no-op, so this is always safe.
        self.rollback()

    @abstractmethod
    def commit(self) -> None: ...

    @abstractmethod
    def rollback(self) -> None: ...
