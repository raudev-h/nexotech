"""Queries on recruiter accounts."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Recruiter


async def get_by_email(session: AsyncSession, email: str) -> Recruiter | None:
    return await session.scalar(select(Recruiter).where(Recruiter.email == email))


async def add(session: AsyncSession, recruiter: Recruiter) -> Recruiter:
    session.add(recruiter)
    await session.flush()
    return recruiter
