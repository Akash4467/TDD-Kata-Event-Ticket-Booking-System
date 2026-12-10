"""Registration, login and token authentication."""

from app.domain.errors import AuthenticationError, DuplicateEmailError
from app.domain.user import Role, User
from app.ports.security import PasswordHasher, TokenService
from app.ports.unit_of_work import UnitOfWork


class AuthService:
    def __init__(self, uow: UnitOfWork, hasher: PasswordHasher, tokens: TokenService) -> None:
        self._uow = uow
        self._hasher = hasher
        self._tokens = tokens

    def register(self, email: str, password: str) -> User:
        """Public sign-up: always creates a normal user."""
        return self._create(email, password, Role.USER)

    def create_admin(self, email: str, password: str) -> User:
        """Used only by the CLI seed command."""
        return self._create(email, password, Role.ADMIN)

    def login(self, email: str, password: str) -> str:
        with self._uow:
            user = self._uow.users.get_by_email(User.normalize_email(email))
        # Same message for unknown email and wrong password, so emails can't be probed.
        if user is None or not self._hasher.verify(password, user.password_hash):
            raise AuthenticationError("Invalid email or password")
        return self._tokens.issue(user)

    def authenticate(self, token: str) -> User:
        claims = self._tokens.decode(token)
        with self._uow:
            user = self._uow.users.get(claims.user_id)
        if user is None:
            raise AuthenticationError("User no longer exists")
        return user

    def _create(self, email: str, password: str, role: Role) -> User:
        user = User.create(email=email, password_hash=self._hasher.hash(password), role=role)
        with self._uow:
            if self._uow.users.get_by_email(user.email) is not None:
                raise DuplicateEmailError()
            self._uow.users.add(user)
            self._uow.commit()
        return user
