"""Test doubles for the external ports (T-BE-01.01, spec 002-postulaciones §6.1)."""

import asyncio

from app.core.ports import AccountCheck, AccountCheckOutcome
from app.models.enums import CodeHostingProvider


class FakeCodeHostVerifier:
    """In-memory ``CodeHostVerifier``: never touches GitHub or GitLab.

    Unconfigured ``(provider, username)`` pairs resolve to a valid account whose
    canonical username is the one requested. Every call is recorded in ``calls``.
    """

    def __init__(
        self,
        *,
        results: dict[tuple[CodeHostingProvider, str], AccountCheck] | None = None,
        delay_seconds: float = 0,
        delays: dict[tuple[CodeHostingProvider, str], float] | None = None,
        barrier: asyncio.Barrier | None = None,
        timeout_seconds: float = 1.5,
    ) -> None:
        self.results = results or {}
        self.delay_seconds = delay_seconds
        # Per-account delay; takes precedence over ``delay_seconds``.
        self.delays = delays or {}
        self.barrier = barrier
        self.timeout_seconds = timeout_seconds
        self.calls: list[tuple[CodeHostingProvider, str]] = []

    async def verify(
        self, provider: CodeHostingProvider, username: str
    ) -> AccountCheck:
        self.calls.append((provider, username))
        if self.barrier is not None:
            await self.barrier.wait()
        delay = self.delays.get((provider, username), self.delay_seconds)
        if delay:
            await asyncio.sleep(delay)
        return self.results.get(
            (provider, username),
            AccountCheck(AccountCheckOutcome.VALID, canonical_username=username),
        )
