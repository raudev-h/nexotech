"""Failure classes and retry of ``run_analysis`` (T-BE-03.04): spec 003 §6.3,
§7.1, §7.2, §7.4, §10, §14; CA-F1-01-05, 06, 07, 11;
plan P-04, §7.3 (5, 6), §8.

Uses the shared fixtures (``tests/conftest.py``) and builders (``tests/helpers.py``). Failures are
injected as ``GitHubReadError`` (any kind) per call key. Request counters and
the final INFO log belong to T-BE-03.06 and are not tested here.
"""

import logging

import httpx
import pytest

from app.core.ports import GitHubReadError, GitHubReadErrorKind
from app.integrations.github import HttpGitHubReader
from app.models.enums import AnalysisError, AnalysisStatus
from tests.fakes import FakeGitHubReader
from tests.helpers import (
    API,
    API_TREE,
    USERNAME,
    HookedReader,
    api_expected,
    api_reader,
    blob,
    declared_slugs,
    detected_rows,
    key,
    logged,
    repo,
    run,
    state,
)

pytestmark = pytest.mark.usefixtures("clean_analysis_settings")

Kind = GitHubReadErrorKind


def err(kind: Kind, status: int | None = None) -> GitHubReadError:
    return GitHubReadError(kind, status_code=status)


OLDER = repo("older", pushed=API.last_activity_at.replace(year=2029))
OLDER_TREE = [blob("Dockerfile")]

# Every request of the sequence, as (id, call key). ``older`` is the second
# repository, so failing it happens after ``api`` already produced evidence.
CALLS = {
    "reserve": ("rate_limit_remaining",),
    "list": ("list_repositories", USERNAME),
    "languages": ("get_languages", API.full_name),
    "tree": ("get_tree", API.full_name, "main"),
    "file": ("get_file", API.full_name, "main", "requirements.txt"),
    "older_languages": ("get_languages", OLDER.full_name),
    "older_tree": ("get_tree", OLDER.full_name, "main"),
}
ACCOUNT_CALLS = list(CALLS)  # all of them can cut the account
PINNED = ("list_pinned_repositories", USERNAME)


def two_repos_reader(*, responses=None, sequences=None):
    """``api`` (full evidence) then ``older`` (a Dockerfile)."""
    base = {
        ("list_repositories", USERNAME): [API, OLDER],
        ("get_languages", API.full_name): {"Python": 80.0, "Dockerfile": 20.0},
        ("get_tree", API.full_name, "main"): API_TREE,
        ("get_file", API.full_name, "main", "requirements.txt"): (
            "fastapi[standard]>=0.1\n"
        ),
        ("get_tree", OLDER.full_name, "main"): OLDER_TREE,
    }
    base.update(responses or {})
    return HookedReader(responses=base, sequences=sequences)


def count(reader, call_key) -> int:
    return sum(1 for method, args in reader.calls if (method, *args) == call_key)


async def assert_failed(claimed_application, error: AnalysisError):
    status, saved_error, finished = await state(claimed_application)
    assert (status, saved_error) == (AnalysisStatus.FAILED, error)
    assert finished is not None
    # A failed analysis stores no detected evidence (Q4); declared ones stay.
    assert await detected_rows(claimed_application) == []
    assert await declared_slugs(claimed_application) == ["fastapi"]


# --- transient: one retry ---------------------------------------------------


@pytest.mark.parametrize("name", ACCOUNT_CALLS)
async def test_transient_failure_is_retried_once_and_the_analysis_goes_on(
    claimed_application, name
):
    # spec 003 §6.3; CA-F1-01-06
    target = CALLS[name]
    reader = two_repos_reader(
        sequences={target: [err(Kind.TRANSIENT, 503), _ok(target)]}
    )
    await run(claimed_application, reader)

    assert (await state(claimed_application))[:2] == (AnalysisStatus.COMPLETED, None)
    assert count(reader, target) == 2
    assert any(r[0] == "fastapi" for r in await detected_rows(claimed_application))


def _ok(call_key):
    method = call_key[0]
    return {
        "rate_limit_remaining": 5000,
        "list_repositories": [API, OLDER],
        "get_languages": {"Python": 80.0},
        "get_tree": API_TREE if call_key[1:2] == (API.full_name,) else OLDER_TREE,
        "get_file": "fastapi[standard]>=0.1\n",
    }[method]


