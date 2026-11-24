"""Queries on applications."""

import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models import Application, SkillEvidence
from app.models.enums import ApplicationStage, EvidenceSource


def _with_detail_relations() -> list[Any]:
    """Job opening plus declared skills with their skill (plan §7.2); shared
    by the tracking and detail lookups.

    All joined, so the lookup is one round trip: each one costs ~63 ms in
    production (T-BE-07.03). An application has at most ``MAX_DECLARED_SKILLS``
    (services) declared skills, so the repeated application columns are cheap. Read the result through
    ``_one_or_none`` (joined collections need ``unique()``)."""
    return [
        joinedload(Application.job_opening),
        joinedload(
            Application.skill_evidence.and_(
                SkillEvidence.source == EvidenceSource.DECLARED
            )
        ).joinedload(SkillEvidence.skill),
    ]


async def _one_or_none(session: AsyncSession, statement: Any) -> Application | None:
    result = await session.execute(statement)
    return result.unique().scalar_one_or_none()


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
    return await _one_or_none(session, statement)


async def get_by_tracking_token_hash(
    session: AsyncSession, token_hash: str
) -> Application | None:
    return await _one_or_none(
        session,
        select(Application)
        .where(Application.tracking_token_hash == token_hash)
        .options(*_with_detail_relations())
        .execution_options(populate_existing=True),
    )


async def list_for_job_opening(
    session: AsyncSession,
    job_opening_id: uuid.UUID,
    *,
    stage: ApplicationStage | None,
    offset: int,
    limit: int,
) -> tuple[list[Application], int]:
    """Newest first (``id`` breaks ties); no relationships loaded (plan §7.2).

    The total comes with each row (``COUNT(*) OVER ()``, computed before
    ``LIMIT``), so a page is one round trip (T-BE-07.03). Only a page past the
    end, which has no row to carry it, needs a separate ``COUNT``."""
    filters = [Application.job_opening_id == job_opening_id]
    if stage is not None:
        filters.append(Application.stage == stage)
    rows = (
        await session.execute(
            select(Application, func.count().over())
            .where(*filters)
            .order_by(Application.created_at.desc(), Application.id.desc())
            .offset(offset)
            .limit(limit)
        )
    ).all()
    if rows:
        return [application for application, _ in rows], rows[0][1]
    if offset == 0:
        return [], 0
    total = await session.scalar(
        select(func.count()).select_from(Application).where(*filters)
    )
    return [], total or 0
