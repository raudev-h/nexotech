"""Recruiter login, session lookup and logout (RF-B-01)."""

from dataclasses import dataclass
from datetime import UTC, datetime

from anyio import to_thread
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    AuthenticationRequiredException,
    InvalidCredentialsException,
    TooManyAttemptsException,
)
from app.core.rate_limit import LoginRateLimiter, login_rate_limiter
from app.core.security import (
    SESSION_TTL,
    get_dummy_password_hash,
    hash_session_token,
    new_session_token,
    verify_password,
)
from app.models import Recruiter
from app.repositories import recruiters as recruiters_repository
from app.repositories import sessions as sessions_repository


@dataclass(frozen=True)
class AuthenticatedSession:
    recruiter: Recruiter
    expires_at: datetime


@dataclass(frozen=True)
class IssuedSession(AuthenticatedSession):
    token: str


def _utcnow() -> datetime:
    return datetime.now(UTC)


async def login(
    session: AsyncSession,
    *,
    email: str,
    password: str,
    client_ip: str,
    now: datetime | None = None,
    rate_limiter: LoginRateLimiter = login_rate_limiter,
) -> IssuedSession:
    """Same ``invalid_credentials`` for unknown email, wrong password and
    inactive account; same timing too, thanks to the dummy hash (CA-B-01-09)."""
    now = now or _utcnow()
    email = email.lower()
    limiter_key = (email, client_ip)
    # Counted before the first await: see core/rate_limit.py.
    if not rate_limiter.acquire_attempt(limiter_key, now):
        raise TooManyAttemptsException()

    try:
        recruiter = await recruiters_repository.get_by_email(session, email)
        password_hash = (
            recruiter.password_hash if recruiter else get_dummy_password_hash()
        )
        # Argon2 is deliberately slow: keep it off the event loop.
        password_matches = await to_thread.run_sync(
            verify_password, password_hash, password
        )
    except Exception:
        # The password was never checked (database down…): not a failed try.
        rate_limiter.release_attempt(limiter_key, now)
        raise

    if recruiter is None or not password_matches or not recruiter.is_active:
        raise InvalidCredentialsException()

    rate_limiter.reset(limiter_key)
    await sessions_repository.delete_expired_for_recruiter(
        session, recruiter_id=recruiter.id, now=now
    )
    token = new_session_token()
    expires_at = now + SESSION_TTL
    await sessions_repository.create(
        session,
        recruiter_id=recruiter.id,
        token_hash=hash_session_token(token),
        expires_at=expires_at,
    )
    await session.commit()
    return IssuedSession(recruiter=recruiter, expires_at=expires_at, token=token)


async def authenticate(
    session: AsyncSession, token: str, *, now: datetime | None = None
) -> AuthenticatedSession:
    found = await sessions_repository.get_active(
        session, token_hash=hash_session_token(token), now=now or _utcnow()
    )
    if found is None:
        raise AuthenticationRequiredException()
    recruiter_session, recruiter = found
    return AuthenticatedSession(
        recruiter=recruiter, expires_at=recruiter_session.expires_at
    )


async def logout(session: AsyncSession, token: str) -> None:
    await sessions_repository.delete_by_token_hash(session, hash_session_token(token))
    await session.commit()
