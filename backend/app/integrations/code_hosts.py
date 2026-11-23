"""Shared HTTP client, settings and verifier for the GitHub account check.

``HttpCodeHostVerifier`` is the real ``CodeHostVerifier``: it calls
``github.verify_user`` (GitHub only since spec 002 v0.5).

One ``httpx.AsyncClient`` per process serves every GitHub check: it reuses the
TLS connection with the host, since a new handshake costs about 100-300 ms and
would eat into the 2 s budget of RNF-BE-10.

Settings come from the environment:
- ``CODE_HOST_VERIFY_TIMEOUT_SECONDS``: timeout per request (default 1.5).
"""

import logging
import math
import os
from functools import lru_cache

import httpx

from app.core.ports import AccountCheck
from app.integrations import github

DEFAULT_VERIFY_TIMEOUT_SECONDS = 1.5

# httpx logs an INFO line with the full URL of each request, and the URL
# carries the GitHub username. The spec forbids logging it (spec 002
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


@lru_cache(maxsize=1)
def get_http_client() -> httpx.AsyncClient:
    """Process-wide client, created on first use (not at import time).

    No default authentication headers: the GitHub token is sent per request
    (T-BE-01.03), only in the requests that need it.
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
    """Real ``CodeHostVerifier`` backed by the GitHub HTTP API."""

    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        # Resolved lazily in verify() so building the verifier never touches
        # the environment or creates the shared client.
        self._client = client

    @property
    def timeout_seconds(self) -> float:
        return get_verify_timeout_seconds()

    async def verify(self, username: str) -> AccountCheck:
        client = self._client if self._client is not None else get_http_client()
        return await github.verify_user(client, username)
