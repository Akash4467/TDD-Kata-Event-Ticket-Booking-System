"""Composition root: builds concrete adapters once and hands them to services.

Everything else depends on ports (ABCs); only this module knows the concrete classes.
"""

from datetime import timedelta

from app.adapters.db.database import Database
from app.adapters.db.unit_of_work import SqlAlchemyUnitOfWork
from app.adapters.security.bcrypt_hasher import BcryptPasswordHasher
from app.adapters.security.jwt_token_service import JwtTokenService
from app.adapters.system_clock import SystemClock
from app.config import Settings
from app.ports.clock import Clock
from app.ports.unit_of_work import UnitOfWork
from app.services.auth_service import AuthService


class Container:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._database = Database(settings.database_url)
        self._clock = SystemClock()
        self._hasher = BcryptPasswordHasher(rounds=settings.bcrypt_rounds)
        self._tokens = JwtTokenService(
            secret=settings.jwt_secret,
            ttl=timedelta(minutes=settings.jwt_ttl_minutes),
            clock=self._clock,
        )

    @property
    def settings(self) -> Settings:
        return self._settings

    @property
    def clock(self) -> Clock:
        return self._clock

    def new_unit_of_work(self) -> UnitOfWork:
        return SqlAlchemyUnitOfWork(self._database.session_factory)

    def auth_service(self) -> AuthService:
        return AuthService(uow=self.new_unit_of_work(), hasher=self._hasher, tokens=self._tokens)

    def close(self) -> None:
        self._database.dispose()
