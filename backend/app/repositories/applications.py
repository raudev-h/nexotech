"""Queries on applications."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Application


async def email_exists(
    session: AsyncSession, job_opening_id: uuid.UUID, email: str
) -> bool:
    """``email`` must already be normalized (see ``ApplicationCreate``)."""
    row = await session.scalar(
        select(1)
        .where(
            Application.job_opening_id == job_opening_id,
            Application.candidate_email == email,
        )
        .limit(1)
    )
    return row is not None


async def add(session: AsyncSession, application: Application) -> None:
    session.add(application)
    await session.flush()
