from datetime import timedelta
from uuid import UUID

import jwt

from app.domain.errors import AuthenticationError
from app.domain.user import Role, User
from app.ports.clock import Clock
from app.ports.security import TokenClaims, TokenService

_ALGORITHM = "HS256"


class JwtTokenService(TokenService):
    def __init__(self, secret: str, ttl: timedelta, clock: Clock) -> None:
        self._secret = secret
        self._ttl = ttl
        self._clock = clock

    def issue(self, user: User) -> str:
        now = self._clock.now()
        payload = {"sub": str(user.id), "role": user.role.value, "iat": now, "exp": now + self._ttl}
        return jwt.encode(payload, self._secret, algorithm=_ALGORITHM)

    def decode(self, token: str) -> TokenClaims:
        try:
            # Expiry is checked against our Clock (not PyJWT's wall clock) so it is testable.
            payload = jwt.decode(
                token,
                self._secret,
                algorithms=[_ALGORITHM],
                options={"verify_exp": False, "require": ["sub", "role", "exp"]},
            )
            if payload["exp"] <= self._clock.now().timestamp():
                raise AuthenticationError("Token has expired")
            return TokenClaims(user_id=UUID(payload["sub"]), role=Role(payload["role"]))
        except (jwt.InvalidTokenError, ValueError, KeyError) as error:
            raise AuthenticationError("Invalid authentication token") from error
