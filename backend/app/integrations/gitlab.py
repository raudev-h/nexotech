"""GitLab account verification (spec 002-postulaciones §6.2, §6.3).

Calls ``GET {base}/api/v4/users?username=...`` and maps the answer to an
``AccountCheck``. Anything the spec table does not foresee counts as
``UNAVAILABLE`` and ``verify_user`` never raises. Each call writes at most one
log record, with the provider and the HTTP status only: never the username or
the URL (spec §6.3, §12).
"""

import logging

import httpx

from app.core.ports import AccountCheck, AccountCheckOutcome
from app.integrations.code_hosts import get_gitlab_base_url

logger = logging.getLogger(__name__)

GITLAB_USERS_PATH = "/api/v4/users"
GITLAB_USER_AGENT = "nexotech-backend"


def _check_from_ok_body(response: httpx.Response) -> AccountCheck:
    """Map a 200 response body (a list of users) to an ``AccountCheck``."""
    try:
        body = response.json()
    except ValueError:
        body = None  # Not JSON: handled as an unexpected response below.

    match body:
        case []:
            return AccountCheck(AccountCheckOutcome.USER_NOT_FOUND)
        case [{"username": str(username), "state": "active"}]:
            # Keep the username GitLab returns: it fixes the letter case the
            # applicant typed (spec §6.2).
            return AccountCheck(AccountCheckOutcome.VALID, canonical_username=username)
        case [{"username": str(), "state": str()}]:
            # Blocked, deactivated, etc.: not a usable account.
            return AccountCheck(AccountCheckOutcome.USER_NOT_FOUND)
        case _:
            logger.error("Unexpected GitLab response: HTTP %s", response.status_code)
            return AccountCheck(AccountCheckOutcome.UNAVAILABLE)


async def verify_user(client: httpx.AsyncClient, username: str) -> AccountCheck:
    """Check that ``username`` is an active GitLab user.

    No credentials are sent: the public users endpoint is enough, and the
    shared client also talks to GitHub, whose token must never reach GitLab.
    """
    url = f"{get_gitlab_base_url()}{GITLAB_USERS_PATH}"
    try:
        response = await client.get(
            url,
            params={"username": username},
            headers={"User-Agent": GITLAB_USER_AGENT},
        )
    except httpx.TransportError as exc:  # Includes timeouts and network down.
        # Log the exception type only: its text can include the URL (the
        # username).
        logger.warning("GitLab request failed: %s", type(exc).__name__)
        return AccountCheck(AccountCheckOutcome.UNAVAILABLE)
    except httpx.InvalidURL as exc:  # Not an HTTPError: bad GITLAB_BASE_URL.
        logger.error("Invalid GitLab URL: %s", type(exc).__name__)
        return AccountCheck(AccountCheckOutcome.UNAVAILABLE)
    except httpx.HTTPError as exc:  # Decoding errors, etc.
        logger.error("Unexpected GitLab response: %s", type(exc).__name__)
        return AccountCheck(AccountCheckOutcome.UNAVAILABLE)

    status = response.status_code
    match status:
        case 200:
            return _check_from_ok_body(response)
        case 429:
            logger.warning("GitLab rate limit exhausted: HTTP %s", status)
        case _ if status >= 500:
            logger.warning("GitLab server error: HTTP %s", status)
        case _:
            logger.error("Unexpected GitLab response: HTTP %s", status)
    return AccountCheck(AccountCheckOutcome.UNAVAILABLE)
