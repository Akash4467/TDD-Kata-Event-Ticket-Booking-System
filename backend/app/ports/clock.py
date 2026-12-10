from abc import ABC, abstractmethod
from datetime import datetime


class Clock(ABC):
    """Source of the current time. Injected so time-based rules are testable."""

    @abstractmethod
    def now(self) -> datetime:
        """Current time, timezone-aware, in UTC."""
