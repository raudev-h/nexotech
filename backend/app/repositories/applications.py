"""Queries on applications."""

import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.models import Application, SkillEvidence
from app.models.enums import ApplicationStage, EvidenceSource


def _with_detail_relations() -> list[Any]:
    """Job opening plus declared skills with their skill (plan §7.2); shared
    by the tracking and detail lookups."""
    return [
        joinedload(Application.job_opening),
        selectinload(
            Application.skill_evidence.and_(
                SkillEvidence.source == EvidenceSource.DECLARED
            )
        ).selectinload(SkillEvidence.skill),
    ]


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


async def get(
    session: AsyncSession, application_id: uuid.UUID, *, for_update: bool = False
) -> Application | None:
    """Fresh copy with the job opening and declared skills (plan §7.2).

    ``for_update`` locks only the application row (``of=Application``): the
    joined opening is not locked.
    """
    statement = (
        select(Application)
        .where(Application.id == application_id)
        .options(*_with_detail_relations())
        .execution_options(populate_existing=True)
    )
    if for_update:
        statement = statement.with_for_update(of=Application)
    return await session.scalar(statement)


async def get_by_tracking_token_hash(
    session: AsyncSession, token_hash: str
) -> Application | None:
    return await session.scalar(
        select(Application)
        .where(Application.tracking_token_hash == token_hash)
        .options(*_with_detail_relations())
        .execution_options(populate_existing=True)
    )


async def list_for_job_opening(
    session: AsyncSession,
    job_opening_id: uuid.UUID,
    *,
    stage: ApplicationStage | None,
    offset: int,
    limit: int,
) -> tuple[list[Application], int]:
    """Newest first (``id`` breaks ties); no relationships loaded (plan §7.2)."""
    filters = [Application.job_opening_id == job_opening_id]
    if stage is not None:
        filters.append(Application.stage == stage)
    total = await session.scalar(
        select(func.count()).select_from(Application).where(*filters)
    )
    items = await session.scalars(
        select(Application)
        .where(*filters)
        .order_by(Application.created_at.desc(), Application.id.desc())
        .offset(offset)
        .limit(limit)
    )
    return list(items.all()), total or 0
