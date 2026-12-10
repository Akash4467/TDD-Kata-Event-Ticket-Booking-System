import bcrypt

from app.domain.errors import ValidationError
from app.ports.security import PasswordHasher

_BCRYPT_MAX_BYTES = 72


class BcryptPasswordHasher(PasswordHasher):
    def __init__(self, rounds: int = 12) -> None:
        self._rounds = rounds

    def hash(self, raw: str) -> str:
        encoded = raw.encode()
        if len(encoded) > _BCRYPT_MAX_BYTES:
            raise ValidationError("Password must be at most 72 bytes")
        return bcrypt.hashpw(encoded, bcrypt.gensalt(rounds=self._rounds)).decode()

    def verify(self, raw: str, hashed: str) -> bool:
        encoded = raw.encode()
        if len(encoded) > _BCRYPT_MAX_BYTES:
            return False
        return bcrypt.checkpw(encoded, hashed.encode())
