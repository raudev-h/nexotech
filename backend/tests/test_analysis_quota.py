"""Quota reserve and 60 s deadline of ``run_analysis`` (T-BE-03.05): spec 003
§6.3, §6.5, §10, §10.1, §14; CA-F1-01-08, CA-F1-01-09; plan P-04, §7.3 (1), §8.

Decisions taken from the spec, not from the code:

- "Menos de" the reserve (§6.5): ``remaining < reserve`` stops, ``==`` goes on.
- ``GITHUB_RATE_LIMIT_RESERVE=0`` checks nothing, neither before nor during.
- Only REST (``core``) responses are compared with the reserve. The pinned
  repositories come from GraphQL, which has its own quota (reader contract,
  ``last_rate_limit_remaining``), so a low value there never stops the analysis.
- The deadline is the ``timeout_seconds`` keyword of ``run_analysis`` (default
  60). It covers the GitHub reads only, never the save.
"""

import asyncio
import inspect
import logging
import time

import httpx
import pytest

from app.core.ports import GitHubReadError, GitHubReadErrorKind
from app.integrations.github import HttpGitHubReader
from app.models.enums import AnalysisError, AnalysisStatus
from app.services import analysis as analysis_module
from app.services.analysis import run_analysis
from tests.helpers import (
    API,
    USERNAME,
    api_expected,
    api_reader,
    declared_slugs,
    detected_rows,
    key,
    logged,
    reclaim,
    repo,
    run,
    state,
)

pytestmark = pytest.mark.usefixtures("clean_analysis_settings")

RESERVE = ("rate_limit_remaining",)
LIST = ("list_repositories", USERNAME)
PINNED = ("list_pinned_repositories", USERNAME)
LANGUAGES = ("get_languages", API.full_name)
TREE = ("get_tree", API.full_name, "main")
FILE = ("get_file", API.full_name, "main", "requirements.txt")

OLDER = repo("older", pushed=API.last_activity_at.replace(year=2029))
OLDER_LANGUAGES = ("get_languages", OLDER.full_name)


def quota_reader(*, responses=None, **kwargs):
    """``api_reader`` plus extra responses (``api_reader`` owns ``responses``)."""
    reader = api_reader(**kwargs)
    reader.responses.update(responses or {})
    return reader


def two_repos_reader(*, responses=None, **kwargs):
    """``api`` (full evidence) then ``older``."""
    return quota_reader(responses={LIST: [API, OLDER], **(responses or {})}, **kwargs)


def called(reader) -> list[tuple]:
    return [(method, *args) for method, args in reader.calls]


async def assert_failed(claimed_application, error: AnalysisError):
    status, saved_error, finished = await state(claimed_application)
    assert (status, saved_error) == (AnalysisStatus.FAILED, error)
    assert finished is not None
    # A failed analysis stores no detected evidence; the declared one stays.
    assert await detected_rows(claimed_application) == []
    assert await declared_slugs(claimed_application) == ["fastapi"]


async def assert_completed_with_evidence(claimed_application):
    assert (await state(claimed_application))[:2] == (AnalysisStatus.COMPLETED, None)
    assert key(await detected_rows(claimed_application)) == key(api_expected())


# --- before starting ---------------------------------------------------------


@pytest.mark.parametrize("remaining", [0, 1, 999])
async def test_remaining_below_the_reserve_fails_rate_limited_with_no_other_call(
    claimed_application, remaining
):
    # spec 003 §6.5; CA-F1-01-08 (0 is a falsy remaining, still below)
    reader = quota_reader(responses={RESERVE: remaining})
    await run(claimed_application, reader)

    await assert_failed(claimed_application, AnalysisError.RATE_LIMITED)
    assert called(reader) == [RESERVE]


@pytest.mark.parametrize("remaining", [1000, 1001, 5000])
async def test_remaining_equal_or_above_the_reserve_goes_on(
    claimed_application, remaining
):
    # spec 003 §6.5 ("menos de"): the border is not below
    reader = quota_reader(responses={RESERVE: remaining})
    await run(claimed_application, reader)

    await assert_completed_with_evidence(claimed_application)
    assert LIST in called(reader)


