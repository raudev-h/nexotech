"""T-BE-02.01: GitHubReader port, GitHubReadError and the test double (plan 003 P-01)."""

import asyncio
import time
from datetime import UTC, datetime
from enum import StrEnum

import pytest

from app.core.ports import (
    GitHubReader,
    GitHubReadError,
    GitHubReadErrorKind,
    RepositoryInfo,
    TreeEntry,
)
from tests.fakes import FakeGitHubReader


def _repo(full_name: str = "octocat/app") -> RepositoryInfo:
    return RepositoryInfo(
        full_name=full_name,
        url=f"https://github.com/{full_name}",
        default_branch="main",
        last_activity_at=datetime(2026, 1, 1, tzinfo=UTC),
        is_fork=False,
        is_archived=False,
        owner=full_name.split("/")[0],
    )


def test_read_error_kind_has_exactly_the_five_classes():
    # spec 003 §6.3, plan P-01
    assert issubclass(GitHubReadErrorKind, StrEnum)
    assert {k.value for k in GitHubReadErrorKind} == {
        "repository",
        "transient",
        "rate_limited",
        "token_rejected",
        "unexpected",
    }
    assert len(GitHubReadErrorKind) == 5


def test_read_error_exposes_kind_and_optional_status_code():
    # plan P-01
    error = GitHubReadError(GitHubReadErrorKind.UNEXPECTED, status_code=418)
    assert isinstance(error, Exception)
    assert error.kind is GitHubReadErrorKind.UNEXPECTED
    assert error.status_code == 418
    assert GitHubReadError(GitHubReadErrorKind.TRANSIENT).status_code is None


def test_read_error_status_code_zero_is_kept_not_treated_as_missing():
    # checklist: falsy non-string values
    assert (
        GitHubReadError(GitHubReadErrorKind.UNEXPECTED, status_code=0).status_code == 0
    )


def test_read_error_message_has_only_the_class_and_status_not_candidate_data():
    # spec 003 §14: no candidate data in messages
    error = GitHubReadError(GitHubReadErrorKind.REPOSITORY, status_code=404)
    text = f"{error!s} {error!r}"
    assert "repository" in text
    assert "404" in text
    assert "octocat" not in text


def test_fake_satisfies_the_github_reader_protocol():
    # plan P-01
    reader: GitHubReader = FakeGitHubReader()
    assert reader.last_rate_limit_remaining is None


async def test_fake_returns_defaults_for_unconfigured_calls():
    # plan P-01, spec 003 §6.3 H-10 (no repos is an empty list, bio absent is not an error)
    reader = FakeGitHubReader()
    assert await reader.list_repositories("ghost") == []
    assert await reader.list_pinned_repositories("ghost") == []
    assert await reader.get_languages("a/b") == {}
    assert await reader.get_tree("a/b", "main") == []
    assert await reader.get_file("a/b", "main", "README.md") == ""
    assert await reader.get_bio("ghost") == ""
    assert isinstance(await reader.rate_limit_remaining(), int)


async def test_fake_returns_the_response_configured_for_each_call():
    # plan P-01, §10
    tree = [TreeEntry("src/app.py", True, 10)]
    reader = FakeGitHubReader(
        responses={
            ("list_repositories", "octocat"): [_repo()],
            ("list_pinned_repositories", "octocat"): [_repo("octocat/pin")],
            ("get_languages", "octocat/app"): {"Python": 100.0},
            ("get_tree", "octocat/app", "main"): tree,
            ("get_file", "octocat/app", "main", "src/app.py"): "print(1)",
            ("get_bio", "octocat"): "hola",
            ("rate_limit_remaining",): 123,
        }
    )
    assert await reader.list_repositories("octocat") == [_repo()]
    assert await reader.list_pinned_repositories("octocat") == [_repo("octocat/pin")]
    assert await reader.get_languages("octocat/app") == {"Python": 100.0}
    assert await reader.get_tree("octocat/app", "main") == tree
    assert await reader.get_file("octocat/app", "main", "src/app.py") == "print(1)"
    assert await reader.get_bio("octocat") == "hola"
    assert await reader.rate_limit_remaining() == 123


async def test_fake_distinguishes_calls_by_arguments():
    # plan P-01: the key is method + arguments
    reader = FakeGitHubReader(responses={("get_languages", "a/one"): {"Go": 100.0}})
    assert await reader.get_languages("a/one") == {"Go": 100.0}
    assert await reader.get_languages("a/two") == {}


async def test_fake_returns_falsy_configured_values_instead_of_the_default():
    # checklist: falsy non-string values (0, [], {}, "", None)
    reader = FakeGitHubReader(
        responses={
            ("list_repositories", "u"): [],
            ("get_languages", "a/b"): {},
            ("get_bio", "u"): None,
            ("get_file", "a/b", "main", "x"): None,
            ("rate_limit_remaining",): 0,
        },
        sequences={("list_pinned_repositories", "u"): [[]]},
    )
    assert await reader.list_repositories("u") == []
    assert await reader.get_bio("u") is None
    assert await reader.get_file("a/b", "main", "x") is None
    assert await reader.rate_limit_remaining() == 0
    assert await reader.list_pinned_repositories("u") == []


async def test_fake_raises_the_configured_error():
    # spec 003 §6.3, plan P-01
    error = GitHubReadError(GitHubReadErrorKind.RATE_LIMITED)
    reader = FakeGitHubReader(responses={("get_tree", "a/b", "main"): error})
    with pytest.raises(GitHubReadError) as caught:
        await reader.get_tree("a/b", "main")
    assert caught.value is error
    assert caught.value.kind is GitHubReadErrorKind.RATE_LIMITED


