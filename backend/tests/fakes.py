"""Test doubles for the external ports (T-BE-01.01, spec 002-postulaciones §6.1)."""

import asyncio
import json
from collections.abc import Sequence
from dataclasses import asdict
from datetime import datetime
from typing import Any
from uuid import UUID

from app.core.ports import (
    AccountCheck,
    AccountCheckOutcome,
    FeedbackPromptInput,
    LanguageShares,
    LLMProviderError,
    RepositoryInfo,
    TreeEntry,
)
from app.services.analysis_launcher import LaunchMode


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


# A response key is the method name followed by its arguments (plan 003 §10).
CallKey = tuple[Any, ...]

_DEFAULT_RESPONSES: dict[str, Any] = {
    "rate_limit_remaining": 5000,
    "list_repositories": [],
    "list_pinned_repositories": [],
    "get_languages": {},
    "get_tree": [],
    "get_file": "",
    "get_bio": "",
}


class FakeGitHubReader:
    """In-memory ``GitHubReader``: never touches GitHub (plan 003 P-01, §10).

    - ``responses``: key -> value, or a ``GitHubReadError`` (any exception) that is raised.
      The key is the method name plus its arguments, e.g.
      ``("get_tree", "octocat/app", "main")``.
    - ``sequences``: key -> outcomes consumed one per call, in order; the last
      one repeats. A sequence wins over ``responses`` for the same key.
    - Unconfigured calls return a default (empty list, empty dict, ``""``,
      5000 remaining).
    - ``remaining``: key -> ``x-ratelimit-remaining`` of that response (also
      when it raises). Other responses use ``default_remaining``.
      Does not apply to ``rate_limit_remaining``, which sets
      ``last_rate_limit_remaining`` with its own value.
    - ``delay_seconds`` delays every response (for the 60 s deadline test).
    - ``calls`` records every call in order, before the delay.
    """

    def __init__(
        self,
        *,
        responses: dict[CallKey, Any] | None = None,
        sequences: dict[CallKey, Sequence[Any]] | None = None,
        remaining: dict[CallKey, int] | None = None,
        default_remaining: int = 4000,
        delay_seconds: float = 0,
    ) -> None:
        for key, seq in (sequences or {}).items():
            if not seq:
                raise ValueError(f"empty sequence for {key}")
        self.responses = responses or {}
        self.sequences = {key: list(seq) for key, seq in (sequences or {}).items()}
        self.remaining = remaining or {}
        self.default_remaining = default_remaining
        self.delay_seconds = delay_seconds
        self.calls: list[tuple[str, tuple]] = []
        self._last_remaining: int | None = None

    @property
    def last_rate_limit_remaining(self) -> int | None:
        return self._last_remaining

    async def _respond(self, method: str, *args: Any) -> Any:
        key = (method, *args)
        self.calls.append((method, args))
        if self.delay_seconds:
            await asyncio.sleep(self.delay_seconds)
        self._last_remaining = self.remaining.get(key, self.default_remaining)
        if key in self.sequences:
            queue = self.sequences[key]
            outcome = queue.pop(0) if len(queue) > 1 else queue[0]
        else:
            outcome = self.responses.get(key, _DEFAULT_RESPONSES[method])
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    async def rate_limit_remaining(self) -> int:
        value = await self._respond("rate_limit_remaining")
        self._last_remaining = value
        return value

    async def list_repositories(self, username: str) -> list[RepositoryInfo]:
        return await self._respond("list_repositories", username)

    async def list_pinned_repositories(self, username: str) -> list[RepositoryInfo]:
        return await self._respond("list_pinned_repositories", username)

    async def get_languages(self, full_name: str) -> LanguageShares:
        return await self._respond("get_languages", full_name)

    async def get_tree(self, full_name: str, branch: str) -> list[TreeEntry]:
        return await self._respond("get_tree", full_name, branch)

    async def get_file(self, full_name: str, branch: str, path: str) -> str | None:
        return await self._respond("get_file", full_name, branch, path)

    async def get_bio(self, username: str) -> str | None:
        return await self._respond("get_bio", username)


class RecordingLauncher:
    """Stand-in for ``AnalysisLauncher`` in the whole suite (plan 003 P-05).

    Only notes ``(application_id, mode, started_at)`` in ``launched``: no task
    is created, so nothing survives the end of a test.
    """

    def __init__(self) -> None:
        self.launched: list[tuple[UUID, LaunchMode, datetime | None]] = []

    def launch(
        self,
        application_id: UUID,
        mode: LaunchMode,
        started_at: datetime | None = None,
    ) -> None:
        self.launched.append((application_id, mode, started_at))

    async def shutdown(self) -> None:
        return None


class FakeLLMProvider:
    """In-memory ``LLMProvider`` (plan 005 P-14): never touches the network.

    Modes: ``ok``, ``error`` (``LLMProviderError``), ``crash`` (``RuntimeError``
    whose message holds the prompt, to prove it is never logged), ``wait``
    (blocks on ``release``; ``started`` is set on entry), ``invalid_json``,
    ``url`` and ``foreign_skill`` (output the validator must reject).
    """

    def __init__(self, mode: str = "ok", response: str | None = None) -> None:
        self.mode = mode
        self.response = response
        self.calls: list[FeedbackPromptInput] = []
        self.started = asyncio.Event()
        self.release = asyncio.Event()

    @staticmethod
    def _parts(**overrides: str) -> str:
        parts = {
            "thanks": "Thank you for applying.",
            "strengths_intro": "These are your strengths.",
            "gaps_intro": "These are areas to grow.",
            "learning_path_intro": "These resources can help.",
        }
        return json.dumps({**parts, **overrides})

    async def write_feedback_prose(self, prompt_input: FeedbackPromptInput) -> str:
        self.calls.append(prompt_input)
        if self.mode == "error":
            raise LLMProviderError("llm_http_error")
        if self.mode == "crash":
            raise RuntimeError(json.dumps(asdict(prompt_input), default=str))
        if self.mode == "wait":
            self.started.set()
            await self.release.wait()
        if self.mode == "invalid_json":
            return "this is not json"
        if self.mode == "url":
            return self._parts(thanks="Visit https://example.com for more.")
        if self.mode == "foreign_skill":
            return self._parts(gaps_intro="You could learn Django.")
        if self.response is not None:
            return self.response
        return self._parts()
