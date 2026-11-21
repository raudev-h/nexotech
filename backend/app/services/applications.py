"""Application rules (spec 002-postulaciones §10.2)."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    ApplicationRequiresEvidenceSourceException,
    JobOpeningNotAcceptingApplicationsException,
    RepoAnalysisConsentRequiredException,
)
from app.core.ports import CodeHostVerifier
from app.models.enums import JobOpeningStatus
from app.schemas.applications import ApplicationCreate
from app.services import job_openings as job_openings_service


async def create(
    session: AsyncSession,
    raw_job_opening_id: str,
    data: ApplicationCreate,
    verifier: CodeHostVerifier,
) -> None:
    """Steps 2 to 4 of §10.2: job opening and evidence source checks."""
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
    # Next (T-BE-02.03 onwards): duplicate email, declared skills, external
    # check with ``verifier`` and persistence.