@pytest.mark.parametrize("name", ACCOUNT_CALLS)
@pytest.mark.parametrize("status", [503, None])
async def test_transient_failure_twice_fails_with_network_error(
    claimed_application, name, status
):
    # spec 003 §6.3; CA-F1-01-06: exactly 2 attempts, nothing saved
    target = CALLS[name]
    reader = two_repos_reader(responses={target: err(Kind.TRANSIENT, status)})
    await run(claimed_application, reader)

    await assert_failed(claimed_application, AnalysisError.NETWORK_ERROR)
    assert count(reader, target) == 2
    # The analysis stopped there: nothing was requested after the second try.
    assert reader.calls[-1] == (target[0], target[1:])


async def test_transient_failure_of_pinned_is_retried_once_then_skipped(
    claimed_application, caplog
):
    # spec 003 §6.3: pinned failures never fail the analysis; one retry first
    caplog.set_level(logging.DEBUG)
    reader = api_reader()
    reader.responses[PINNED] = err(Kind.TRANSIENT, 502)
    await run(claimed_application, reader)

    assert (await state(claimed_application))[:2] == (AnalysisStatus.COMPLETED, None)
    assert count(reader, PINNED) == 2
    assert key(await detected_rows(claimed_application)) == key(api_expected())


# --- repository class: skip -------------------------------------------------


@pytest.mark.parametrize("name", ["older_languages", "older_tree"])
@pytest.mark.parametrize("status", [404, 409, 301])
async def test_repository_failure_skips_that_repository_and_goes_on(
    claimed_application, name, status
):
    # spec 003 §6.3; CA-F1-01-05: no retry, the other repo contributes
    target = CALLS[name]
    reader = two_repos_reader(responses={target: err(Kind.REPOSITORY, status)})
    await run(claimed_application, reader)

    assert (await state(claimed_application))[:2] == (AnalysisStatus.COMPLETED, None)
    assert count(reader, target) == 1
    assert key(await detected_rows(claimed_application)) == key(api_expected())
    if name == "older_languages":
        assert count(reader, CALLS["older_tree"]) == 0


async def test_repository_failure_on_a_file_skips_only_that_file(claimed_application):
    # spec 003 §6.3; CA-F1-01-05
    target = CALLS["file"]
    reader = two_repos_reader(responses={target: err(Kind.REPOSITORY, 404)})
    await run(claimed_application, reader)

    assert (await state(claimed_application))[:2] == (AnalysisStatus.COMPLETED, None)
    assert count(reader, target) == 1
    slugs_files = {(r[0], r[1], r[2]) for r in await detected_rows(claimed_application)}
    # Nothing came from the unreadable file; the rest of the repo and the
    # other files (pyproject.toml is read too) were still analysed.
    assert ("fastapi", API.full_name, "requirements.txt") not in slugs_files
    assert ("docker", API.full_name, "Dockerfile") in slugs_files
    assert ("python", API.full_name, None) in slugs_files
    assert any(
        m == "get_file" and a[2] == "backend/pyproject.toml" for m, a in reader.calls
    )


@pytest.mark.parametrize("name", ["languages", "tree"])
async def test_all_repositories_skipped_completes_without_no_public_repos(
    claimed_application, name
):
    # decision of the orchestrator: no_public_repos is decided by the selected
    # repositories, not by what could be read; spec 003 §6.3, §7.1
    reader = FakeGitHubReader(
        responses={
            ("list_repositories", USERNAME): [API],
            CALLS[name]: err(Kind.REPOSITORY, 404),
        }
    )
    await run(claimed_application, reader)

    status, error, finished = await state(claimed_application)
    assert (status, error) == (AnalysisStatus.COMPLETED, None)
    assert finished is not None
    assert await detected_rows(claimed_application) == []
    assert await declared_slugs(claimed_application) == ["fastapi"]


async def test_empty_languages_and_tree_are_not_failures(claimed_application):
    # falsy but valid values ({} and []) must not be treated as missing
    reader = FakeGitHubReader(
        responses={
            ("list_repositories", USERNAME): [API],
            ("get_languages", API.full_name): {},
            ("get_tree", API.full_name, "main"): [],
        }
    )
    await run(claimed_application, reader)

    assert (await state(claimed_application))[:2] == (AnalysisStatus.COMPLETED, None)
    assert await detected_rows(claimed_application) == []


# --- rate_limited -----------------------------------------------------------


@pytest.mark.parametrize("name", ACCOUNT_CALLS)
async def test_rate_limited_fails_at_once_without_more_requests(
    claimed_application, name
):
    # spec 003 §6.3; CA-F1-01-07
    target = CALLS[name]
    reader = two_repos_reader(responses={target: err(Kind.RATE_LIMITED, 403)})
    await run(claimed_application, reader)

    await assert_failed(claimed_application, AnalysisError.RATE_LIMITED)
    assert count(reader, target) == 1
    assert reader.calls[-1] == (target[0], target[1:])


