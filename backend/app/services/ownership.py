"""Ownership verification of the GitHub account (spec 003 §8.2; plan P-10, P-12).

The order of the steps is the spec's: token, account, limit, already verified,
bio, result. Only the steps that call GitHub count towards the limit. The bio
is compared in memory: it is never stored nor logged, and the logs carry only
the application id.
"""

import asyncio
import logging
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    ApplicationHasNoAccountsException,
    CodeHostUnavailableException,
    TooManyOwnershipChecksException,
)
from app.core.ports import GitHubReader, GitHubReadError
from app.core.rate_limit import get_ownership_rate_limiter
from app.integrations.code_hosts import get_verify_timeout_seconds
from app.models import Application
from app.models.enums import OwnershipCheckResult
from app.repositories import applications as applications_repository
from app.services import applications as applications_service

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class OwnershipVerificationOutcome:
    application: Application
    # None: the account was already verified and GitHub was not called.
    check: OwnershipCheckResult | None


async def verify(
    session: AsyncSession, reader: GitHubReader, token: str | None
) -> OwnershipVerificationOutcome:
    application = await applications_service.get_for_tracking(session, token)  # 1
    username = application.github_username
    if username is None:  # 2
        raise ApplicationHasNoAccountsException()
    application_id = application.id
    code = application.ownership_challenge_code
    limiter = get_ownership_rate_limiter()
    key = (str(application_id), "ownership")
    now = datetime.now(UTC)
    if limiter.is_blocked(key, now):  # 3
        raise TooManyOwnershipChecksException()
    if application.github_ownership_verified_at is not None:  # 4
        return OwnershipVerificationOutcome(application, None)
    # End the read transaction so the pooled connection is not held while
    # waiting on GitHub (as spec 002 step 7).
    await session.commit()
    # Never released: failed reads count too (plan P-10). The commit above
    # awaits, so a concurrent request may have filled the limit since step 3:
    # acquire_attempt re-checks without awaiting and refuses past the limit.
    if not limiter.acquire_attempt(key, now):
        raise TooManyOwnershipChecksException()
    try:  # 5
        # Same deadline as the account check of spec 002 (spec 003 §8.2).
        async with asyncio.timeout(get_verify_timeout_seconds()):
            bio = await reader.get_bio(username)
    except (GitHubReadError, TimeoutError):
        logger.warning("ownership check unavailable for application %s", application_id)
        raise CodeHostUnavailableException() from None
    if bio is None:
        result = OwnershipCheckResult.USER_NOT_FOUND
    elif code in bio:
        result = OwnershipCheckResult.VERIFIED
        await applications_repository.verify_ownership(session, application_id, now)
        await session.commit()
        logger.info("ownership check %s for application %s", result, application_id)
        # Reloaded to return the winning date (the first verification wins).
        fresh = await applications_repository.get(
            session, application_id, with_requirements=False
        )
        return OwnershipVerificationOutcome(fresh or application, result)
    else:
        result = OwnershipCheckResult.CODE_NOT_FOUND
    logger.info("ownership check %s for application %s", result, application_id)
    return OwnershipVerificationOutcome(application, result)
