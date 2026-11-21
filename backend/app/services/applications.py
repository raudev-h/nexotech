"""Application rules (spec 002-postulaciones §10.2)."""

import uuid
from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    ApplicationAlreadyExistsException,
    ApplicationRequiresEvidenceSourceException,
    InvalidDeclaredSkillsException,
    JobOpeningNotAcceptingApplicationsException,
    RepoAnalysisConsentRequiredException,
)
from app.core.ports import CodeHostVerifier
from app.models import Skill
from app.models.enums import JobOpeningStatus
from app.repositories import applications as applications_repository
from app.repositories import skills as skills_repository
from app.schemas.applications import ApplicationCreate
from app.services import job_openings as job_openings_service

MAX_DECLARED_SKILLS = 15


async def _load_declared_skills(
    session: AsyncSession, skill_ids: Sequence[uuid.UUID]
) -> list[Skill]:
    """All declared-skill rules at once, reported under ``declared_skill_ids``."""
    reasons: list[str] = []
    fields: dict[str, list[str]] = {}

    if len(skill_ids) > MAX_DECLARED_SKILLS:
        reasons.append("too_many_declared_skills")
    if len(set(skill_ids)) != len(skill_ids):
        reasons.append("duplicate_skill")
    # The catalog is only queried for a list that could be valid: an oversized
    # one would exceed the driver's 32 767 query parameters and fail as a 503.
    skills: dict[uuid.UUID, Skill] = {}
    if len(skill_ids) <= MAX_DECLARED_SKILLS:
        skills = await skills_repository.get_by_ids(session, skill_ids)
        unknown_ids = [
            str(skill_id)
            for skill_id in dict.fromkeys(skill_ids)
            if skill_id not in skills
        ]
        if unknown_ids:
            reasons.append("unknown_skill")
            fields["unknown_skill_ids"] = unknown_ids

    if reasons:
        fields["declared_skill_ids"] = reasons
        raise InvalidDeclaredSkillsException(fields=fields)
    return [skills[skill_id] for skill_id in skill_ids]


async def create(
    session: AsyncSession,
    raw_job_opening_id: str,
    data: ApplicationCreate,
    verifier: CodeHostVerifier,
) -> None:
    """Steps 2 to 6 of §10.2: job opening, evidence source, duplicate email and
    declared skills checks."""
    # Step 2: a malformed id, a missing opening and a draft are all a 404.
    job_opening = await job_openings_service.get_public(session, raw_job_opening_id)
    # Step 3.
    if job_opening.status == JobOpeningStatus.CLOSED:
        raise JobOpeningNotAcceptingApplicationsException()
    # Step 4.
    has_account = bool(data.github_username or data.gitlab_username)
    if not has_account and not data.declared_skill_ids:
        raise ApplicationRequiresEvidenceSourceException()
    if has_account and not data.repo_analysis_consent:
        raise RepoAnalysisConsentRequiredException()
    # Step 5.
    if await applications_repository.email_exists(
        session, job_opening.id, data.candidate_email
    ):
        raise ApplicationAlreadyExistsException()
    # Step 6.
    await _load_declared_skills(session, data.declared_skill_ids)
    # Next (T-BE-02.04 onwards): external check with ``verifier`` and
    # persistence.
