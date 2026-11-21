"""Ports towards external services.

Business code depends on these ``Protocol`` types, never on a concrete client.
The real implementations live in ``app/integrations/``; the test doubles live
in ``tests/fakes.py``.
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

from app.models.enums import CodeHostingProvider


class AccountCheckOutcome(StrEnum):
    """Result of checking an account on a code hosting provider.

    The last three values are also the reasons the API returns in ``fields``
    (spec 002-postulaciones §10.3), so the service copies them without
    translating.
    """

    VALID = "valid"
    USER_NOT_FOUND = "user_not_found"
    ACCOUNT_IS_ORGANIZATION = "account_is_organization"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True)
class AccountCheck:
    """Outcome of one check plus, when valid, the provider's canonical name."""

    outcome: AccountCheckOutcome
    # Username as the provider returns it (spec §6.2); only set when VALID.
    canonical_username: str | None = None


class CodeHostVerifier(Protocol):
    """Checks that a user exists on GitHub or GitLab.

    Never raises for provider errors: they are converted to ``UNAVAILABLE``.
    ``timeout_seconds`` is read-only: implementations may expose a plain
    attribute or compute it on access.
    """

    @property
    def timeout_seconds(self) -> float:
        """Common deadline the service applies to every check (spec §6.5)."""
        ...

    async def verify(
        self, provider: CodeHostingProvider, username: str
    ) -> AccountCheck: ...
