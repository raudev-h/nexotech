"""Ports towards external services.

Business code depends on these ``Protocol`` types, never on a concrete client.
The real implementations live in ``app/integrations/``; the test doubles live
in ``tests/fakes.py``.
"""

from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum
from typing import Protocol


class AccountCheckOutcome(StrEnum):
    """Result of checking a GitHub account.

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
    """Outcome of the check plus, when valid, GitHub's canonical name."""

    outcome: AccountCheckOutcome
    # Username as the provider returns it (spec §6.2); only set when VALID.
    canonical_username: str | None = None


@dataclass(frozen=True)
class RepositoryInfo:
    """Public repository metadata (plan 003 P-02, spec 003 §7.1)."""

    full_name: str
    # Web address of the repo: REST ``html_url`` / GraphQL ``url``, never the
    # API one (spec §7.4).
    url: str
    default_branch: str
    # GitHub's ``pushed_at``, not ``updated_at`` (spec §7.1).
    # Timezone-aware (UTC).
    last_activity_at: datetime
    is_fork: bool
    is_archived: bool
    owner: str


@dataclass(frozen=True)
class TreeEntry:
    """One entry of a repository tree (plan 003 P-02, spec 003 §7.2)."""

    path: str
    is_file: bool
    # ``None`` for folders (spec §7.2).
    size_bytes: int | None


# Percentage of code per language, e.g. {"Python": 62.5} (plan 003 P-02).
LanguageShares = dict[str, float]


class CodeHostVerifier(Protocol):
    """Checks that a user exists on GitHub.

    GitHub only since spec 002 v0.5: GitLab left the MVP.

    Never raises for provider errors: they are converted to ``UNAVAILABLE``.
    ``timeout_seconds`` is read-only: implementations may expose a plain
    attribute or compute it on access.
    """

    @property
    def timeout_seconds(self) -> float:
        """Deadline the service applies to the check (spec §6.5)."""
        ...

    async def verify(self, username: str) -> AccountCheck: ...


class GitHubReadErrorKind(StrEnum):
    """Class of failure of a GitHub read (plan 003 P-01, spec 003 §6.3).

    The service decides what to do with each class (spec §6.3).
    """

    # 404, 409 or redirect when reading the tree, the languages or a file
    # (empty, deleted or renamed repo). The service skips the repo or file.
    REPOSITORY = "repository"
    # Network error, timeout or 5xx.
    TRANSIENT = "transient"
    # Rate limit exhausted (403/429 with no quota left).
    RATE_LIMITED = "rate_limited"
    # 401: the server token was rejected.
    TOKEN_REJECTED = "token_rejected"
    # Anything else, including a 403 that is not the rate limit and malformed
    # responses. On the pinned repositories the service goes on with a WARNING.
    UNEXPECTED = "unexpected"


class GitHubReadError(Exception):
    """A GitHub read failed (plan 003 P-01).

    The message only carries the class and the status code, never the
    username, repository or file (spec 003 §14).
    """

    def __init__(self, kind: GitHubReadErrorKind, *, status_code: int | None = None):
        super().__init__(f"GitHub read failed: kind={kind.value} status={status_code}")
        self.kind = kind
        self.status_code = status_code


class GitHubReader(Protocol):
    """Fine-grained, one-request-per-method reads of GitHub (plan 003 P-01).

    The service applies retries, budget and deadline (spec §6.3), so every
    method raises ``GitHubReadError`` on failure. A user that does not exist
    is not an error for ``list_repositories`` (404: empty list) nor for
    ``get_bio`` (``None``). In ``list_pinned_repositories`` it raises
    ``unexpected`` (GraphQL ``200`` with ``errors`` ``NOT_FOUND``).
    """

    @property
    def last_rate_limit_remaining(self) -> int | None:
        """``x-ratelimit-remaining`` of the last response, ``None`` if none yet
        (spec §6.5)."""
        ...

    async def rate_limit_remaining(self) -> int:
        """Requests left in the quota; this call does not spend any."""
        ...

    async def list_repositories(self, username: str) -> list[RepositoryInfo]:
        """Public repositories owned by the user, most recently pushed first."""
        ...

    async def list_pinned_repositories(self, username: str) -> list[RepositoryInfo]:
        """Repositories pinned in the profile (GraphQL, plan P-11)."""
        ...

    async def get_languages(self, full_name: str) -> LanguageShares:
        """Share of code per language, in percent."""
        ...

    async def get_tree(self, full_name: str, branch: str) -> list[TreeEntry]:
        """Recursive tree of the branch."""
        ...

    async def get_file(self, full_name: str, branch: str, path: str) -> str | None:
        """Text of a file, or ``None`` if it cannot be decoded."""
        ...

    async def get_bio(self, username: str) -> str | None:
        """Profile bio: ``None`` if the user does not exist (404), ``""`` if
        the user has no bio."""
        ...


@dataclass(frozen=True)
class PromptRequirement:
    """One requirement as the LLM sees it (spec 005 §6.1, plan P-04)."""

    skill_name: str
    requirement_type: str
    status: str
    repository_count: int
    # Date only: the time adds nothing to the prose.
    last_activity_at: date | None


@dataclass(frozen=True)
class FeedbackPromptInput:
    """Whitelist of what reaches the LLM (spec 005 §6.1, RF-F6-02.9, RNF-BE-08).

    It is the only argument of ``LLMProvider``, so nothing outside these fields
    can be sent: no name, email, usernames, repositories, paths, URLs, score,
    description nor internal note. Plain strings keep ``core`` free of models.
    """

    language: str
    job_title: str
    seniority_level: str
    requirements: tuple[PromptRequirement, ...]
    rejection_reasons: tuple[str, ...]
    generated_without_analysis: bool


class LLMProviderError(Exception):
    """The LLM call failed (spec 005 plan P-14, P-16).

    ``code`` is ``llm_http_error`` or ``llm_invalid_response``. The message only
    carries the code: never the response body, the prompt nor the key.
    """

    def __init__(self, code: str):
        super().__init__(f"LLM call failed: code={code}")
        self.code = code


class LLMProvider(Protocol):
    """Writes the prose of a feedback draft (spec 005 D-01, RF-F6-02.14)."""

    async def write_feedback_prose(self, prompt_input: FeedbackPromptInput) -> str:
        """Return the raw text of the model (JSON with the four parts).

        Raises ``LLMProviderError`` on any failure of the call.
        """
