"""Final INFO log and ``on_analysis_saved`` seen from ``run_analysis``
(T-BE-03.06, T-BE-03.07): spec 003 v0.6 §4, §6.1, §6.3, §14; CA-F1-01-02, 19,
20; plan P-04, §7.3, §8.

The spec does not fix the format of the INFO line, so the fields are matched as
``<name><separator up to 3 chars><value>`` (``requests=11``, ``requests: 11``).
The hook ``on_analysis_saved(session, application_id)`` lives in
``app.services.applications`` and is resolved at call time, so patching it
there is enough. It runs inside the save transaction: if it raises the whole
save is rolled back and ``run_analysis`` does not re-raise.
"""

import asyncio
import logging
import re
import uuid
from datetime import timedelta

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.core.ports import GitHubReadError, GitHubReadErrorKind
from app.integrations.github import HttpGitHubReader
from app.models import Application, SkillEvidence
from app.models.enums import AnalysisError, AnalysisStatus, EvidenceSource
from app.services.analysis import run_analysis
from tests.helpers import (
    API,
    USERNAME,
    HookedReader,
    api_reader,
    blob,
    detected_rows,
    logged,
    repo,
    run,
    state,
)

Kind = GitHubReadErrorKind


def api_with(responses):
    reader = api_reader()
    reader.responses.update(responses)
    return reader


def err(kind: Kind, status: int | None = None) -> GitHubReadError:
    return GitHubReadError(kind, status_code=status)


@pytest.fixture
def hook_calls(monkeypatch, claimed_application):
    """Replace ``on_analysis_saved`` by a recorder. Each entry is
    ``(application_id, status seen from a brand new session, status seen from
    the session the hook received)``."""
    calls: list[tuple[uuid.UUID, AnalysisStatus | None, AnalysisStatus | None]] = []

    async def spy(session, application_id):
        own = await session.scalar(
            select(Application.analysis_status).where(Application.id == application_id)
        )
        async with claimed_application["factory"]() as other:
            outside = await other.scalar(
                select(Application.analysis_status).where(
                    Application.id == claimed_application["id"]
                )
            )
        calls.append((application_id, outside, own))

    install_hook(monkeypatch, spy)
    return calls


def install_hook(monkeypatch, replacement):
    monkeypatch.setattr("app.services.applications.on_analysis_saved", replacement)


def final_info(caplog, application_id) -> str:
    """The one INFO record of the end of the analysis, as text."""
    records = [
        r
        for r in caplog.records
        if r.levelno == logging.INFO
        and r.name.startswith("app.")
        and str(application_id) in r.getMessage()
    ]
    assert len(records) == 1, [r.getMessage() for r in records]
    return records[0].getMessage().lower()


def has_field(text: str, name: str, value) -> bool:
    return re.search(rf"{name}\W{{0,3}}{re.escape(str(value))}\b", text) is not None


def assert_counts(text, *, requests, repos, files):
    assert has_field(text, "requests", requests), text
    assert has_field(text, r"repo\w*", repos), text
    assert has_field(text, r"files?", files), text


# --- the counters: 2 repositories and 3 files skipped, 11 requests -----------

BAD_LANGUAGES = repo("bad-languages", pushed=API.last_activity_at.replace(year=2029))
BAD_TREE = repo("bad-tree", pushed=API.last_activity_at.replace(year=2028))
FILES = repo("files", pushed=API.last_activity_at.replace(year=2027))
FILES_TREE = [blob("requirements.txt"), blob("package.json"), blob("pyproject.toml")]
BIG = "x" * (100 * 1024 + 1)


def skipping_reader(**kwargs):
    """3 repositories. ``bad-languages`` and ``bad-tree`` are skipped (1 and 2
    requests); in ``files`` 3 files are skipped, one per cause.

    Requests: reserve 1, list 1, pinned 1, + 1 + 2 + (languages, tree, 3 files = 5)
    = 11.
    """
    return HookedReader(
        responses={
            ("list_repositories", USERNAME): [BAD_LANGUAGES, BAD_TREE, FILES],
            ("get_languages", BAD_LANGUAGES.full_name): err(Kind.REPOSITORY, 404),
            ("get_languages", BAD_TREE.full_name): {"Python": 10.0},
            ("get_tree", BAD_TREE.full_name, "main"): err(Kind.REPOSITORY, 409),
            ("get_languages", FILES.full_name): {"Python": 10.0},
            ("get_tree", FILES.full_name, "main"): FILES_TREE,
            # failure of the repository class
            ("get_file", FILES.full_name, "main", "requirements.txt"): err(
                Kind.REPOSITORY, 404
            ),
            # undecodable file: the port returns None
            ("get_file", FILES.full_name, "main", "package.json"): None,
            # over the size limit
            ("get_file", FILES.full_name, "main", "pyproject.toml"): BIG,
        },
        **kwargs,
    )


