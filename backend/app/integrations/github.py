"""GitHub account verification (spec 002-postulaciones §6.3).

Calls ``GET /users/{username}`` and maps the answer to an ``AccountCheck``.
Anything the spec table does not foresee counts as ``UNAVAILABLE`` and
``verify_user`` never raises. Each call writes at most one log record, with the
provider and the HTTP status only: never the username, the URL, the token or
the response body (spec §6.3, §12).
"""

import logging
import os
from urllib.parse import quote

import httpx

from app.core.ports import AccountCheck, AccountCheckOutcome

logger = logging.getLogger(__name__)

GITHUB_API_URL = "https://api.github.com"
GITHUB_ACCEPT_HEADER = "application/vnd.github+json"
GITHUB_API_VERSION = "2022-11-28"
GITHUB_USER_AGENT = "nexotech-backend"


def _is_rate_limited(response: httpx.Response) -> bool:
    """Tell a rate-limit answer from a plain 403/429 by its headers."""
    return (
        response.headers.get("x-ratelimit-remaining") == "0"
        or "retry-after" in response.headers
    )


def _check_from_ok_body(response: httpx.Response) -> AccountCheck:
    """Map a 200 response body to an ``AccountCheck``."""
    try:
        body = response.json()
    except ValueError:
        body = None  # Not JSON: handled as an unexpected response below.

    match body:
        case {"type": "User", "login": str(login)}:
            # Keep the login GitHub returns: it fixes the letter case the
            # applicant typed (spec §6.2).
            return AccountCheck(AccountCheckOutcome.VALID, canonical_username=login)
        case {"type": "Organization"}:
            return AccountCheck(AccountCheckOutcome.ACCOUNT_IS_ORGANIZATION)
        case _:
            logger.error("Unexpected GitHub response: HTTP %s", response.status_code)
            return AccountCheck(AccountCheckOutcome.UNAVAILABLE)


async def verify_user(client: httpx.AsyncClient, username: str) -> AccountCheck:
    """Check that ``username`` is a GitHub user account (not an organization).

    The token is read from the environment on every call and sent in this
    request's headers, never set on the shared client: that client also talks
    to GitLab and must not be able to leak the GitHub token to it.
    """
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    # A non-ASCII token cannot go in an HTTP header: treat it as missing.
    if not token or not token.isascii():
        logger.error(
            "GITHUB_TOKEN is not set or is not a valid token: "
            "GitHub accounts cannot be verified"
        )
        return AccountCheck(AccountCheckOutcome.UNAVAILABLE)

    headers = {
        "Accept": GITHUB_ACCEPT_HEADER,
        "X-GitHub-Api-Version": GITHUB_API_VERSION,
        "User-Agent": GITHUB_USER_AGENT,
        "Authorization": f"Bearer {token}",
    }
    # Callers validate the username format; quoting it as well keeps "../" or
    # "?" from changing the GitHub path the token is sent to.
    url = f"{GITHUB_API_URL}/users/{quote(username, safe='')}"
    try:
        response = await client.get(url, headers=headers)
    except httpx.TransportError as exc:  # Includes timeouts and network down.
        # Log the exception type only: its text can include the URL (the
        # username) or, for header errors, the token itself.
        logger.warning("GitHub request failed: %s", type(exc).__name__)
        return AccountCheck(AccountCheckOutcome.UNAVAILABLE)
    except httpx.HTTPError as exc:  # Decoding errors, invalid URL, etc.
        logger.error("Unexpected GitHub response: %s", type(exc).__name__)
        return AccountCheck(AccountCheckOutcome.UNAVAILABLE)

    status = response.status_code
    match status:
        case 200:
            return _check_from_ok_body(response)
        case 404:
            return AccountCheck(AccountCheckOutcome.USER_NOT_FOUND)
        case 401:
            logger.error("GitHub rejected GITHUB_TOKEN: HTTP %s", status)
        case 403 | 429 if _is_rate_limited(response):
            logger.warning("GitHub rate limit exhausted: HTTP %s", status)
        case _ if status >= 500:
            logger.warning("GitHub server error: HTTP %s", status)
        case _:
            logger.error("Unexpected GitHub response: HTTP %s", status)
    return AccountCheck(AccountCheckOutcome.UNAVAILABLE)
