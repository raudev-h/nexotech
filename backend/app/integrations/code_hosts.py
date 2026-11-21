"""Shared HTTP client, settings and verifier for the code-host account check.

``HttpCodeHostVerifier`` is the real ``CodeHostVerifier``: it dispatches each
check to ``github.verify_user`` or ``gitlab.verify_user`` by provider.

One ``httpx.AsyncClient`` per process serves every GitHub/GitLab check: it
reuses the TLS connection with the host, since a new handshake costs about
100-300 ms and would eat into the 2 s budget of RNF-BE-10.

Settings come from the environment:
- ``CODE_HOST_VERIFY_TIMEOUT_SECONDS``: timeout per request (default 1.5).
- ``GITLAB_BASE_URL``: GitLab instance (default https://gitlab.com).
"""

import logging
import math
import os
from functools import lru_cache

import httpx

from app.core.ports import AccountCheck
from app.models.enums import CodeHostingProvider

DEFAULT_VERIFY_TIMEOUT_SECONDS = 1.5
DEFAULT_GITLAB_BASE_URL = "https://gitlab.com"

# httpx logs an INFO line with the full URL of each request, and the URL
# carries the GitHub/GitLab username. The spec forbids logging it (spec 002
# §12, RNF-BE-29), so keep these loggers at WARNING.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)


def get_verify_timeout_seconds() -> float:
    """Timeout of each verification request, from the environment."""
    raw = os.environ.get("CODE_HOST_VERIFY_TIMEOUT_SECONDS")
    if not raw:
        return DEFAULT_VERIFY_TIMEOUT_SECONDS
    error = "CODE_HOST_VERIFY_TIMEOUT_SECONDS must be a positive number of seconds"
    try:
        value = float(raw)
    except ValueError:
        raise RuntimeError(error) from None
    # float() accepts "nan" and "inf", which are not a usable timeout.
    if not math.isfinite(value) or value <= 0:
        raise RuntimeError(error)
    return value


def get_gitlab_base_url() -> str:
    """GitLab base URL without trailing slash, from the environment."""
    raw = os.environ.get("GITLAB_BASE_URL", "").strip()
    if not raw:
        return DEFAULT_GITLAB_BASE_URL
    return raw.rstrip("/")


@lru_cache(maxsize=1)
def get_http_client() -> httpx.AsyncClient:
    """Process-wide client, created on first use (not at import time).

    No default authentication headers: the GitHub token is sent per request
    (T-BE-01.03) so it can never reach GitLab through a shared client.
    """
    return httpx.AsyncClient(
        follow_redirects=False,
        timeout=get_verify_timeout_seconds(),
    )


async def close_http_client() -> None:
    """Close the client on shutdown, only if it was ever created."""
    if get_http_client.cache_info().currsize:
        await get_http_client().aclose()
        get_http_client.cache_clear()


class HttpCodeHostVerifier:
    """Real ``CodeHostVerifier`` backed by the GitHub and GitLab HTTP APIs."""

    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        # Resolved lazily in verify() so building the verifier never touches
        # the environment or creates the shared client.
        self._client = client

    @property
    def timeout_seconds(self) -> float:
        return get_verify_timeout_seconds()

    async def verify(
        self, provider: CodeHostingProvider, username: str
    ) -> AccountCheck:
        # Imported here: gitlab.py imports get_gitlab_base_url from this module.
        from app.integrations import github, gitlab

        client = self._client if self._client is not None else get_http_client()
        match provider:
            case CodeHostingProvider.GITHUB:
                return await github.verify_user(client, username)
            case CodeHostingProvider.GITLAB:
                return await gitlab.verify_user(client, username)
        raise ValueError(f"Unsupported code hosting provider: {provider!r}")