async def test_final_info_counts_requests_and_skipped_repos_and_files(
    claimed_application, caplog
):
    # CA-F1-01-19; T-BE-03.04 review: files skipped by repository failure,
    # by None and by size
    caplog.set_level(logging.DEBUG)
    reader = skipping_reader()
    await run(claimed_application, reader)

    assert (await state(claimed_application))[0] == AnalysisStatus.COMPLETED
    assert len(reader.calls) == 11
    text = final_info(caplog, claimed_application["id"])
    assert_counts(text, requests=11, repos=2, files=3)


async def test_final_info_has_the_id_the_duration_and_the_outcome(
    claimed_application, caplog
):
    # CA-F1-01-19
    caplog.set_level(logging.DEBUG)
    await run(claimed_application, api_reader())

    text = final_info(caplog, claimed_application["id"])
    assert re.search(r"duration\w*\W{0,3}\d", text), text
    assert has_field(text, "status", "completed"), text
    assert_counts(text, requests=7, repos=0, files=0)


async def test_final_info_counts_the_retry_as_a_request(claimed_application, caplog):
    # "Peticiones" = attempts: a transient failure retried is 2 requests
    caplog.set_level(logging.DEBUG)
    reader = api_reader(
        sequences={
            ("get_languages", API.full_name): [err(Kind.TRANSIENT), {"Python": 1.0}]
        }
    )
    await run(claimed_application, reader)

    text = final_info(caplog, claimed_application["id"])
    assert_counts(text, requests=len(reader.calls), repos=0, files=0)
    assert len(reader.calls) == 8


async def test_final_info_counts_a_failed_pinned_request(claimed_application, caplog):
    # a failed pinned request still counts as a request
    caplog.set_level(logging.DEBUG)
    reader = api_with({("list_pinned_repositories", USERNAME): err(Kind.UNEXPECTED)})
    await run(claimed_application, reader)

    assert has_field(final_info(caplog, claimed_application["id"]), "requests", 7)


async def test_final_info_of_a_failed_analysis_has_status_and_error(
    claimed_application, caplog
):
    # CA-F1-01-19: also failed; no_public_repos = reserve + list only
    caplog.set_level(logging.DEBUG)
    reader = HookedReader(responses={("list_repositories", USERNAME): []})
    await run(claimed_application, reader)

    text = final_info(caplog, claimed_application["id"])
    assert has_field(text, "status", "failed"), text
    assert has_field(text, "error", AnalysisError.NO_PUBLIC_REPOS.value), text
    assert_counts(text, requests=2, repos=0, files=0)


async def test_final_info_of_a_rate_limited_cut_counts_the_request_that_cut(
    claimed_application, caplog
):
    caplog.set_level(logging.DEBUG)
    reader = api_with({("get_tree", API.full_name, "main"): err(Kind.RATE_LIMITED)})
    await run(claimed_application, reader)

    text = final_info(caplog, claimed_application["id"])
    assert has_field(text, "status", "failed"), text
    assert has_field(text, "error", AnalysisError.RATE_LIMITED.value), text
    assert has_field(text, "requests", len(reader.calls)), text


async def test_final_info_of_a_deadline_failure(claimed_application, caplog):
    caplog.set_level(logging.DEBUG)
    reader = api_reader(delay_seconds=0.2)
    await run_analysis(
        claimed_application["id"],
        claimed_application["started"],
        reader,
        claimed_application["factory"],
        timeout_seconds=0.05,
    )

    text = final_info(caplog, claimed_application["id"])
    assert has_field(text, "error", AnalysisError.NETWORK_ERROR.value), text


async def supersede_during_read(claimed_application):
    """Reader whose first call (after the pre-read ownership check) re-claims
    the row with a newer ``analysis_started_at``."""
    done = False

    async def hook(method, args):
        nonlocal done
        if done:
            return
        done = True
        async with claimed_application["factory"]() as session:
            application = await session.get(Application, claimed_application["id"])
            application.analysis_started_at = claimed_application[
                "started"
            ] + timedelta(minutes=1)
            await session.commit()

    return HookedReader(
        responses=dict(api_reader().responses),
        hook=hook,
    )


