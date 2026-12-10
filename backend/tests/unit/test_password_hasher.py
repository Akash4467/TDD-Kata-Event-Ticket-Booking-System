"""Bcrypt hasher: one-way hashes, verify matches only the right password."""

import pytest

from app.adapters.security.bcrypt_hasher import BcryptPasswordHasher
from app.domain.errors import ValidationError

hasher = BcryptPasswordHasher(rounds=4)  # low cost keeps tests fast


def test_hash_is_not_the_raw_password():
    assert hasher.hash("s3cret-pass") != "s3cret-pass"


def test_verify_accepts_right_password_and_rejects_wrong_one():
    hashed = hasher.hash("s3cret-pass")

    assert hasher.verify("s3cret-pass", hashed)
    assert not hasher.verify("wrong-pass", hashed)


def test_same_password_hashes_differently_each_time():
    assert hasher.hash("s3cret-pass") != hasher.hash("s3cret-pass")


def test_password_over_bcrypt_limit_is_rejected():
    with pytest.raises(ValidationError):
        hasher.hash("é" * 37)  # 74 bytes > bcrypt's 72-byte limit