@pytest.mark.parametrize(
    ("reserve_env", "remaining", "expected"),
    [
        ("50", 49, AnalysisError.RATE_LIMITED),
        ("50", 50, None),
        (" 50 ", 49, AnalysisError.RATE_LIMITED),  # padded value
        (" 50 ", 50, None),
        ("", 999, AnalysisError.RATE_LIMITED),  # empty: default 1000
        ("", 1000, None),
    ],
)
async def test_reserve_comes_from_the_environment_on_every_run(
    claimed_application, monkeypatch, reserve_env, remaining, expected
):
    # spec 003 §10.1: GITHUB_RATE_LIMIT_RESERVE, read at use, empty = default
    monkeypatch.setenv("GITHUB_RATE_LIMIT_RESERVE", reserve_env)
    reader = quota_reader(responses={RESERVE: remaining})
    await run(claimed_application, reader)

    if expected is None:
        await assert_completed_with_evidence(claimed_application)
    else:
        await assert_failed(claimed_application, expected)
        assert called(reader) == [RESERVE]


async def test_reserve_zero_checks_nothing_before_starting(
    claimed_application, monkeypatch
):
    # spec 003 §6.5, §10.1: 0 disables the reserve (remaining 0 is not checked)
    monkeypatch.setenv("GITHUB_RATE_LIMIT_RESERVE", "0")
    reader = quota_reader(responses={RESERVE: 0})
    await run(claimed_application, reader)

    await assert_completed_with_evidence(claimed_application)


async def test_reserve_zero_checks_nothing_during_the_analysis(
    claimed_application, monkeypatch
):
    # spec 003 §6.5, §10.1: every response says 0 and the analysis finishes
    monkeypatch.setenv("GITHUB_RATE_LIMIT_RESERVE", "0")
    reader = quota_reader(responses={RESERVE: 0}, default_remaining=0)
    await run(claimed_application, reader)

    await assert_completed_with_evidence(claimed_application)


async def test_reserve_zero_still_lets_github_cut_with_rate_limited(
    claimed_application, monkeypatch
):
    # spec 003 §6.3 (T-BE-03.04 behaviour stays): GitHub itself says no quota
    monkeypatch.setenv("GITHUB_RATE_LIMIT_RESERVE", "0")
    reader = quota_reader(
        responses={
            LANGUAGES: GitHubReadError(
                GitHubReadErrorKind.RATE_LIMITED, status_code=403
            )
        }
    )
    await run(claimed_application, reader)

    await assert_failed(claimed_application, AnalysisError.RATE_LIMITED)


# --- during the analysis -----------------------------------------------------


@pytest.mark.parametrize("name", ["list", "languages", "tree", "file"])
@pytest.mark.parametrize("remaining", [0, 999])
async def test_remaining_dropping_below_the_reserve_stops_with_no_more_calls(
    claimed_application, name, remaining
):
    # spec 003 §6.5; CA-F1-01-08: a REST response with low remaining stops the run
    target = {"list": LIST, "languages": LANGUAGES, "tree": TREE, "file": FILE}[name]
    reader = two_repos_reader(remaining={target: remaining})
    await run(claimed_application, reader)

    await assert_failed(claimed_application, AnalysisError.RATE_LIMITED)
    assert called(reader)[-1] == target
    assert called(reader).count(target) == 1
    assert OLDER_LANGUAGES not in called(reader)
    if name == "list":
        assert PINNED not in called(reader)


async def test_remaining_below_the_reserve_stops_before_retrying_a_transient(
    claimed_application,
):
    # spec 003 §6.5: checked after every response, also before the retry
    reader = quota_reader(
        sequences={
            TREE: [
                GitHubReadError(GitHubReadErrorKind.TRANSIENT, status_code=503),
                [],
            ]
        },
        remaining={TREE: 999},
    )
    await run(claimed_application, reader)

    await assert_failed(claimed_application, AnalysisError.RATE_LIMITED)
    assert called(reader).count(TREE) == 1


