"""Auth endpoints: register, login, and who-am-I."""

from fastapi import APIRouter, Depends, status

from app.api.dependencies import get_auth_service, get_current_user
from app.api.schemas.auth import Credentials, LoginRequest, TokenResponse, UserResponse
from app.domain.user import User
from app.services.auth_service import AuthService

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", status_code=status.HTTP_201_CREATED, response_model=UserResponse)
def register(body: Credentials, auth: AuthService = Depends(get_auth_service)) -> UserResponse:
    return UserResponse.from_domain(auth.register(body.email, body.password))


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, auth: AuthService = Depends(get_auth_service)) -> TokenResponse:
    return TokenResponse(access_token=auth.login(body.email, body.password))


@router.get("/me", response_model=UserResponse)
def me(user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse.from_domain(user)
