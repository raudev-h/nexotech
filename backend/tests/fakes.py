"""Test doubles for the external ports (T-BE-01.01, spec 002-postulaciones §6.1)."""

import asyncio

from app.core.ports import AccountCheck, AccountCheckOutcome


class FakeCodeHostVerifier:
    """In-memory ``CodeHostVerifier``: never touches GitHub.

    Unconfigured usernames resolve to a valid account whose canonical username
    is the one requested. Every call is recorded in ``calls``.
    """

    def __init__(
        self,
        *,
        results: dict[str, AccountCheck] | None = None,
        delay_seconds: float = 0,
        barrier: asyncio.Barrier | None = None,
        timeout_seconds: float = 1.5,
    ) -> None:
        self.results = results or {}
        self.delay_seconds = delay_seconds
        # Lets a concurrency test hold two requests at the external call (P-11).
        self.barrier = barrier
        self.timeout_seconds = timeout_seconds
        self.calls: list[str] = []

    async def verify(self, username: str) -> AccountCheck:
        self.calls.append(username)
        if self.barrier is not None:
            await self.barrier.wait()
        if self.delay_seconds:
            await asyncio.sleep(self.delay_seconds)
        return self.results.get(
            username,
            AccountCheck(AccountCheckOutcome.VALID, canonical_username=username),
        )