async def test_remaining_below_the_reserve_after_the_second_transient_is_rate_limited(
    claimed_application,
):
    # spec 003 §6.5: also the response of the retry is checked. The first TREE
    # response is at the reserve, the second one below it.
    transient = GitHubReadError(GitHubReadErrorKind.TRANSIENT, status_code=503)
    reader = quota_reader(
        sequences={TREE: [transient, transient]}, remaining={TREE: 1000}
    )

    async def hook(method, args):
        if (method, *args) == TREE and reader.calls.count(("get_tree", args)) == 1:
            reader.remaining[TREE] = 999

    reader.hook = hook
    await run(claimed_application, reader)

    await assert_failed(claimed_application, AnalysisError.RATE_LIMITED)
    assert called(reader).count(TREE) == 2


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("GITHUB_RATE_LIMIT_RESERVE", "-1"),
        ("ANALYSIS_MAX_REPOSITORIES", "0"),
        ("EVIDENCE_LANGUAGE_MIN_SHARE", "101"),
    ],
)
async def test_invalid_setting_raises_before_any_github_call(
    claimed_application, monkeypatch, name, value
):
    # spec 003 §10: settings are read first; the launcher logs the error
    monkeypatch.setenv(name, value)
    reader = api_reader()
    with pytest.raises(RuntimeError):
        await run(claimed_application, reader)

    assert reader.calls == []
    assert (await state(claimed_application))[0] == AnalysisStatus.RUNNING


async def test_remaining_equal_to_the_reserve_during_the_analysis_goes_on(
    claimed_application,
):
    # spec 003 §6.5 ("menos de"): the border during the run
    reader = api_reader(default_remaining=1000)
    await run(claimed_application, reader)

    await assert_completed_with_evidence(claimed_application)


async def test_low_remaining_of_a_skipped_repository_response_still_stops(
    claimed_application,
):
    # spec 003 §6.5: "cada respuesta" counts, also the one that skips a repo
    reader = two_repos_reader(
        responses={
            TREE: GitHubReadError(GitHubReadErrorKind.REPOSITORY, status_code=404)
        },
        remaining={TREE: 10},
    )
    await run(claimed_application, reader)

    await assert_failed(claimed_application, AnalysisError.RATE_LIMITED)
    assert called(reader)[-1] == TREE


@pytest.mark.parametrize("remaining", [0, 5])
async def test_low_remaining_of_the_pinned_graphql_call_does_not_stop(
    claimed_application, remaining
):
    # spec 003 §6.5 + reader contract: GraphQL is another quota, ignored
    reader = api_reader(remaining={PINNED: remaining})
    await run(claimed_application, reader)

    await assert_completed_with_evidence(claimed_application)
    assert PINNED in called(reader)


async def test_failing_pinned_call_with_low_remaining_goes_on_with_recent(
    claimed_application,
):
    # spec 003 §6.3 + §6.5: a pinned failure is skipped, its remaining ignored
    reader = quota_reader(
        responses={
            PINNED: GitHubReadError(GitHubReadErrorKind.UNEXPECTED, status_code=200)
        },
        remaining={PINNED: 0},
    )
    await run(claimed_application, reader)

    await assert_completed_with_evidence(claimed_application)


async def test_reserve_logs_nothing_about_the_candidate(claimed_application, caplog):
    # spec 003 §14: neither the username, repos, paths nor URLs
    caplog.set_level(logging.DEBUG)
    before = quota_reader(responses={RESERVE: 3})
    await run(claimed_application, before)
    await assert_failed(claimed_application, AnalysisError.RATE_LIMITED)
    during = two_repos_reader(remaining={TREE: 3})
    again = await reclaim(claimed_application)
    await run(again, during)
    await assert_failed(again, AnalysisError.RATE_LIMITED)

    text = logged(caplog)
    assert "analysis stopped: rate limit reserve reached" in text
    assert any(
        r.levelno == logging.WARNING and "reserve reached" in r.getMessage()
        for r in caplog.records
    )
    for secret in (USERNAME, "zq-lucia-dev/", "requirements.txt", "github.com"):
        assert secret not in text, secret


# --- production wiring: the real reader over a MockTransport -----------------


