"""Fit score cache (spec 004 §7.2, §7.4; plan 004 P-01, P-07, P-10).

The score is computed by the pure ``calculate_fit``; this module loads the
data, calls it and stores the result on each application. It never commits and
never touches decision columns.
"""

import uuid
from collections.abc import Sequence
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Application, JobOpeningRequirement, Skill, SkillEvidence
from app.repositories import applications as applications_repository
from app.services.analysis_settings import (
    get_evidence_recent_activity_months,
    get_evidence_strong_min_repositories,
)
from app.services.fit import EvidenceThresholds, FitRequirementInput, calculate_fit
from app.services.verified_profile import ProfileEvidence, ProfileSkill


def thresholds() -> EvidenceThresholds:
    """Current thresholds; the settings are read on every call (spec 004 §7.3)."""
    return EvidenceThresholds(
        min_repositories=get_evidence_strong_min_repositories(),
        recent_months=get_evidence_recent_activity_months(),
    )


def profile_skill(skill: Skill) -> ProfileSkill:
    """Shared by recompute_fit (T-BE-02.01) and the detail (P-14)."""
    return ProfileSkill(skill.slug, skill.name, skill.category)


def profile_evidence(row: SkillEvidence) -> ProfileEvidence:
    """Evidence row (skill loaded) to its pure form; shared by recompute_fit
    (T-BE-02.01) and the detail (P-14)."""
    return ProfileEvidence(
        skill=profile_skill(row.skill),
        source=row.source,
        repository_full_name=row.repository_full_name,
        repository_url=row.repository_url,
        file_path=row.file_path,
        evidence_url=row.evidence_url,
        last_activity_at=row.last_activity_at,
    )


async def recompute_job_opening(
    session: AsyncSession, job_opening_id: uuid.UUID, *, now: datetime
) -> int:
    """Recompute and store the fit cache of every application of an opening.

    Locks the applications first (serializes with the analysis save), then two
    loads: requirements and evidence. Returns the number of applications
    recomputed. Does not commit (spec 004 §7.2)."""
    applications = await applications_repository.lock_job_opening_applications(
        session, job_opening_id
    )
    if not applications:
        return 0
    (
        requirement_rows,
        evidence_by_application,
    ) = await applications_repository.get_job_opening_fit_inputs(
        session, job_opening_id, [application.id for application in applications]
    )
    requirements = requirements_input(requirement_rows)
    current = thresholds()
    for application in applications:
        _assign_fit(
            application,
            requirements,
            evidence_by_application.get(application.id, []),
            now,
            current,
        )
    return len(applications)


async def recompute_fit(
    session: AsyncSession, application_id: uuid.UUID, *, now: datetime
) -> None:
    """Recompute and store the fit cache of one application (spec 004 §7.2).

    Its callers already have the application in the session, so ``session.get``
    does not query; then two loads: requirements and evidence. Does not commit."""
    application = await session.get(Application, application_id)
    if application is None:
        raise ValueError("application not found")
    (
        requirement_rows,
        evidence_by_application,
    ) = await applications_repository.get_job_opening_fit_inputs(
        session, application.job_opening_id, [application_id]
    )
    _assign_fit(
        application,
        requirements_input(requirement_rows),
        evidence_by_application.get(application_id, []),
        now,
        thresholds(),
    )


def requirements_input(
    rows: Sequence[JobOpeningRequirement],
) -> list[FitRequirementInput]:
    """Requirement rows (skill loaded) to the input of ``calculate_fit``."""
    return [
        FitRequirementInput(profile_skill(row.skill), row.requirement_type)
        for row in rows
    ]


def _assign_fit(
    application: Application,
    requirements: list[FitRequirementInput],
    evidence_rows: Sequence[SkillEvidence],
    now: datetime,
    current: EvidenceThresholds,
) -> None:
    result = calculate_fit(
        requirements,
        [profile_evidence(row) for row in evidence_rows],
        reference_time=now,
        thresholds=current,
    )
    application.fit_score = result.score
    application.covers_all_required_skills = result.covers_all_required_skills
    application.fit_computed_at = now