async def test_final_info_is_emitted_when_the_save_is_discarded_by_fencing(
    claimed_application, caplog
):
    # spec 003 §6.1: a newer claim during the reading changes
    # analysis_started_at: the result is discarded at save time, the INFO is
    # still written (decision of the orchestrator)
    caplog.set_level(logging.DEBUG)
    reader = await supersede_during_read(claimed_application)
    await run(claimed_application, reader)

    assert (await state(claimed_application))[0] == AnalysisStatus.RUNNING
    text = final_info(caplog, claimed_application["id"])
    assert has_field(text, "saved", "false"), text
    assert_counts(text, requests=7, repos=0, files=0)


# --- privacy of the logs (spec §14, CA-API-39) -------------------------------

SECRETS = (
    USERNAME,
    "zq-lucia-dev/",
    "bad-languages",
    "bad-tree",
    "requirements.txt",
    "package.json",
    "pyproject.toml",
    "github.com",
    "example.com",
    "lucía",
    "lucia@",
)


@pytest.mark.parametrize("scenario", ["skips", "completed", "failed", "discarded"])
async def test_logs_of_the_end_of_the_analysis_carry_no_candidate_data(
    claimed_application, caplog, hook_calls, scenario
):
    caplog.set_level(logging.DEBUG)
    started = claimed_application["started"]
    reader = {
        "skips": skipping_reader,
        "completed": api_reader,
        "failed": lambda: HookedReader(responses={("list_repositories", USERNAME): []}),
    }
    if scenario == "discarded":
        reader = await supersede_during_read(claimed_application)
    else:
        reader = reader[scenario]()
    await run_analysis(
        claimed_application["id"], started, reader, claimed_application["factory"]
    )

    text = logged(caplog)
    assert str(claimed_application["id"]) in text
    for secret in SECRETS:
        assert secret not in text, secret


# --- on_analysis_saved (inside the save transaction) -----------------------


async def test_hook_is_called_once_with_the_id_before_the_commit(
    claimed_application, hook_calls
):
    # CA-F1-01-02, spec §4: with the saved-but-not-committed completed analysis
    await run(claimed_application, api_reader())

    assert [c[0] for c in hook_calls] == [claimed_application["id"]]
    # from another connection inside the hook: still not committed
    assert hook_calls[0][1] == AnalysisStatus.RUNNING
    # from the save session: the new state is already there
    assert hook_calls[0][2] == AnalysisStatus.COMPLETED
    assert (await state(claimed_application))[0] == AnalysisStatus.COMPLETED


async def test_hook_is_called_when_every_repository_was_skipped(
    claimed_application, hook_calls
):
    # still completed (spec §6.3), so the hook runs
    reader = HookedReader(
        responses={
            ("list_repositories", USERNAME): [API],
            ("get_languages", API.full_name): err(Kind.REPOSITORY, 404),
        }
    )
    await run(claimed_application, reader)

    assert (await state(claimed_application))[0] == AnalysisStatus.COMPLETED
    assert len(hook_calls) == 1


@pytest.mark.parametrize(
    "responses",
    [
        {("list_repositories", USERNAME): []},
        {("list_repositories", USERNAME): err(Kind.UNEXPECTED)},
        {("get_tree", API.full_name, "main"): err(Kind.RATE_LIMITED)},
        {("get_tree", API.full_name, "main"): err(Kind.TRANSIENT)},
    ],
    ids=["no_public_repos", "unexpected", "rate_limited", "network_error"],
)
async def test_hook_is_called_once_also_when_the_analysis_failed(
    claimed_application, hook_calls, responses
):
    # spec 003 v0.6 §4: completed and failed
    await run(claimed_application, api_with(responses))

    assert (await state(claimed_application))[0] == AnalysisStatus.FAILED
    assert [c[0] for c in hook_calls] == [claimed_application["id"]]
    assert hook_calls[0][1:] == (AnalysisStatus.RUNNING, AnalysisStatus.FAILED)


async def test_hook_is_not_called_when_the_save_is_discarded_by_fencing(
    claimed_application, hook_calls
):
    await run(claimed_application, await supersede_during_read(claimed_application))

    assert (await state(claimed_application))[0] == AnalysisStatus.RUNNING
    assert hook_calls == []


EXCEPTIONS = [RuntimeError, ValueError, OSError, KeyError, SQLAlchemyError]
FAILING_READERS = {
    "completed": api_reader,
    "failed": lambda: HookedReader(responses={("list_repositories", USERNAME): []}),
}