def _handler(hits, *, rest_headers=None, graphql_headers=None, rate_limit_core=4000):
    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        hits.append(path)
        if path == "/rate_limit":
            return httpx.Response(
                200, json={"resources": {"core": {"remaining": rate_limit_core}}}
            )
        if path == "/graphql":
            return httpx.Response(
                200,
                headers=graphql_headers or {},
                json={"data": {"user": {"pinnedItems": {"nodes": []}}}},
            )
        headers = rest_headers(path) if rest_headers else {}
        if path == f"/users/{USERNAME}/repos":
            return httpx.Response(
                200,
                headers=headers,
                json=[
                    {
                        "full_name": API.full_name,
                        "html_url": API.url,
                        "default_branch": "main",
                        "pushed_at": "2030-05-01T09:30:00Z",
                        "fork": False,
                        "archived": False,
                        "owner": {"login": USERNAME},
                    }
                ],
            )
        if path.endswith("/languages"):
            return httpx.Response(200, headers=headers, json={"Python": 800})
        if "/git/trees/" in path:
            return httpx.Response(
                200,
                headers=headers,
                json={
                    "tree": [{"path": "requirements.txt", "type": "blob", "size": 20}]
                },
            )
        if "/contents/" in path:
            return httpx.Response(200, headers=headers, content=b"fastapi>=0.1\n")
        return httpx.Response(500)

    return handler


@pytest.fixture
def token(monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "ghp_test-secret-token")


async def _run_real(claimed_application, handler, **kwargs):
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        await run_analysis(
            claimed_application["id"],
            claimed_application["started"],
            HttpGitHubReader(client),
            claimed_application["factory"],
            **kwargs,
        )


async def test_real_reader_rate_limit_below_the_reserve_makes_one_request(
    claimed_application, token
):
    # spec 003 §6.5 through the production client: only GET /rate_limit
    hits: list[str] = []
    await _run_real(claimed_application, _handler(hits, rate_limit_core=999))

    await assert_failed(claimed_application, AnalysisError.RATE_LIMITED)
    assert hits == ["/rate_limit"]


async def test_real_reader_low_remaining_header_stops_the_analysis(
    claimed_application, token
):
    # spec 003 §6.5 through the production client: x-ratelimit-remaining of a
    # REST response is what is compared
    hits: list[str] = []

    def rest_headers(path):
        return {"x-ratelimit-remaining": "999"} if path.endswith("/languages") else {}

    await _run_real(claimed_application, _handler(hits, rest_headers=rest_headers))

    await assert_failed(claimed_application, AnalysisError.RATE_LIMITED)
    assert hits[-1].endswith("/languages")


async def test_real_reader_graphql_remaining_does_not_stop_the_analysis(
    claimed_application, token
):
    # spec 003 §6.5: GraphQL has its own quota (x-ratelimit-resource: graphql)
    hits: list[str] = []
    graphql = {"x-ratelimit-remaining": "0", "x-ratelimit-resource": "graphql"}
    await _run_real(claimed_application, _handler(hits, graphql_headers=graphql))

    assert (await state(claimed_application))[:2] == (AnalysisStatus.COMPLETED, None)
    assert "/graphql" in hits


async def test_real_reader_without_rate_limit_headers_goes_on(
    claimed_application, token
):
    # spec 003 §6.5: no header (``last_rate_limit_remaining`` is ``None`` or
    # kept from /rate_limit) is not a low remaining
    hits: list[str] = []
    await _run_real(claimed_application, _handler(hits))

    assert (await state(claimed_application))[:2] == (AnalysisStatus.COMPLETED, None)


# --- deadline ----------------------------------------------------------------


def slow_on(method, seconds=30):
    async def hook(called_method, args):
        if called_method == method:
            await asyncio.sleep(seconds)

    return hook


async def run_with_deadline(claimed_application, reader, seconds=0.2):
    return await run_analysis(
        claimed_application["id"],
        claimed_application["started"],
        reader,
        claimed_application["factory"],
        timeout_seconds=seconds,
    )


def test_run_analysis_deadline_defaults_to_60_seconds():
    # spec 003 §10; plan P-04: asyncio.timeout(60)
    parameter = inspect.signature(run_analysis).parameters["timeout_seconds"]
    assert parameter.default == 60


