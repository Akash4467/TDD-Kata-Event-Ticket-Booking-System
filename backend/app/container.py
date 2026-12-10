"""Composition root: builds concrete adapters once and hands them to services.

Everything else depends on ports (ABCs); only this module knows the concrete classes.
"""

from datetime import timedelta

from elasticsearch import Elasticsearch
from redis import Redis

from app.adapters.db.database import Database
from app.adapters.db.unit_of_work import SqlAlchemyUnitOfWork
from app.adapters.payments.demo_gateway import DemoPaymentGateway
from app.adapters.redis.seat_lock import RedisSeatLock
from app.adapters.search.elasticsearch_index import ElasticsearchEventIndex
from app.adapters.security.bcrypt_hasher import BcryptPasswordHasher
from app.adapters.security.jwt_token_service import JwtTokenService
from app.adapters.system_clock import SystemClock
from app.config import Settings
from app.domain.seat import SeatLabeler
from app.ports.clock import Clock
from app.ports.search_index import SearchIndex
from app.ports.unit_of_work import UnitOfWork
from app.services.auth_service import AuthService
from app.services.booking_service import BookingService
from app.services.event_service import EventService
from app.services.hold_releaser import HoldReleaser
from app.services.search_service import SearchService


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
        self._labeler = SeatLabeler(seats_per_row=10)
        self._elasticsearch = Elasticsearch(settings.elasticsearch_url)
        self._search_index = ElasticsearchEventIndex(
            self._elasticsearch,
            settings.elasticsearch_index,
            refresh_on_write=settings.elasticsearch_refresh_on_write,
        )
        self._redis = Redis.from_url(settings.redis_url, decode_responses=True)
        self._seat_lock = RedisSeatLock(self._redis)
        self._hold_ttl = timedelta(seconds=settings.hold_ttl_seconds)
        self._payments = DemoPaymentGateway()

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

    def event_service(self) -> EventService:
        return EventService(
            uow=self.new_unit_of_work(),
            clock=self._clock,
            labeler=self._labeler,
            index=self._search_index,
            holds=self._hold_releaser(),
            lock=self._seat_lock,
        )

    def search_service(self) -> SearchService:
        return SearchService(
            index=self._search_index, uow=self.new_unit_of_work(), clock=self._clock, holds=self._hold_releaser()
        )

    def booking_service(self) -> BookingService:
        return BookingService(
            uow=self.new_unit_of_work(),
            lock=self._seat_lock,
            holds=self._hold_releaser(),
            clock=self._clock,
            hold_ttl=self._hold_ttl,
            payments=self._payments,
        )

    def _hold_releaser(self) -> HoldReleaser:
        return HoldReleaser(uow=self.new_unit_of_work(), lock=self._seat_lock, clock=self._clock)

    @property
    def search_index(self) -> SearchIndex:
        return self._search_index

    def close(self) -> None:
        self._database.dispose()
        self._elasticsearch.close()
        self._redis.close()