# --- token_rejected and unexpected ------------------------------------------


@pytest.mark.parametrize("name", ACCOUNT_CALLS)
async def test_token_rejected_fails_with_unexpected_error_without_retry(
    claimed_application, name
):
    # spec 003 §6.3; CA-F1-01-07
    target = CALLS[name]
    reader = two_repos_reader(responses={target: err(Kind.TOKEN_REJECTED, 401)})
    await run(claimed_application, reader)

    await assert_failed(claimed_application, AnalysisError.UNEXPECTED_ERROR)
    assert count(reader, target) == 1
    assert reader.calls[-1] == (target[0], target[1:])


@pytest.mark.parametrize("name", ACCOUNT_CALLS)
async def test_unexpected_response_cuts_the_account(claimed_application, name):
    # spec 003 §6.3 ("respuesta no prevista"), plan §7.3 (5): the port already
    # sends 404/409/redirects of a repo as ``repository``, so ``unexpected``
    # in any call is not skippable.
    target = CALLS[name]
    reader = two_repos_reader(responses={target: err(Kind.UNEXPECTED, 418)})
    await run(claimed_application, reader)

    await assert_failed(claimed_application, AnalysisError.UNEXPECTED_ERROR)
    assert count(reader, target) == 1
    assert reader.calls[-1] == (target[0], target[1:])


@pytest.mark.parametrize("name", ["reserve", "list"])
async def test_repository_class_on_an_account_call_is_unexpected_error(
    claimed_application, name
):
    # the port never raises it there; if it does it cuts the account
    target = CALLS[name]
    reader = two_repos_reader(responses={target: err(Kind.REPOSITORY, 404)})
    await run(claimed_application, reader)

    await assert_failed(claimed_application, AnalysisError.UNEXPECTED_ERROR)
    assert count(reader, target) == 1
    assert reader.calls[-1] == (target[0], target[1:])


# --- pinned failures --------------------------------------------------------


@pytest.mark.parametrize("kind", list(Kind))
async def test_pinned_failure_of_any_class_goes_on_with_recent_and_warns(
    claimed_application, caplog, kind
):
    # spec 003 §6.3 (most literal reading: "si la consulta de repos fijados
    # falla, se sigue"); CA-F1-01-11
    caplog.set_level(logging.DEBUG)
    reader = api_reader()
    reader.responses[PINNED] = err(kind, 500)
    await run(claimed_application, reader)

    assert (await state(claimed_application))[:2] == (AnalysisStatus.COMPLETED, None)
    assert key(await detected_rows(claimed_application)) == key(api_expected())
    assert any(m == "get_languages" for m, _ in reader.calls)
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert warnings
    assert f"kind={kind.value}" in warnings[0].getMessage()
    assert "status=500" in warnings[0].getMessage()
    assert count(reader, PINNED) == (2 if kind == Kind.TRANSIENT else 1)
    text = logged(caplog)
    assert USERNAME not in text
    assert "zq-lucia-dev/api" not in text


# --- the account does not exist ----------------------------------------------


async def test_missing_account_is_an_account_without_repositories(claimed_application):
    # spec 003 §6.3 (H-10): listing returns [] and nothing else is requested
    reader = FakeGitHubReader(responses={("list_repositories", USERNAME): []})
    await run(claimed_application, reader)

    await assert_failed(claimed_application, AnalysisError.NO_PUBLIC_REPOS)
    assert [m for m, _ in reader.calls] == ["rate_limit_remaining", "list_repositories"]


# --- logs (spec 003 §14) ------------------------------------------------------


@pytest.mark.parametrize(
    "target, error",
    [
        (err(Kind.TRANSIENT, 503), AnalysisError.NETWORK_ERROR),
        (err(Kind.RATE_LIMITED, 403), AnalysisError.RATE_LIMITED),
        (err(Kind.TOKEN_REJECTED, 401), AnalysisError.UNEXPECTED_ERROR),
        (err(Kind.UNEXPECTED, 418), AnalysisError.UNEXPECTED_ERROR),
    ],
)
async def test_failures_log_nothing_about_the_candidate(
    claimed_application, caplog, target, error
):
    caplog.set_level(logging.DEBUG)
    reader = two_repos_reader(responses={CALLS["tree"]: target})
    await run(claimed_application, reader)

    await assert_failed(claimed_application, error)
    text = logged(caplog)
    for secret in (
        USERNAME,
        "zq-lucia-dev/api",
        "requirements.txt",
        "pyproject.toml",
        "github.com",
        "example.com",
    ):
        assert secret not in text, secret