@pytest.mark.parametrize(
    "method", ["rate_limit_remaining", "list_repositories", "get_file"]
)
async def test_slow_reader_fails_with_network_error_and_does_not_hang(
    claimed_application, method
):
    # spec 003 §10; CA-F1-01-09
    reader = api_reader(hook=slow_on(method))
    started = time.monotonic()
    await asyncio.wait_for(run_with_deadline(claimed_application, reader), timeout=5)

    assert time.monotonic() - started < 2
    await assert_failed(claimed_application, AnalysisError.NETWORK_ERROR)


async def test_many_small_delays_add_up_to_the_deadline(claimed_application):
    # spec 003 §10: the 60 s is for the whole analysis, not per request
    reader = two_repos_reader(delay_seconds=0.06)
    await asyncio.wait_for(run_with_deadline(claimed_application, reader), timeout=5)

    await assert_failed(claimed_application, AnalysisError.NETWORK_ERROR)


async def test_deadline_does_not_cut_an_analysis_that_is_fast_enough(
    claimed_application,
):
    # spec 003 §10: no false positive
    await run_with_deadline(claimed_application, api_reader(), seconds=30)

    await assert_completed_with_evidence(claimed_application)


async def test_deadline_does_not_cover_the_save(claimed_application, monkeypatch):
    # spec 003 §10 + plan P-04: the timeout wraps the reads; saving is after it
    real_save = analysis_module.save_analysis_result

    async def slow_save(*args, **kwargs):
        await asyncio.sleep(0.5)
        return await real_save(*args, **kwargs)

    monkeypatch.setattr(analysis_module, "save_analysis_result", slow_save)
    await run_with_deadline(claimed_application, api_reader(), seconds=0.3)

    await assert_completed_with_evidence(claimed_application)


async def test_deadline_is_per_run_and_the_next_run_can_complete(claimed_application):
    # spec 003 §10: a timed-out run leaves no state that breaks a new one
    await run_with_deadline(claimed_application, api_reader(hook=slow_on("get_tree")))
    await assert_failed(claimed_application, AnalysisError.NETWORK_ERROR)

    again = await reclaim(claimed_application)
    await run(again, api_reader())
    await assert_completed_with_evidence(again)


async def test_external_cancellation_is_not_turned_into_a_failed_analysis(
    claimed_application,
):
    # The launcher cancels tasks on shutdown (plan P-05): the deadline must not
    # swallow that, and nothing is saved (the sweep will retry the run).
    in_languages = asyncio.Event()

    async def hook(method, args):
        if method == "get_languages":
            in_languages.set()
            await asyncio.sleep(30)

    reader = api_reader(hook=hook)
    task = asyncio.create_task(
        run_analysis(
            claimed_application["id"],
            claimed_application["started"],
            reader,
            claimed_application["factory"],
        )
    )
    await asyncio.wait_for(in_languages.wait(), timeout=5)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    assert (await state(claimed_application))[0] == AnalysisStatus.RUNNING


async def test_real_reader_slow_request_hits_the_deadline(claimed_application, token):
    # spec 003 §10 through the production client: the cancelled request is not
    # retried as a transient failure and the run ends network_error
    hits: list[str] = []
    fast = _handler(hits)

    async def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/languages"):
            hits.append(request.url.path)
            await asyncio.sleep(30)
        return fast(request)

    started = time.monotonic()
    await asyncio.wait_for(
        _run_real(claimed_application, handler, timeout_seconds=0.2), timeout=5
    )

    assert time.monotonic() - started < 2
    await assert_failed(claimed_application, AnalysisError.NETWORK_ERROR)
    assert len([h for h in hits if h.endswith("/languages")]) == 1


async def test_deadline_logs_nothing_about_the_candidate(claimed_application, caplog):
    # spec 003 §14
    caplog.set_level(logging.DEBUG)
    reader = api_reader(hook=slow_on("get_tree"))
    await run_with_deadline(claimed_application, reader)

    text = logged(caplog)
    assert "analysis deadline exceeded" in text
    assert any(
        r.levelno == logging.WARNING and "deadline exceeded" in r.getMessage()
        for r in caplog.records
    )
    for secret in (USERNAME, "zq-lucia-dev/", "requirements.txt", "github.com"):
        assert secret not in text, secret
