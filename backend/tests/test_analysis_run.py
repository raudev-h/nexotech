"""``run_analysis`` happy path (T-BE-03.03): spec 003 §6.1, §6.2, §6.3, §7.1-§7.5,
§10, §14; CA-F1-01-02, CA-F1-01-04, CA-F1-02-06; plan P-04, P-06, §7.3.

Shape chosen by the test (plan P-04, no extra parameters)::

    await run_analysis(application_id, started_at, reader, session_factory)

The test claims the analysis itself with ``claim_for_analysis`` and passes the
returned ``started_at``. Everything uses ``committed_session_factory`` (real
commits) and results are read back with a fresh session. Settings come from the
environment (``ANALYSIS_MAX_REPOSITORIES`` ...), cleaned here so a developer's
``.env`` does not change the expectations.
"""

import json
import logging
import re
from datetime import timedelta
from urllib.parse import unquote

import httpx
import pytest
from sqlalchemy import delete, event

from app.core.ports import (
    GitHubReadError,
    GitHubReadErrorKind,
)
from app.integrations.github import HttpGitHubReader
from app.models import Application
from app.models.enums import AnalysisError, AnalysisStatus
from app.services import skill_detection
from app.services.skill_detection import MAX_FILE_BYTES
from tests.helpers import (
    API,
    API_TREE,
    PUSHED,
    USERNAME,
    HookedReader,
    api_expected,
    api_reader,
    blob,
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

# --- sequence and result ----------------------------------------------------


async def test_run_analysis_completes_with_expected_evidence(claimed_application):
    # spec 003 §6.3, §7.4; CA-F1-01-02, CA-F1-02-06
    await run(claimed_application, api_reader())

    status, error, finished = await state(claimed_application)
    assert (status, error) == (AnalysisStatus.COMPLETED, None)
    assert finished is not None
    assert key(await detected_rows(claimed_application)) == key(api_expected())
    # The declared evidence is not touched by the analysis.
    assert await declared_slugs(claimed_application) == ["fastapi"]


async def test_run_analysis_calls_the_reader_in_the_spec_order(claimed_application):
    # spec 003 §7.1, §7.2, §10: reserve, list, pinned, then per repo
    pinned = repo("zz-pinned", pushed=PUSHED - timedelta(days=300))
    recent = repo("recent")
    older = repo("older", pushed=PUSHED - timedelta(days=10))
    reader = HookedReader(
        responses={
            ("list_repositories", USERNAME): [older, pinned, recent],
            ("list_pinned_repositories", USERNAME): [pinned],
            ("get_tree", pinned.full_name, "main"): [
                blob("package.json"),
                blob("pkg/requirements.txt"),
                blob("requirements.txt"),
            ],
        }
    )
    await run(claimed_application, reader)

    assert reader.calls[:3] == [
        ("rate_limit_remaining", ()),
        ("list_repositories", (USERNAME,)),
        ("list_pinned_repositories", (USERNAME,)),
    ]
    assert reader.calls[3:] == [
        ("get_languages", (pinned.full_name,)),
        ("get_tree", (pinned.full_name, "main")),
        ("get_file", (pinned.full_name, "main", "package.json")),
        ("get_file", (pinned.full_name, "main", "requirements.txt")),
        ("get_file", (pinned.full_name, "main", "pkg/requirements.txt")),
        ("get_languages", (recent.full_name,)),
        ("get_tree", (recent.full_name, "main")),
        ("get_languages", (older.full_name,)),
        ("get_tree", (older.full_name, "main")),
    ]


async def test_run_analysis_skips_forks_archived_and_foreign_repos(claimed_application):
    # spec 003 §7.1
    reader = HookedReader(
        responses={
            ("list_repositories", USERNAME): [
                repo("fork", is_fork=True),
                repo("old", is_archived=True),
                repo("other", owner="zq-someone-else"),
                repo("mine"),
            ],
        }
    )
    await run(claimed_application, reader)

    languages = [a[0] for m, a in reader.calls if m == "get_languages"]
    assert languages == [f"{USERNAME}/mine"]


async def test_run_analysis_reads_at_most_five_files_per_repo(claimed_application):
    # spec 003 §7.2
    files = [
        "requirements.txt",
        "package.json",
        "pyproject.toml",
        "docker-compose.yml",
        "compose.yml",
        "compose.yaml",
        "docker-compose.yaml",
    ]
    reader = HookedReader(
        responses={
            ("list_repositories", USERNAME): [API],
            ("get_tree", API.full_name, "main"): [blob(f) for f in files],
        }
    )
    await run(claimed_application, reader)

    read = [a[2] for m, a in reader.calls if m == "get_file"]
    assert len(read) == 5
    assert read == sorted(files, key=str.casefold)[:5]


async def test_run_analysis_does_not_read_files_of_other_names(claimed_application):
    # spec 003 §7.2
    reader = HookedReader(
        responses={
            ("list_repositories", USERNAME): [API],
            ("get_tree", API.full_name, "main"): [
                blob("README.md"),
                blob("a/b/requirements.txt"),
            ],
        }
    )
    await run(claimed_application, reader)

    assert [m for m, _ in reader.calls if m == "get_file"] == []
    assert (await state(claimed_application))[0] == AnalysisStatus.COMPLETED


async def test_run_analysis_loads_the_catalog_once_per_analysis(claimed_application):
    # plan P-04 / tasks 03.03: the number of queries on skills does not grow
    # with the number of repositories
    engine = claimed_application["factory"].kw["bind"].sync_engine
    statements = []

    def capture(conn, cursor, statement, *args):
        if re.search(r"\bfrom skills\b", statement.lower()):
            statements.append(statement)

    event.listen(engine, "before_cursor_execute", capture)
    try:
        await run(claimed_application, api_reader())
        one_repo = len(statements)
        statements.clear()
        names = [repo(f"r{i}") for i in range(4)]
        claimed_application = await reclaim(claimed_application)
        await run(
            claimed_application,
            HookedReader(responses={("list_repositories", USERNAME): names}),
        )
        four_repos = len(statements)
    finally:
        event.remove(engine, "before_cursor_execute", capture)

    # one_repo: catalog + slug lookup of the save; four_repos: only the catalog
    # (no evidence, so the save does not look slugs up).
    assert one_repo >= 2
    assert four_repos == 1


# --- no analysable repos ----------------------------------------------------


async def test_run_analysis_without_analysable_repos_fails_with_no_public_repos(
    claimed_application,
):
    # spec 003 §6.3, §7.1; CA-F1-01-04
    reader = HookedReader(
        responses={
            ("list_repositories", USERNAME): [
                repo("fork", is_fork=True),
                repo("archived", is_archived=True),
            ]
        }
    )
    await run(claimed_application, reader)

    status, error, finished = await state(claimed_application)
    assert (status, error) == (AnalysisStatus.FAILED, AnalysisError.NO_PUBLIC_REPOS)
    assert finished is not None
    assert await detected_rows(claimed_application) == []
    assert [m for m, _ in reader.calls if m in ("get_languages", "get_tree")] == []


async def test_run_analysis_with_empty_listing_fails_with_no_public_repos(
    claimed_application,
):
    # spec 003 §6.3
    await run(claimed_application, HookedReader())

    status, error, finished = await state(claimed_application)
    assert (status, error) == (AnalysisStatus.FAILED, AnalysisError.NO_PUBLIC_REPOS)
    assert finished is not None
    assert await detected_rows(claimed_application) == []


async def test_run_analysis_for_unknown_user_fails_with_no_public_repos(
    claimed_application,
):
    # spec 003 §6.3 (H-10): the port answers [] to the listing (404) and raises
    # ``unexpected`` for the pinned repositories (GraphQL NOT_FOUND); with an
    # empty listing the pinned repositories are not even requested
    reader = HookedReader(
        responses={
            ("list_repositories", USERNAME): [],
            ("list_pinned_repositories", USERNAME): GitHubReadError(
                GitHubReadErrorKind.UNEXPECTED, status_code=200
            ),
        }
    )
    await run(claimed_application, reader)

    status, error, _ = await state(claimed_application)
    assert (status, error) == (AnalysisStatus.FAILED, AnalysisError.NO_PUBLIC_REPOS)
    assert await detected_rows(claimed_application) == []
    assert [m for m, _ in reader.calls] == ["rate_limit_remaining", "list_repositories"]


async def test_run_analysis_for_a_deleted_application_does_nothing(
    claimed_application, caplog
):
    # the row is gone (a running analysis always has a username, table CHECK)
    async with claimed_application["factory"]() as session:
        await session.execute(
            delete(Application).where(Application.id == claimed_application["id"])
        )
        await session.commit()
    reader = HookedReader()
    caplog.set_level(logging.DEBUG)
    await run(claimed_application, reader)

    assert reader.calls == []
    warnings = [r for r in caplog.records if r.levelno >= logging.WARNING]
    assert [r.getMessage() for r in warnings] == [
        f"analysis skipped: application not found (application={claimed_application['id']})"
    ]


async def test_run_analysis_failed_result_keeps_declared_evidence(claimed_application):
    # spec 003 §6.1: only the detected evidence is replaced
    await run(claimed_application, HookedReader())

    assert (await state(claimed_application))[0] == AnalysisStatus.FAILED
    assert await declared_slugs(claimed_application) == ["fastapi"]


# --- falsy values -----------------------------------------------------------


async def test_run_analysis_repo_with_empty_languages_and_tree_completes(
    claimed_application,
):
    # edge: {} and [] are valid answers, not "missing"
    reader = HookedReader(
        responses={
            ("list_repositories", USERNAME): [API],
            ("get_languages", API.full_name): {},
            ("get_tree", API.full_name, "main"): [],
        }
    )
    await run(claimed_application, reader)

    status, error, _ = await state(claimed_application)
    assert (status, error) == (AnalysisStatus.COMPLETED, None)
    assert await detected_rows(claimed_application) == []


async def test_run_analysis_file_that_cannot_be_decoded_is_skipped(claimed_application):
    # edge: ``get_file`` returns None (port contract); the file is not a crash
    reader = HookedReader(
        responses={
            ("list_repositories", USERNAME): [API],
            ("get_tree", API.full_name, "main"): [
                blob("package.json"),
                blob("requirements.txt"),
            ],
            ("get_file", API.full_name, "main", "package.json"): None,
            ("get_file", API.full_name, "main", "requirements.txt"): "fastapi\n",
        }
    )
    await run(claimed_application, reader)

    assert (await state(claimed_application))[0] == AnalysisStatus.COMPLETED
    slugs = {row[0] for row in await detected_rows(claimed_application)}
    assert "fastapi" in slugs


async def test_run_analysis_empty_file_text_is_not_an_error(claimed_application):
    # edge: "" is falsy but valid text
    reader = HookedReader(
        responses={
            ("list_repositories", USERNAME): [API],
            ("get_tree", API.full_name, "main"): [blob("requirements.txt")],
            ("get_file", API.full_name, "main", "requirements.txt"): "",
        }
    )
    await run(claimed_application, reader)

    assert (await state(claimed_application))[:2] == (AnalysisStatus.COMPLETED, None)
    assert {row[0] for row in await detected_rows(claimed_application)} == {"python"}


# --- request budget ---------------------------------------------------------


async def test_run_analysis_with_ten_repos_makes_at_most_73_calls(claimed_application):
    # spec 003 §7.2, §10: reserve + listing + pinned + 10 x (1 + 1 + 5)
    files = [
        "requirements.txt",
        "package.json",
        "pyproject.toml",
        "docker-compose.yml",
        "compose.yml",
        "compose.yaml",
    ]
    repos = [repo(f"r{i:02d}", pushed=PUSHED - timedelta(days=i)) for i in range(12)]
    responses = {("list_repositories", USERNAME): repos}
    for item in repos:
        responses[("get_tree", item.full_name, "main")] = [blob(f) for f in files]
    reader = HookedReader(responses=responses)
    await run(claimed_application, reader)

    assert len(reader.calls) == 73
    assert (await state(claimed_application))[0] == AnalysisStatus.COMPLETED
    analysed = [a[0] for m, a in reader.calls if m == "get_languages"]
    assert analysed == [r.full_name for r in repos[:10]]


async def test_run_analysis_honours_the_max_repositories_setting(
    claimed_application, monkeypatch
):
    # spec 003 §7.1, plan P-15
    monkeypatch.setenv("ANALYSIS_MAX_REPOSITORIES", "2")
    repos = [repo(f"r{i}", pushed=PUSHED - timedelta(days=i)) for i in range(5)]
    reader = HookedReader(responses={("list_repositories", USERNAME): repos})
    await run(claimed_application, reader)

    analysed = [a[0] for m, a in reader.calls if m == "get_languages"]
    assert analysed == [r.full_name for r in repos[:2]]


# --- state during the run and the database ---------------------------------


async def test_run_analysis_is_running_without_finished_at_during_the_run(
    claimed_application,
):
    # spec 003 §6.1
    seen = []

    async def hook(method, args):
        seen.append((method, await state(claimed_application)))

    await run(claimed_application, api_reader(hook=hook))

    assert len(seen) >= 5
    for method, (status, error, finished) in seen:
        assert (status, error, finished) == (AnalysisStatus.RUNNING, None, None), method


async def test_run_analysis_holds_no_database_connection_while_waiting_for_the_reader(
    claimed_application,
):
    # spec 003 §6.2: the database is only used to claim and to save
    engine = claimed_application["factory"].kw["bind"].sync_engine
    checked_out = 0
    held = []

    def on_checkout(*args):
        nonlocal checked_out
        checked_out += 1

    def on_checkin(*args):
        nonlocal checked_out
        checked_out -= 1

    async def hook(method, args):
        held.append(checked_out)

    event.listen(engine, "checkout", on_checkout)
    event.listen(engine, "checkin", on_checkin)
    try:
        await run(claimed_application, api_reader(hook=hook))
    finally:
        event.remove(engine, "checkout", on_checkout)
        event.remove(engine, "checkin", on_checkin)

    assert len(held) >= 5
    assert held == [0] * len(held)
    assert (await state(claimed_application))[0] == AnalysisStatus.COMPLETED


async def test_run_analysis_result_survives_a_new_session(claimed_application):
    # the commit is real: read through another session after a rollback
    await run(claimed_application, api_reader())

    async with claimed_application["factory"]() as session:
        await session.rollback()
    assert (await state(claimed_application))[0] == AnalysisStatus.COMPLETED
    assert len(await detected_rows(claimed_application)) == 5


# --- file size --------------------------------------------------------------

HEAD = "fastapi\n# "  # 10 bytes


def _text_of_bytes(total: int, filler: str) -> str:
    size = len(filler.encode())
    assert (total - len(HEAD.encode())) % size == 0
    return HEAD + filler * ((total - len(HEAD.encode())) // size)


def _fastapi_reader(text):
    return HookedReader(
        responses={
            ("list_repositories", USERNAME): [API],
            ("get_tree", API.full_name, "main"): [blob("requirements.txt", size=10)],
            ("get_file", API.full_name, "main", "requirements.txt"): text,
        }
    )


@pytest.mark.parametrize(
    "text",
    [
        pytest.param(_text_of_bytes(MAX_FILE_BYTES, "a"), id="ascii-at-limit"),
        pytest.param(
            _text_of_bytes(MAX_FILE_BYTES, "é"),
            id="multibyte-at-limit",
        ),
    ],
)
async def test_run_analysis_interprets_a_file_of_exactly_the_limit(
    claimed_application, text
):
    # tasks 03.03 / T-BE-02.03 review: the limit is in UTF-8 bytes, inclusive
    assert len(text.encode()) == MAX_FILE_BYTES
    await run(claimed_application, _fastapi_reader(text))

    slugs = {(r[0], r[2]) for r in await detected_rows(claimed_application)}
    assert ("fastapi", "requirements.txt") in slugs


@pytest.mark.parametrize(
    "text",
    [
        pytest.param(_text_of_bytes(MAX_FILE_BYTES, "a") + "a", id="ascii-plus-one"),
        pytest.param(
            _text_of_bytes(MAX_FILE_BYTES, "é") + "a",
            id="multibyte-plus-one-byte",
        ),
    ],
)
async def test_run_analysis_discards_a_file_over_the_limit_before_parsing(
    claimed_application, text, monkeypatch
):
    # tasks 03.03: one byte over is discarded, even if its characters are few
    assert len(text.encode()) > MAX_FILE_BYTES
    parsed = []
    real = skill_detection.parse_requirements
    monkeypatch.setattr(
        skill_detection,
        "parse_requirements",
        lambda t: parsed.append(len(t)) or real(t),
    )
    await run(claimed_application, _fastapi_reader(text))

    assert parsed == []
    status, error, _ = await state(claimed_application)
    assert (status, error) == (AnalysisStatus.COMPLETED, None)
    slugs = {(r[0], r[2]) for r in await detected_rows(claimed_application)}
    assert ("fastapi", "requirements.txt") not in slugs
    assert ("python", "requirements.txt") in slugs  # the tree still counts


async def test_run_analysis_chars_under_limit_but_bytes_over_is_discarded(
    claimed_application,
):
    # edge: len(text) < MAX_FILE_BYTES but the UTF-8 size is above it
    text = _text_of_bytes(MAX_FILE_BYTES, "é") + "é"
    assert len(text) < MAX_FILE_BYTES < len(text.encode())
    await run(claimed_application, _fastapi_reader(text))

    assert (await state(claimed_application))[0] == AnalysisStatus.COMPLETED
    slugs = {(r[0], r[2]) for r in await detected_rows(claimed_application)}
    assert ("fastapi", "requirements.txt") not in slugs
    assert ("python", "requirements.txt") in slugs


# --- determinism ------------------------------------------------------------


async def test_run_analysis_is_deterministic_whatever_the_order_of_the_answers(
    claimed_application,
):
    # spec 003 §7.5
    other = repo("web", pushed=PUSHED - timedelta(days=3))

    def reader(reverse):
        def order(items):
            return list(reversed(items)) if reverse else list(items)

        return HookedReader(
            responses={
                ("list_repositories", USERNAME): order([API, other]),
                ("get_languages", API.full_name): {"Python": 80.0},
                ("get_languages", other.full_name): {"JavaScript": 90.0, "HTML": 10.0},
                ("get_tree", API.full_name, "main"): order(API_TREE),
                ("get_tree", other.full_name, "main"): order(
                    [blob("package.json"), blob("Dockerfile")]
                ),
                ("get_file", API.full_name, "main", "requirements.txt"): "fastapi\n",
                ("get_file", other.full_name, "main", "package.json"): json.dumps(
                    {"dependencies": {"react": "1"}}
                ),
            }
        )

    await run(claimed_application, reader(False))
    first = await detected_rows(claimed_application)
    second_seed = await reclaim(claimed_application)
    await run(second_seed, reader(True))
    second = await detected_rows(second_seed)

    assert first == second
    assert {r[0] for r in first} >= {
        "python",
        "fastapi",
        "react",
        "javascript",
        "docker",
    }


# --- logs -------------------------------------------------------------------


async def test_run_analysis_logs_nothing_about_the_candidate(
    claimed_application, caplog
):
    # spec 003 §14: no user, repos, paths, urls
    caplog.set_level(logging.DEBUG)
    await run(claimed_application, api_reader())

    assert (await state(claimed_application))[0] == AnalysisStatus.COMPLETED
    text = logged(caplog)
    for secret in (
        USERNAME,
        "zq-lucia-dev/api",
        "requirements.txt",
        "pyproject.toml",
        "github.com",
        "lucía",
        "example.com",
        "fastapi[standard]",
    ):
        assert secret not in text, secret


# --- production wiring ------------------------------------------------------


async def test_run_analysis_with_the_real_reader_over_a_mock_transport(
    claimed_application, monkeypatch
):
    # plan §10: the real HttpGitHubReader, only the network is replaced
    monkeypatch.setenv("GITHUB_TOKEN", "ghp_test-secret-token")
    paths = []

    def handler(request: httpx.Request) -> httpx.Response:
        path = unquote(request.url.path)
        paths.append(path)
        if path == "/rate_limit":
            return httpx.Response(
                200, json={"resources": {"core": {"remaining": 4000}}}
            )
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
            return httpx.Response(200, json={"Python": 800, "Dockerfile": 200})
        if "/git/trees/" in path:
            return httpx.Response(
                200,
                json={
                    "tree": [
                        {"path": "requirements.txt", "type": "blob", "size": 20},
                        {"path": "Dockerfile", "type": "blob", "size": 20},
                        {"path": "backend/pyproject.toml", "type": "blob", "size": 20},
                        {"path": "backend", "type": "tree"},
                    ]
                },
            )
        if "/contents/" in path:
            return httpx.Response(200, content=b"fastapi[standard]>=0.1\n")
        return httpx.Response(500)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        await run(claimed_application, HttpGitHubReader(client))

    assert (await state(claimed_application))[:2] == (AnalysisStatus.COMPLETED, None)
    assert key(await detected_rows(claimed_application)) == key(api_expected())
    assert paths[0] == "/rate_limit"