async def test_skips_log_nothing_about_the_candidate(claimed_application, caplog):
    caplog.set_level(logging.DEBUG)
    reader = two_repos_reader(
        responses={
            CALLS["older_tree"]: err(Kind.REPOSITORY, 404),
            CALLS["file"]: err(Kind.REPOSITORY, 409),
        }
    )
    await run(claimed_application, reader)

    assert (await state(claimed_application))[0] == AnalysisStatus.COMPLETED
    text = logged(caplog)
    for secret in (USERNAME, "zq-lucia-dev/", "requirements.txt", "github.com"):
        assert secret not in text, secret


# --- production wiring: the real reader over a MockTransport -----------------


def _repos_json():
    return [
        {
            "full_name": API.full_name,
            "html_url": API.url,
            "default_branch": "main",
            "pushed_at": "2030-05-01T09:30:00Z",
            "fork": False,
            "archived": False,
            "owner": {"login": USERNAME},
        }
    ]


def _handler(overrides, hits):
    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        hits.append(path)
        for needle, responder in overrides.items():
            if needle in path:
                return responder()
        if path == "/rate_limit":
            return httpx.Response(
                200, json={"resources": {"core": {"remaining": 4000}}}
            )
        if path == f"/users/{USERNAME}/repos":
            return httpx.Response(200, json=_repos_json())
        if path == "/graphql":
            return httpx.Response(
                200, json={"data": {"user": {"pinnedItems": {"nodes": []}}}}
            )
        if path.endswith("/languages"):
            return httpx.Response(200, json={"Python": 800})
        if "/git/trees/" in path:
            return httpx.Response(
                200,
                json={
                    "tree": [{"path": "requirements.txt", "type": "blob", "size": 20}]
                },
            )
        if "/contents/" in path:
            return httpx.Response(200, content=b"fastapi>=0.1\n")
        return httpx.Response(500)

    return handler


async def _run_real(claimed_application, overrides):
    hits: list[str] = []
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(_handler(overrides, hits))
    ) as client:
        await run(claimed_application, HttpGitHubReader(client))
    return hits


@pytest.fixture
def token(monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "ghp_test-secret-token")


async def test_real_reader_5xx_twice_fails_with_network_error(
    claimed_application, token
):
    # CA-F1-01-06 through the production client: exactly two requests
    hits = await _run_real(
        claimed_application, {"/git/trees/": lambda: httpx.Response(503)}
    )

    await assert_failed(claimed_application, AnalysisError.NETWORK_ERROR)
    assert sum("/git/trees/" in h for h in hits) == 2


async def test_real_reader_timeout_then_ok_goes_on(claimed_application, token):
    # CA-F1-01-06: a timeout is transient, the retry succeeds
    attempts = []

    def flaky():
        attempts.append(1)
        if len(attempts) == 1:
            raise httpx.ReadTimeout("slow")
        return httpx.Response(200, json={"Python": 800})

    await _run_real(claimed_application, {"/languages": flaky})

    assert (await state(claimed_application))[:2] == (AnalysisStatus.COMPLETED, None)
    assert len(attempts) == 2


async def test_real_reader_404_on_tree_skips_the_repository(claimed_application, token):
    # CA-F1-01-05 through the production client
    hits = await _run_real(
        claimed_application, {"/git/trees/": lambda: httpx.Response(404)}
    )

    assert (await state(claimed_application))[:2] == (AnalysisStatus.COMPLETED, None)
    assert sum("/git/trees/" in h for h in hits) == 1
    assert await detected_rows(claimed_application) == []


async def test_real_reader_401_fails_with_unexpected_error_and_logs_error(
    claimed_application, token, caplog
):
    # spec 003 §6.3, 002 §6.3: ERROR about GITHUB_TOKEN, never the token itself
    caplog.set_level(logging.DEBUG)
    hits = await _run_real(
        claimed_application, {"/users/": lambda: httpx.Response(401)}
    )

    await assert_failed(claimed_application, AnalysisError.UNEXPECTED_ERROR)
    assert sum("/repos" in h for h in hits) == 1
    errors = [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert any("GITHUB_TOKEN" in r.getMessage() for r in errors)
    text = logged(caplog)
    assert "ghp_test-secret-token" not in text
    assert USERNAME not in text


async def test_real_reader_exhausted_limit_fails_with_rate_limited(
    claimed_application, token
):
    hits = await _run_real(
        claimed_application,
        {
            "/languages": lambda: httpx.Response(
                403, headers={"x-ratelimit-remaining": "0"}
            )
        },
    )

    await assert_failed(claimed_application, AnalysisError.RATE_LIMITED)
    assert sum("/languages" in h for h in hits) == 1
