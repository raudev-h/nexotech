"""Saving the result of a repository analysis (spec 003 §6.1 "Al guardar",
§6.3, §14, plan P-08)."""

import logging
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models import SkillEvidence
from app.models.enums import (
    AnalysisError,
    AnalysisStatus,
    CodeHostingProvider,
    EvidenceSource,
)
from app.repositories import applications as applications_repository
from app.repositories import skills as skills_repository
from app.services.skill_detection import DetectedEvidence

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AnalysisOutcome:
    status: AnalysisStatus
    error: AnalysisError | None = None
    evidence: Sequence[DetectedEvidence] = ()


async def save_analysis_result(
    session_factory: async_sessionmaker[AsyncSession],
    application_id: uuid.UUID,
    started_at: datetime,
    outcome: AnalysisOutcome,
    now: datetime,
) -> bool:
    """Save the outcome only if this run still owns the analysis: the row is
    ``running`` with exactly ``started_at`` (a newer claim changed it).

    Locks the row, replaces the ``detected`` evidence (a ``failed`` outcome
    stores none) and sets status, error and ``analysis_finished_at`` in one
    commit. Returns ``False`` (nothing changed) if the run lost ownership. An
    error while writing propagates and the session rolls back. Logs carry only
    the application id (spec 003 §14).

    ``started_at`` must be timezone-aware (it comes from the ``RETURNING`` of
    ``claim_for_analysis``). Evidence whose skill slug is not in the catalog is
    skipped (spec 003 §7.4: only catalog skills are stored) and counted in a log.
    """
    async with session_factory() as session:
        application = await applications_repository.get_for_analysis_save(
            session, application_id
        )
        if (
            application is None
            or application.analysis_status != AnalysisStatus.RUNNING
            or application.analysis_started_at != started_at
        ):
            logger.warning(
                "analysis result discarded: not found or not the current run (application=%s)",
                application_id,
            )
            return False
        failed = outcome.status == AnalysisStatus.FAILED
        rows = (
            []
            if failed
            else await _build_rows(session, application_id, outcome.evidence)
        )
        await applications_repository.replace_detected_evidence(
            session, application_id, rows
        )
        application.analysis_status = outcome.status
        application.analysis_error = outcome.error
        application.analysis_finished_at = now
        await session.commit()
    return True


async def _build_rows(
    session: AsyncSession,
    application_id: uuid.UUID,
    evidence: Sequence[DetectedEvidence],
) -> list[SkillEvidence]:
    """Resolve slugs to skills with one query, in the save transaction."""
    if not evidence:
        return []
    skills = await skills_repository.get_by_slugs(
        session, (item.skill_slug for item in evidence)
    )
    rows = []
    skipped = 0
    for item in evidence:
        skill = skills.get(item.skill_slug)
        if skill is None:
            skipped += 1
            continue
        rows.append(
            SkillEvidence(
                application_id=application_id,
                skill_id=skill.id,
                source=EvidenceSource.DETECTED,
                provider=CodeHostingProvider.GITHUB,
                repository_full_name=item.repository_full_name,
                repository_url=item.repository_url,
                file_path=item.file_path,
                evidence_url=item.evidence_url,
                last_activity_at=item.last_activity_at,
            )
        )
    if skipped:
        logger.warning(
            "detected evidence skipped, skill not in catalog "
            "(application=%s, skipped=%d)",
            application_id,
            skipped,
        )
    return rows
