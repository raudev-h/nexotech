"""Queries on applications."""

import uuid
from collections.abc import Sequence
from datetime import datetime, timedelta
from typing import Any, Literal

from sqlalchemy import and_, delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.models import Application, JobOpening, SkillEvidence
from app.models.enums import (
    AnalysisError,
    AnalysisStatus,
    ApplicationStage,
    EvidenceSource,
)

# An analysis with no progress for this long is stuck (spec 003 §6.2); the
# sweep reuses it.
ANALYSIS_STUCK_AFTER = timedelta(minutes=5)

# Cap of analysis starts (spec 003 §6.2): a stuck analysis that already started
# this many times is marked ``failed`` instead of being reclaimed.
ANALYSIS_MAX_ATTEMPTS = 3

# Stuck analyses returned per sweep pass (spec 003 §6.2): avoids a flood after
# a long outage.
ANALYSIS_SWEEP_BATCH = 20

ClaimMode = Literal["created", "sweep"]


def _with_detail_relations() -> list[Any]:
    """Job opening plus all the evidence (declared and detected) with its skill
    (spec 003 plan P-14); shared by the tracking and detail lookups.

    Two statements, constant in the number of evidence rows: the application
    with its opening (one row) and then the evidence with its skill
    (``selectinload``). This is P-14's alternative, applied after measuring in
    production: the detail had p95 328 ms (> RNF-BE-09, 300 ms) while Postgres
    ran the single joined query in 0.16 ms. That join repeated the whole
    application row (~1.9 KB) and the whole opening (~1.3 KB, with the
    description) on each of the D + E evidence rows: ~80 KB with only 22 rows,
    about 3 network round trips (TCP slow start) at ~63 ms each, instead of 1.
    The opening is limited to the columns the schemas read (``id``, ``title``,
    ``status``: ``TrackedJobOpening``). Do not read other opening columns
    through this lookup: they are deferred (not loaded). ``selectinload`` is
    its own SELECT, so ``FOR UPDATE OF applications`` never reaches it."""
    return [
        joinedload(Application.job_opening).load_only(
            JobOpening.id, JobOpening.title, JobOpening.status
        ),
        selectinload(Application.skill_evidence).joinedload(SkillEvidence.skill),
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


async def existing_emails(
    session: AsyncSession, job_opening_id: uuid.UUID, emails: Sequence[str]
) -> set[str]:
    """Which of the (normalized) ``emails`` already applied to the opening."""
    result = await session.scalars(
        select(Application.candidate_email).where(
            Application.job_opening_id == job_opening_id,
            Application.candidate_email.in_(emails),
        )
    )
    return set(result)


async def add(session: AsyncSession, application: Application) -> None:
    session.add(application)
    await session.flush()


async def get(
    session: AsyncSession, application_id: uuid.UUID, *, for_update: bool = False
) -> Application | None:
    """Fresh copy with the job opening and all the evidence (plan P-14).

    ``for_update`` locks only the application row (``of=Application``): the
    joined opening is not locked and the evidence is another SELECT.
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


def _stuck_condition(now: datetime) -> Any:
    """``running`` since before the threshold, or ``pending`` since creation
    (strict ``<``); shared by the claim and the sweep (spec 003 §6.2)."""
    threshold = now - ANALYSIS_STUCK_AFTER
    return or_(
        and_(
            Application.analysis_status == AnalysisStatus.RUNNING,
            Application.analysis_started_at < threshold,
        ),
        and_(
            Application.analysis_status == AnalysisStatus.PENDING,
            Application.created_at < threshold,
        ),
    )


async def claim_for_analysis(
    session: AsyncSession,
    application_id: uuid.UUID,
    mode: ClaimMode,
    now: datetime,
) -> datetime | None:
    """Reserve the analysis with one conditional ``UPDATE ... RETURNING``
    (plan P-06, §7.2): atomic, so of several concurrent claims only one gets
    the row.

    ``created`` needs ``pending``; ``sweep`` needs a stuck analysis (see
    ``_stuck_condition``) with fewer than ``ANALYSIS_MAX_ATTEMPTS`` starts.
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
        condition = and_(
            _stuck_condition(now),
            Application.analysis_attempts < ANALYSIS_MAX_ATTEMPTS,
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


async def claim_for_relaunch(
    session: AsyncSession, application_id: uuid.UUID, now: datetime
) -> datetime | None:
    """Manual relaunch (spec 003 §6.4, plan P-06): locks the row (``FOR UPDATE``)
    and, only if it is ``failed``, restarts the attempts at 0 and claims it
    like ``claim_for_analysis`` (so ``analysis_attempts`` ends at 1). Returns the
    new ``analysis_started_at``, or ``None`` if the row is missing or not
    ``failed``. Does not commit."""
    application = await get(session, application_id, for_update=True)
    if application is None or application.analysis_status != AnalysisStatus.FAILED:
        return None
    return await session.scalar(
        update(Application)
        .where(Application.id == application_id)
        .values(
            analysis_status=AnalysisStatus.RUNNING,
            analysis_started_at=now,
            analysis_finished_at=None,
            analysis_error=None,
            analysis_attempts=1,
        )
        .returning(Application.analysis_started_at)
        .execution_options(synchronize_session=False)
    )


async def fail_exhausted_stuck(session: AsyncSession, now: datetime) -> int:
    """Mark ``failed``/``unexpected_error`` the stuck analyses that already
    used all their starts (spec 003 §6.2). Returns how many. Does not commit."""
    result = await session.execute(
        update(Application)
        .where(
            _stuck_condition(now),
            Application.analysis_attempts >= ANALYSIS_MAX_ATTEMPTS,
        )
        .values(
            analysis_status=AnalysisStatus.FAILED,
            analysis_error=AnalysisError.UNEXPECTED_ERROR,
            analysis_finished_at=now,
        )
        .execution_options(synchronize_session=False)
    )
    return result.rowcount  # type: ignore[attr-defined]


async def list_stuck_ids(
    session: AsyncSession, now: datetime, limit: int = ANALYSIS_SWEEP_BATCH
) -> list[uuid.UUID]:
    """Oldest stuck analyses that can still be reclaimed (fewer than
    ``ANALYSIS_MAX_ATTEMPTS`` starts), at most ``limit``."""
    result = await session.scalars(
        select(Application.id)
        .where(
            _stuck_condition(now),
            Application.analysis_attempts < ANALYSIS_MAX_ATTEMPTS,
        )
        .order_by(Application.created_at, Application.id)
        .limit(limit)
    )
    return list(result)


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


async def verify_ownership(
    session: AsyncSession, application_id: uuid.UUID, now: datetime
) -> None:
    """Sets the date only when it is NULL: the first verification wins (spec 003
    §8.2). The caller commits."""
    await session.execute(
        update(Application)
        .where(
            Application.id == application_id,
            Application.github_ownership_verified_at.is_(None),
        )
        .values(github_ownership_verified_at=now)
    )