async def test_fake_error_applies_only_to_the_configured_arguments():
    # plan P-01
    error = GitHubReadError(GitHubReadErrorKind.REPOSITORY)
    reader = FakeGitHubReader(responses={("get_tree", "a/bad", "main"): error})
    assert await reader.get_tree("a/ok", "main") == []
    with pytest.raises(GitHubReadError):
        await reader.get_tree("a/bad", "main")


async def test_fake_sequence_raises_transient_first_and_then_returns_the_value():
    # spec 003 §6.3 (one retry of transient), plan P-04
    reader = FakeGitHubReader(
        sequences={
            ("list_repositories", "u"): [
                GitHubReadError(GitHubReadErrorKind.TRANSIENT),
                [_repo()],
            ]
        }
    )
    with pytest.raises(GitHubReadError) as caught:
        await reader.list_repositories("u")
    assert caught.value.kind is GitHubReadErrorKind.TRANSIENT
    assert await reader.list_repositories("u") == [_repo()]


async def test_fake_sequence_repeats_the_last_outcome_when_exhausted():
    # plan P-01
    reader = FakeGitHubReader(sequences={("get_bio", "u"): ["uno", "dos"]})
    assert [await reader.get_bio("u") for _ in range(4)] == ["uno", "dos", "dos", "dos"]


async def test_fake_sequence_does_not_mutate_the_list_given_by_the_test():
    # checklist: shared mutable state between tests
    outcomes = ["uno", "dos"]
    reader = FakeGitHubReader(sequences={("get_bio", "u"): outcomes})
    await reader.get_bio("u")
    assert outcomes == ["uno", "dos"]


async def test_fake_delay_seconds_delays_every_response():
    # spec 003 §10 (60 s deadline), plan P-04
    reader = FakeGitHubReader(delay_seconds=0.05)
    start = time.monotonic()
    await reader.get_bio("u")
    assert time.monotonic() - start >= 0.045


async def test_fake_without_delay_responds_immediately():
    reader = FakeGitHubReader()
    start = time.monotonic()
    await reader.get_bio("u")
    assert time.monotonic() - start < 0.05


async def test_fake_slow_call_can_be_cut_by_a_timeout():
    # plan P-04: asyncio.timeout over a slow double
    reader = FakeGitHubReader(delay_seconds=1)
    with pytest.raises(TimeoutError):
        async with asyncio.timeout(0.05):
            await reader.list_repositories("u")


async def test_fake_last_rate_limit_remaining_is_none_before_any_call():
    # spec 003 §6.5
    assert FakeGitHubReader().last_rate_limit_remaining is None


async def test_fake_remaining_per_response_updates_last_rate_limit_remaining():
    # spec 003 §6.5: x-ratelimit-remaining of the last response
    reader = FakeGitHubReader(
        remaining={("get_languages", "a/b"): 7, ("get_tree", "a/b", "main"): 0},
        default_remaining=99,
    )
    await reader.get_bio("u")
    assert reader.last_rate_limit_remaining == 99
    await reader.get_languages("a/b")
    assert reader.last_rate_limit_remaining == 7
    await reader.get_tree("a/b", "main")
    assert reader.last_rate_limit_remaining == 0


async def test_fake_remaining_is_updated_also_when_the_response_is_an_error():
    # spec 003 §6.5: the header comes with error responses too
    reader = FakeGitHubReader(
        responses={
            ("get_file", "a/b", "main", "x"): GitHubReadError(
                GitHubReadErrorKind.REPOSITORY
            )
        },
        remaining={("get_file", "a/b", "main", "x"): 3},
    )
    with pytest.raises(GitHubReadError):
        await reader.get_file("a/b", "main", "x")
    assert reader.last_rate_limit_remaining == 3


async def test_fake_rate_limit_remaining_call_updates_last_rate_limit_remaining():
    # spec 003 §6.5
    reader = FakeGitHubReader(responses={("rate_limit_remaining",): 42})
    assert await reader.rate_limit_remaining() == 42
    assert reader.last_rate_limit_remaining == 42


async def test_fake_instances_do_not_share_state():
    # plan P-01: each analysis uses its own instance
    first, second = FakeGitHubReader(), FakeGitHubReader()
    await first.get_bio("u")
    assert second.calls == []
    assert second.last_rate_limit_remaining is None


async def test_fake_records_calls_in_order_with_their_arguments():
    # plan §10
    reader = FakeGitHubReader(
        responses={
            ("get_tree", "a/b", "main"): GitHubReadError(GitHubReadErrorKind.TRANSIENT)
        }
    )
    await reader.rate_limit_remaining()
    await reader.list_repositories("u")
    with pytest.raises(GitHubReadError):
        await reader.get_tree("a/b", "main")
    await reader.get_file("a/b", "main", "README.md")
    assert reader.calls == [
        ("rate_limit_remaining", ()),
        ("list_repositories", ("u",)),
        ("get_tree", ("a/b", "main")),
        ("get_file", ("a/b", "main", "README.md")),
    ]


async def test_fake_records_the_call_before_the_delay():
    # plan §10: a call cut by the deadline is still counted
    reader = FakeGitHubReader(delay_seconds=1)
    with pytest.raises(TimeoutError):
        async with asyncio.timeout(0.02):
            await reader.get_bio("u")
    assert reader.calls == [("get_bio", ("u",))]


async def test_fake_sequence_wins_over_responses_for_the_same_key():
    reader = FakeGitHubReader(
        responses={("get_bio", "u"): "response"},
        sequences={("get_bio", "u"): ["sequence"]},
    )
    assert await reader.get_bio("u") == "sequence"


def test_fake_rejects_an_empty_sequence():
    with pytest.raises(ValueError):
        FakeGitHubReader(sequences={("get_bio", "u"): []})
