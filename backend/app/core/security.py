"""Password hashing and opaque session tokens (RF-B-01, RNF-BE-03).

Passwords use Argon2id (``argon2-cffi`` defaults). Session tokens are 256
random bits from ``secrets``; the database only stores their SHA-256, so a
leaked copy of the table cannot be used to log in. A fast hash is enough for
the token because, unlike a password, it cannot be guessed.
"""

import hashlib
import secrets
from datetime import timedelta
from functools import lru_cache

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

SESSION_TOKEN_BYTES = 32  # 256 bits (CA-B-01-06)
SESSION_TTL = timedelta(hours=8)  # RNF-BE-04: at most 8 hours

_password_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return _password_hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


@lru_cache(maxsize=1)
def get_dummy_password_hash() -> str:
    """Hash verified when the email does not exist, so a login takes the same
    time whether the account exists or not (CA-B-01-09)."""
    return hash_password(secrets.token_urlsafe(32))


def new_session_token() -> str:
    return secrets.token_urlsafe(SESSION_TOKEN_BYTES)


def hash_session_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
