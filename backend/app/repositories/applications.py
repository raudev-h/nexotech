"""Queries on applications."""

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.models import Application, SkillEvidence
from app.models.enums import EvidenceSource


def _with_detail_relations() -> list[Any]:
    """Job opening plus declared skills with their skill (plan §7.2); shared
    with the detail lookup of phase 4."""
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


async def get_by_tracking_token_hash(
    session: AsyncSession, token_hash: str
) -> Application | None:
    return await session.scalar(
        select(Application)
        .where(Application.tracking_token_hash == token_hash)
        .options(*_with_detail_relations())
        .execution_options(populate_existing=True)
    )
