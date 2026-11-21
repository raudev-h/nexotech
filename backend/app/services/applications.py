"""Application rules (spec 002-postulaciones §10.2)."""

import asyncio
import logging
import uuid
from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    ApplicationAlreadyExistsException,
    ApplicationRequiresEvidenceSourceException,
    CodeHostUnavailableException,
    InvalidCodeHostAccountsException,
    InvalidDeclaredSkillsException,
    JobOpeningNotAcceptingApplicationsException,
    RepoAnalysisConsentRequiredException,
)
from app.core.ports import AccountCheck, AccountCheckOutcome, CodeHostVerifier
from app.models import Skill
from app.models.enums import CodeHostingProvider, JobOpeningStatus
from app.repositories import applications as applications_repository
from app.repositories import skills as skills_repository
from app.schemas.applications import ApplicationCreate
from app.services import job_openings as job_openings_service

MAX_DECLARED_SKILLS = 15
INVALID_ACCOUNT_OUTCOMES = frozenset(
    {AccountCheckOutcome.USER_NOT_FOUND, AccountCheckOutcome.ACCOUNT_IS_ORGANIZATION}
)

logger = logging.getLogger(__name__)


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


async def _verify_before_deadline(
    verifier: CodeHostVerifier,
    provider: CodeHostingProvider,
    username: str,
    deadline: float,
) -> AccountCheck:
    """One check bounded by the common deadline; hitting it means unavailable."""
    try:
        async with asyncio.timeout_at(deadline):
            return await verifier.verify(provider, username)
    except TimeoutError:
        # Provider only: the username is personal data (RNF-BE-29).
        logger.warning("%s check timed out", provider.value)
        return AccountCheck(AccountCheckOutcome.UNAVAILABLE)


async def _check_accounts(
    verifier: CodeHostVerifier, data: ApplicationCreate
) -> dict[str, AccountCheck]:
    """Checks the accounts present in parallel, keyed by their ``fields`` name.

    Each check has its own timeout against one shared deadline (a single
    timeout around ``gather`` would discard the results that did arrive, §6.5).
    Raises per §6.4: 422 wins over 503; nothing is saved.
    """
    accounts = {
        "github_username": (CodeHostingProvider.GITHUB, data.github_username),
        "gitlab_username": (CodeHostingProvider.GITLAB, data.gitlab_username),
    }
    requested = {
        field: (provider, username)
        for field, (provider, username) in accounts.items()
        if username
    }
    if not requested:
        return {}
    deadline = asyncio.get_running_loop().time() + verifier.timeout_seconds
    results = await asyncio.gather(
        *(
            _verify_before_deadline(verifier, provider, username, deadline)
            for provider, username in requested.values()
        )
    )
    checks = dict(zip(requested, results, strict=True))

    not_valid = {
        field: [check.outcome.value]
        for field, check in checks.items()
        if check.outcome != AccountCheckOutcome.VALID
    }
    if any(check.outcome in INVALID_ACCOUNT_OUTCOMES for check in checks.values()):
        raise InvalidCodeHostAccountsException(fields=not_valid)
    if not_valid:
        raise CodeHostUnavailableException(fields=not_valid)
    return checks


async def create(
    session: AsyncSession,
    raw_job_opening_id: str,
    data: ApplicationCreate,
    verifier: CodeHostVerifier,
) -> None:
    """Steps 2 to 8 of §10.2: job opening, evidence source, duplicate email,
    declared skills and external account checks."""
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
    # Step 7: end the read transaction so the pooled connection is not held
    # while waiting on GitHub/GitLab (P-05).
    await session.commit()
    # Step 8.
    await _check_accounts(verifier, data)
    # Next (T-BE-02.05 onwards): persistence, using the canonical usernames
    # returned by ``_check_accounts``.
