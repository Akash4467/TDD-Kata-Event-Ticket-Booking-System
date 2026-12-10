"""FastAPI dependencies: reach the container, authenticate the caller, guard admin routes."""

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.container import Container
from app.domain.errors import AuthenticationError, ForbiddenError
from app.domain.user import User
from app.services.auth_service import AuthService
from app.services.booking_service import BookingService
from app.services.event_service import EventService
from app.services.search_service import SearchService

_bearer = HTTPBearer(auto_error=False)  # we raise our own 401 so the body format stays consistent


def get_container(request: Request) -> Container:
    return request.app.state.container


def get_auth_service(container: Container = Depends(get_container)) -> AuthService:
    return container.auth_service()


def get_event_service(container: Container = Depends(get_container)) -> EventService:
    return container.event_service()


def get_search_service(container: Container = Depends(get_container)) -> SearchService:
    return container.search_service()


def get_booking_service(container: Container = Depends(get_container)) -> BookingService:
    return container.booking_service()


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    auth: AuthService = Depends(get_auth_service),
) -> User:
    if credentials is None:
        raise AuthenticationError("Not authenticated")
    return auth.authenticate(credentials.credentials)


def require_admin(user: User = Depends(get_current_user)) -> User:
    if not user.is_admin():
        raise ForbiddenError("Admin access required")
    return user
