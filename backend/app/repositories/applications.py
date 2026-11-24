"""Queries on applications."""

import uuid
from collections.abc import Sequence
from datetime import datetime, timedelta
from typing import Any, Literal

from sqlalchemy import and_, delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models import Application, SkillEvidence
from app.models.enums import AnalysisStatus, ApplicationStage, EvidenceSource

# An analysis with no progress for this long is stuck (spec 003 §6.2); the
# sweep reuses it.
ANALYSIS_STUCK_AFTER = timedelta(minutes=5)

ClaimMode = Literal["created", "sweep"]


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


async def claim_for_analysis(
    session: AsyncSession,
    application_id: uuid.UUID,
    mode: ClaimMode,
    now: datetime,
) -> datetime | None:
    """Reserve the analysis with one conditional ``UPDATE ... RETURNING``
    (plan P-06, §7.2): atomic, so of several concurrent claims only one gets
    the row.

    ``created`` needs ``pending``; ``sweep`` needs a stuck analysis (``running``
    since before the threshold, or ``pending`` since creation; strict ``<``).
    ``now`` is the caller's, not the database's. Returns the new
    ``analysis_started_at``, or ``None`` if the condition did not hold. Does
    not commit.

    ``Application`` objects already loaded in the session are not updated
    (``synchronize_session=False`` and ``expire_on_commit=False``); whoever
    needs them fresh must reload with ``get()`` (``populate_existing``).
    """
    if mode == "created":
        condition = Application.analysis_status == AnalysisStatus.PENDING
    else:
        threshold = now - ANALYSIS_STUCK_AFTER
        condition = or_(
            and_(
                Application.analysis_status == AnalysisStatus.RUNNING,
                Application.analysis_started_at < threshold,
            ),
            and_(
                Application.analysis_status == AnalysisStatus.PENDING,
                Application.created_at < threshold,
            ),
        )
    return await session.scalar(
        update(Application)
        .where(Application.id == application_id, condition)
        .values(
            analysis_status=AnalysisStatus.RUNNING,
            analysis_started_at=now,
            analysis_finished_at=None,
            analysis_error=None,
            analysis_attempts=Application.analysis_attempts + 1,
        )
        .returning(Application.analysis_started_at)
        .execution_options(synchronize_session=False)
    )


async def get_for_analysis_save(
    session: AsyncSession, application_id: uuid.UUID
) -> Application | None:
    """Fresh, locked copy of the application row only (plan P-08, §7.2): no
    relationships, so the lock covers just ``applications``. Serializes the
    save against a concurrent claim."""
    return await session.scalar(
        select(Application)
        .where(Application.id == application_id)
        .with_for_update(of=Application)
        .execution_options(populate_existing=True)
    )


async def get_analysis_target(
    session: AsyncSession, application_id: uuid.UUID
) -> tuple[str | None, AnalysisStatus, datetime | None] | None:
    """``(github_username, analysis_status, analysis_started_at)`` or ``None``
    if the row does not exist. Columns only: no entity, no relationships."""
    row = (
        await session.execute(
            select(
                Application.github_username,
                Application.analysis_status,
                Application.analysis_started_at,
            ).where(Application.id == application_id)
        )
    ).one_or_none()
    return None if row is None else (row[0], row[1], row[2])


async def replace_detected_evidence(
    session: AsyncSession,
    application_id: uuid.UUID,
    rows: Sequence[SkillEvidence],
) -> None:
    """Delete the application's ``detected`` evidence and add ``rows`` (may be
    empty). Declared evidence is untouched. Does not commit.

    Bulk ``DELETE`` without session sync: do not use it in a session that
    already has ``SkillEvidence`` of this application loaded."""
    await session.execute(
        delete(SkillEvidence)
        .where(
            SkillEvidence.application_id == application_id,
            SkillEvidence.source == EvidenceSource.DETECTED,
        )
        .execution_options(synchronize_session=False)
    )
    session.add_all(rows)
    await session.flush()