@pytest.mark.parametrize("scenario", ["completed", "failed"])
@pytest.mark.parametrize("exception", EXCEPTIONS)
async def test_hook_failure_rolls_back_does_not_reraise_and_logs_only_the_id(
    claimed_application, caplog, monkeypatch, exception, scenario
):
    # CA-F1-01-20 (v0.6): any Exception; the save is undone; spec §14
    caplog.set_level(logging.DEBUG)
    calls = []

    async def failing(session, application_id):
        calls.append(application_id)
        raise exception("hook exploded")

    install_hook(monkeypatch, failing)

    await run(claimed_application, FAILING_READERS[scenario]())  # must not raise

    status, error, finished = await state(claimed_application)
    assert (status, error, finished) == (AnalysisStatus.RUNNING, None, None)
    assert calls == [claimed_application["id"]]
    assert await detected_rows(claimed_application) == []
    errors = [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert len(errors) == 1
    assert str(claimed_application["id"]) in errors[0].getMessage()
    text = logged(caplog)
    for secret in SECRETS:
        assert secret not in text, secret


@pytest.mark.parametrize("scenario", ["completed", "failed"])
async def test_hook_failure_emits_the_final_info_with_saved_false(
    claimed_application, caplog, monkeypatch, scenario
):
    caplog.set_level(logging.DEBUG)

    async def failing(session, application_id):
        raise RuntimeError("hook exploded")

    install_hook(monkeypatch, failing)
    await run(claimed_application, FAILING_READERS[scenario]())

    text = final_info(caplog, claimed_application["id"])
    assert has_field(text, "saved", "false"), text
    assert has_field(text, "status", scenario), text
    if scenario == "completed":
        assert_counts(text, requests=7, repos=0, files=0)
    else:
        assert_counts(text, requests=2, repos=0, files=0)
    assert (await state(claimed_application))[0] == AnalysisStatus.RUNNING


async def test_commit_failure_logs_one_error_and_emits_info_with_saved_false(
    claimed_application, caplog, monkeypatch
):
    # the failure happens in the commit itself: the hook adds an invalid row
    # without flushing, so the IntegrityError comes out of ``commit``
    caplog.set_level(logging.DEBUG)

    async def adds_invalid_row(session, application_id):
        session.add(
            SkillEvidence(
                application_id=uuid.uuid4(),
                skill_id=uuid.uuid4(),
                source=EvidenceSource.DECLARED,
            )
        )

    install_hook(monkeypatch, adds_invalid_row)
    await run(claimed_application, api_reader())

    assert await state(claimed_application) == (AnalysisStatus.RUNNING, None, None)
    errors = [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert len(errors) == 1
    assert str(claimed_application["id"]) in errors[0].getMessage()
    assert has_field(final_info(caplog, claimed_application["id"]), "saved", "false")


async def test_cancelled_error_from_the_hook_crosses_run_analysis_without_error_log(
    claimed_application, caplog, monkeypatch
):
    caplog.set_level(logging.DEBUG)

    async def cancelled(session, application_id):
        raise asyncio.CancelledError

    install_hook(monkeypatch, cancelled)
    with pytest.raises(asyncio.CancelledError):
        await run(claimed_application, api_reader())

    assert [r for r in caplog.records if r.levelno >= logging.ERROR] == []
    assert (await state(claimed_application))[0] == AnalysisStatus.RUNNING


# --- production wiring: real reader over MockTransport ----------------------


def _handler(request: httpx.Request) -> httpx.Response:
    path = request.url.path
    if path == "/rate_limit":
        return httpx.Response(200, json={"resources": {"core": {"remaining": 4000}}})
    if path == f"/users/{USERNAME}/repos":
        return httpx.Response(
            200,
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
    if path == "/graphql":
        return httpx.Response(
            200, json={"data": {"user": {"pinnedItems": {"nodes": []}}}}
        )
    if path.endswith("/languages"):
        return httpx.Response(200, json={"Python": 800})
    if "/git/trees/" in path:
        return httpx.Response(
            200,
            json={"tree": [{"path": "requirements.txt", "type": "blob", "size": 20}]},
        )
    if "/contents/" in path:
        return httpx.Response(404)  # a skipped file
    return httpx.Response(500)


async def test_real_reader_final_info_and_hook(
    claimed_application, caplog, hook_calls, monkeypatch
):
    monkeypatch.setenv("GITHUB_TOKEN", "ghp_test-secret-token")
    caplog.set_level(logging.DEBUG)
    async with httpx.AsyncClient(transport=httpx.MockTransport(_handler)) as client:
        await run(claimed_application, HttpGitHubReader(client))

    # reserve, repos, graphql, languages, tree, one file
    assert_counts(
        final_info(caplog, claimed_application["id"]), requests=6, repos=0, files=1
    )
    assert len(hook_calls) == 1
    text = logged(caplog)
    for secret in (*SECRETS, "ghp_test-secret-token"):
        assert secret not in text, secret
