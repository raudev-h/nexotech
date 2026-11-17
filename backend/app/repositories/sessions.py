"""Queries on open recruiter sessions."""

import uuid
from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Recruiter, RecruiterSession


async def create(
    session: AsyncSession,
    *,
    recruiter_id: uuid.UUID,
    token_hash: str,
    expires_at: datetime,
) -> RecruiterSession:
    recruiter_session = RecruiterSession(
        recruiter_id=recruiter_id, token_hash=token_hash, expires_at=expires_at
    )
    session.add(recruiter_session)
    await session.flush()
    return recruiter_session


async def get_active(
    session: AsyncSession, *, token_hash: str, now: datetime
) -> tuple[RecruiterSession, Recruiter] | None:
    """The unexpired session for this token hash, if its recruiter is active."""
    row = (
        await session.execute(
            select(RecruiterSession, Recruiter)
            .join(Recruiter, Recruiter.id == RecruiterSession.recruiter_id)
            .where(
                RecruiterSession.token_hash == token_hash,
                RecruiterSession.expires_at > now,
                Recruiter.is_active.is_(True),
            )
        )
    ).first()
    return None if row is None else (row[0], row[1])


async def delete_by_token_hash(session: AsyncSession, token_hash: str) -> None:
    await session.execute(
        delete(RecruiterSession).where(RecruiterSession.token_hash == token_hash)
    )


async def delete_expired_for_recruiter(
    session: AsyncSession, *, recruiter_id: uuid.UUID, now: datetime
) -> None:
    await session.execute(
        delete(RecruiterSession).where(
            RecruiterSession.recruiter_id == recruiter_id,
            RecruiterSession.expires_at <= now,
        )
    )
