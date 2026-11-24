"""Queries on job openings. When requirements and their skills are loaded, it
is always with ``selectinload`` (never one query per job opening, RNF-BE-09)."""

import uuid
from collections.abc import Sequence
from typing import Any

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import JobOpening, JobOpeningRequirement, Skill
from app.models.enums import JobOpeningStatus, SeniorityLevel


def _with_requirements() -> Any:
    return selectinload(JobOpening.requirements).selectinload(
        JobOpeningRequirement.skill
    )


async def get(
    session: AsyncSession,
    job_opening_id: uuid.UUID,
    *,
    for_update: bool = False,
    with_requirements: bool = True,
) -> JobOpening | None:
    """Fresh copy from the database, requirements included unless
    ``with_requirements`` is false (applying only needs id, title and status).

    ``for_update`` locks the row until the transaction ends, so two clicks on
    "publish" cannot both see a draft (CA-B-04-08).
    """
    statement = (
        select(JobOpening)
        .where(JobOpening.id == job_opening_id)
        .execution_options(populate_existing=True)
    )
    if with_requirements:
        statement = statement.options(_with_requirements())
    if for_update:
        statement = statement.with_for_update(of=JobOpening)
    return await session.scalar(statement)


async def exists(session: AsyncSession, job_opening_id: uuid.UUID) -> bool:
    row = await session.scalar(
        select(1).where(JobOpening.id == job_opening_id).limit(1)
    )
    return row is not None


async def get_id_by_title(session: AsyncSession, title: str) -> uuid.UUID | None:
    return await session.scalar(
        select(JobOpening.id).where(JobOpening.title == title).limit(1)
    )


async def add(session: AsyncSession, job_opening: JobOpening) -> None:
    session.add(job_opening)
    await session.flush()


async def delete(session: AsyncSession, job_opening: JobOpening) -> None:
    await session.delete(job_opening)
    await session.flush()


async def _page(
    session: AsyncSession,
    *,
    filters: Sequence[ColumnElement[bool]],
    order_by: Sequence[Any],
    offset: int,
    limit: int,
) -> tuple[Sequence[JobOpening], int]:
    total = await session.scalar(
        select(func.count()).select_from(JobOpening).where(*filters)
    )
    items = await session.scalars(
        select(JobOpening)
        .where(*filters)
        .order_by(*order_by)
        .offset(offset)
        .limit(limit)
        .options(_with_requirements())
    )
    return items.all(), total or 0


async def list_published(
    session: AsyncSession,
    *,
    offset: int,
    limit: int,
    seniority_level: SeniorityLevel | None = None,
    skill_slug: str | None = None,
) -> tuple[Sequence[JobOpening], int]:
    """Landing: newest first; ``id`` breaks ties so pages are stable."""
    filters: list[ColumnElement[bool]] = [
        JobOpening.status == JobOpeningStatus.PUBLISHED
    ]
    if seniority_level is not None:
        filters.append(JobOpening.seniority_level == seniority_level)
    if skill_slug is not None:
        # Required or preferred: both count for the skill filter (CA-B-05-07).
        filters.append(
            JobOpening.id.in_(
                select(JobOpeningRequirement.job_opening_id)
                .join(Skill, Skill.id == JobOpeningRequirement.skill_id)
                .where(Skill.slug == skill_slug)
            )
        )
    return await _page(
        session,
        filters=filters,
        order_by=[JobOpening.published_at.desc(), JobOpening.id.desc()],
        offset=offset,
        limit=limit,
    )


async def list_all(
    session: AsyncSession,
    *,
    offset: int,
    limit: int,
    status: JobOpeningStatus | None = None,
) -> tuple[Sequence[JobOpening], int]:
    """Recruiter panel: every opening of the team, last updated first."""
    filters = [] if status is None else [JobOpening.status == status]
    return await _page(
        session,
        filters=filters,
        order_by=[JobOpening.updated_at.desc(), JobOpening.id.desc()],
        offset=offset,
        limit=limit,
    )
