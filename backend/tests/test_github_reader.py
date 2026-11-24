"""HttpGitHubReader: listing and rate limit (T-BE-02.02); languages, tree and
file (T-BE-02.03); pinned repositories by GraphQL (T-BE-02.04); bio (T-BE-02.05).

spec 003 §6.3, §6.5, §10, §14; plan P-01, P-13, P-16; CA-API-38, CA-F1-01-07,
CA-F1-01-08, CA-API-39.
"""

import json
import logging
from datetime import UTC, datetime

import httpx
import pytest

from app.core.ports import (
    GitHubReadError,
    GitHubReadErrorKind,
    RepositoryInfo,
    TreeEntry,
)
from app.integrations import github
from app.integrations.github import HttpGitHubReader

TOKEN = "ghp_test-secret-token"
USERNAME = "secret-user-42"
REPO_NAME = "secret-repo-name"
KIND = GitHubReadErrorKind


@pytest.fixture(autouse=True)
def _token(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("GITHUB_TOKEN", TOKEN)


def _client(handler) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


def _respond(status: int, body=None, headers=None):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, json=body, headers=headers)

    return handler


def _raiser(exc: Exception):
    def handler(request: httpx.Request) -> httpx.Response:
        raise exc

    return handler


def _repo(**overrides) -> dict:
    repo = {
        "full_name": f"{USERNAME}/{REPO_NAME}",
        "html_url": f"https://github.com/{USERNAME}/{REPO_NAME}",
        "url": f"https://api.github.com/repos/{USERNAME}/{REPO_NAME}",
        "default_branch": "main",
        "pushed_at": "2025-03-04T05:06:07Z",
        "fork": False,
        "archived": False,
        "owner": {"login": USERNAME},
    }
    repo.update(overrides)
    return repo


async def _list(handler, username: str = USERNAME):
    async with _client(handler) as client:
        return await HttpGitHubReader(client).list_repositories(username)


async def _rate(handler):
    async with _client(handler) as client:
        return await HttpGitHubReader(client).rate_limit_remaining()


async def _raises(call, handler) -> GitHubReadError:
    with pytest.raises(GitHubReadError) as info:
        await call(handler)
    return info.value


CALLS = [pytest.param(_list, id="list"), pytest.param(_rate, id="rate_limit")]


# --- request shape -------------------------------------------------------


async def test_list_repositories_request_url_params_headers_and_timeout():
    # CA-API-38, plan P-13, P-16
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json=[])

    await _list(handler, "laura-dev")

    assert len(captured) == 1
    request = captured[0]
    assert request.method == "GET"
    assert request.url.scheme == "https"
    assert request.url.host == "api.github.com"
    assert request.url.path == "/users/laura-dev/repos"
    assert dict(request.url.params) == {
        "type": "owner",
        "sort": "pushed",
        "per_page": "100",
    }
    assert request.headers["Authorization"] == f"Bearer {TOKEN}"
    assert request.headers["Accept"] == "application/vnd.github+json"
    assert request.headers["X-GitHub-Api-Version"] == "2022-11-28"
    assert request.headers["User-Agent"] == "nexotech-backend"
    assert request.extensions["timeout"] == {
        "connect": 10,
        "read": 10,
        "write": 10,
        "pool": 10,
    }


async def test_rate_limit_request_url_headers_and_timeout():
    # plan P-13, P-16
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json={"resources": {"core": {"remaining": 4999}}})

    assert await _rate(handler) == 4999

    request = captured[0]
    assert request.method == "GET"
    assert str(request.url) == "https://api.github.com/rate_limit"
    assert request.headers["Authorization"] == f"Bearer {TOKEN}"
    assert request.headers["Accept"] == "application/vnd.github+json"
    assert request.headers["X-GitHub-Api-Version"] == "2022-11-28"
    assert request.headers["User-Agent"] == "nexotech-backend"
    assert request.extensions["timeout"]["read"] == 10


async def test_username_with_special_characters_is_percent_encoded():
    # spec 003 §14, T-BE-02.02
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json=[])

    await _list(handler, "../orgs/x?y#z")

    request = captured[0]
    assert request.url.host == "api.github.com"
    assert request.url.raw_path.startswith(b"/users/..%2Forgs%2Fx%3Fy%23z/repos?")
    assert dict(request.url.params)["type"] == "owner"


async def test_token_is_read_on_every_call_and_stripped(
    monkeypatch: pytest.MonkeyPatch,
):
    # precedent verify_user; spec 003 §14
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers["Authorization"])
        return httpx.Response(200, json=[])

    async with _client(handler) as client:
        reader = HttpGitHubReader(client)
        monkeypatch.setenv("GITHUB_TOKEN", "first\n")
        await reader.list_repositories("a")
        monkeypatch.setenv("GITHUB_TOKEN", " second ")
        await reader.list_repositories("a")

    assert seen == ["Bearer first", "Bearer second"]


async def test_token_is_not_set_on_the_shared_client():
    # precedent verify_user: token only travels per request
    async with _client(_respond(200, [])) as client:
        await HttpGitHubReader(client).list_repositories("a")
        assert "authorization" not in client.headers


# --- mapping -------------------------------------------------------------


async def test_list_repositories_maps_fields_to_repository_info():
    # CA-API-38, spec 003 §7.1, §7.4
    body = [
        _repo(),
        _repo(
            full_name="other/forked",
            html_url="https://github.com/other/forked",
            default_branch="dev",
            pushed_at="2024-01-02T03:04:05+02:00",
            fork=True,
            archived=True,
            owner={"login": "other"},
        ),
    ]

    result = await _list(_respond(200, body))

    assert result == [
        RepositoryInfo(
            full_name=f"{USERNAME}/{REPO_NAME}",
            url=f"https://github.com/{USERNAME}/{REPO_NAME}",
            default_branch="main",
            last_activity_at=datetime(2025, 3, 4, 5, 6, 7, tzinfo=UTC),
            is_fork=False,
            is_archived=False,
            owner=USERNAME,
        ),
        RepositoryInfo(
            full_name="other/forked",
            url="https://github.com/other/forked",
            default_branch="dev",
            last_activity_at=datetime(2024, 1, 2, 1, 4, 5, tzinfo=UTC),
            is_fork=True,
            is_archived=True,
            owner="other",
        ),
    ]


async def test_list_repositories_uses_html_url_never_api_url():
    # spec 003 §7.4
    (info,) = await _list(_respond(200, [_repo()]))
    assert info.url.startswith("https://github.com/")
    assert "api.github.com" not in info.url


async def test_list_repositories_pushed_at_is_aware_utc():
    # spec 003 §7.1
    (info,) = await _list(_respond(200, [_repo(pushed_at="2025-03-04T05:06:07Z")]))
    assert info.last_activity_at.tzinfo is not None
    assert info.last_activity_at.utcoffset().total_seconds() == 0


async def test_list_repositories_keeps_order_of_the_response():
    # plan P-13: GitHub sorts by pushed, the client does not reorder
    body = [_repo(full_name=f"u/r{i}") for i in (3, 1, 2)]
    result = await _list(_respond(200, body))
    assert [r.full_name for r in result] == ["u/r3", "u/r1", "u/r2"]


async def test_list_repositories_empty_list_returns_empty():
    assert await _list(_respond(200, [])) == []


@pytest.mark.parametrize(
    "overrides",
    [
        {"pushed_at": None},
        {"default_branch": None},
        {"pushed_at": None, "default_branch": None},
    ],
)
async def test_list_repositories_drops_empty_repos_with_null_fields(overrides):
    # review of T-BE-01.01, spec 003 §7.1
    body = [_repo(full_name="u/empty", **overrides), _repo(full_name="u/ok")]
    result = await _list(_respond(200, body))
    assert [r.full_name for r in result] == ["u/ok"]


@pytest.mark.parametrize("missing", ["pushed_at", "default_branch"])
async def test_list_repo_with_missing_key_is_unexpected(missing):
    # only an explicit null means "empty repo"; a missing key is malformed
    repo = _repo()
    del repo[missing]
    error = await _raises(_list, _respond(200, [repo]))
    assert error.kind is KIND.UNEXPECTED


async def test_list_repositories_404_returns_empty_list():
    # CA-API-38, spec 003 §6.3: unknown user is not an error
    assert await _list(_respond(404, {"message": "Not Found"})) == []


# --- failure classes (table per endpoint) --------------------------------

FAILURES = [
    pytest.param(401, None, KIND.TOKEN_REJECTED, id="401"),
    pytest.param(403, {"x-ratelimit-remaining": "0"}, KIND.RATE_LIMITED, id="403-rl"),
    pytest.param(429, {"x-ratelimit-remaining": "0"}, KIND.RATE_LIMITED, id="429-rl"),
    pytest.param(403, {"Retry-After": "60"}, KIND.RATE_LIMITED, id="403-retry"),
    pytest.param(429, {"Retry-After": "60"}, KIND.RATE_LIMITED, id="429-retry"),
    pytest.param(500, None, KIND.TRANSIENT, id="500"),
    pytest.param(502, None, KIND.TRANSIENT, id="502"),
    pytest.param(503, None, KIND.TRANSIENT, id="503"),
    pytest.param(403, None, KIND.UNEXPECTED, id="403-plain"),
    pytest.param(403, {"x-ratelimit-remaining": "7"}, KIND.UNEXPECTED, id="403-quota"),
    pytest.param(429, None, KIND.UNEXPECTED, id="429-plain"),
    pytest.param(400, None, KIND.UNEXPECTED, id="400"),
    pytest.param(410, None, KIND.UNEXPECTED, id="410"),
    pytest.param(422, None, KIND.UNEXPECTED, id="422"),
    pytest.param(
        301, {"Location": "https://api.github.com/x"}, KIND.UNEXPECTED, id="301"
    ),
    pytest.param(
        302, {"Location": "https://api.github.com/x"}, KIND.UNEXPECTED, id="302"
    ),
    pytest.param(304, None, KIND.UNEXPECTED, id="304"),
]


@pytest.mark.parametrize("call", CALLS)
@pytest.mark.parametrize(("status", "headers", "kind"), FAILURES)
async def test_error_status_maps_to_failure_class(call, status, headers, kind):
    # spec 003 §6.3, plan P-01
    error = await _raises(call, _respond(status, {"message": "x"}, headers))
    assert error.kind is kind
    assert error.status_code == status


async def test_rate_limit_endpoint_404_is_unexpected():
    # 404 only means "no user" for the listing
    error = await _raises(_rate, _respond(404, {"message": "Not Found"}))
    assert error.kind is KIND.UNEXPECTED
    assert error.status_code == 404


@pytest.mark.parametrize("call", CALLS)
@pytest.mark.parametrize(
    "exc",
    [
        httpx.ConnectTimeout("t"),
        httpx.ReadTimeout("t"),
        httpx.PoolTimeout("t"),
        httpx.ConnectError("c"),
        httpx.ReadError("r"),
        httpx.RemoteProtocolError("p"),
    ],
    ids=lambda e: type(e).__name__,
)
async def test_network_errors_and_timeouts_map_to_transient(call, exc):
    # spec 003 §6.3
    error = await _raises(call, _raiser(exc))
    assert error.kind is KIND.TRANSIENT


@pytest.mark.parametrize("call", CALLS)
@pytest.mark.parametrize(
    "exc",
    [
        httpx.DecodingError("bad gzip"),
        httpx.InvalidURL("bad url"),
        httpx.UnsupportedProtocol("proto"),
        httpx.TooManyRedirects("m"),
        ValueError("odd"),
    ],
    ids=lambda e: type(e).__name__,
)
async def test_non_transport_httpx_errors_map_to_unexpected(call, exc):
    # checklist: exceptions outside httpx.TransportError / HTTPError; the
    # reader only ever raises GitHubReadError
    error = await _raises(call, _raiser(exc))
    assert error.kind is KIND.UNEXPECTED


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, content=b"not json"),
        httpx.Response(200, content=b""),
        httpx.Response(200, json={"message": "dict, not list"}),
        httpx.Response(200, json=None),
        httpx.Response(200, json="text"),
        httpx.Response(200, json=0),
        httpx.Response(200, json={}),
        httpx.Response(200, json=["not-an-object"]),
        httpx.Response(200, json=[None]),
        httpx.Response(200, json=[[]]),
        httpx.Response(200, json=[{}]),
        httpx.Response(200, json=[{"full_name": "a/b"}]),
    ],
    ids=lambda r: r.content.decode()[:40] or "empty",
)
async def test_list_unexpected_json_is_unexpected_with_status_200(response):
    # spec 003 §6.3, checklist: unexpected JSON types
    error = await _raises(_list, lambda request: response)
    assert error.kind is KIND.UNEXPECTED
    assert error.status_code == 200


@pytest.mark.parametrize(
    "overrides",
    [
        {"full_name": 5},
        {"full_name": ""},
        {"html_url": None},
        {"html_url": 3},
        {"default_branch": 7},
        {"default_branch": ""},
        {"pushed_at": "not a date"},
        {"pushed_at": 12345},
        {"pushed_at": ""},
        {"fork": "false"},
        {"fork": None},
        {"fork": 0},
        {"archived": "no"},
        {"archived": None},
        {"owner": None},
        {"owner": "login"},
        {"owner": {}},
        {"owner": {"login": 5}},
    ],
    ids=str,
)
async def test_list_repo_with_wrong_field_types_is_unexpected(overrides):
    # checklist: falsy / wrong-typed values; never a bare KeyError/TypeError
    error = await _raises(_list, _respond(200, [_repo(**overrides)]))
    assert error.kind is KIND.UNEXPECTED


async def test_list_naive_pushed_at_is_treated_as_utc():
    # spec 003 §7.1: aware UTC; a naive value is read as UTC
    result = await _list(_respond(200, [_repo(pushed_at="2025-03-04T05:06:07")]))
    assert result[0].last_activity_at == datetime(2025, 3, 4, 5, 6, 7, tzinfo=UTC)


@pytest.mark.parametrize(
    "body",
    [
        None,
        [],
        {},
        "text",
        {"resources": None},
        {"resources": {}},
        {"resources": {"core": None}},
        {"resources": {"core": {}}},
        {"resources": {"core": {"remaining": None}}},
        {"resources": {"core": {"remaining": "5000"}}},
        {"resources": {"core": {"remaining": True}}},
        {"resources": {"core": {"remaining": 12.5}}},
        {"resources": {"core": {"remaining": -1}}},
        {"rate": {"remaining": 10}},
    ],
    ids=str,
)
async def test_rate_limit_unexpected_json_is_unexpected(body):
    # checklist: unexpected JSON types (the shape is resources.core.remaining)
    error = await _raises(_rate, _respond(200, body))
    assert error.kind is KIND.UNEXPECTED
    assert error.status_code == 200


async def test_rate_limit_not_json_is_unexpected():
    error = await _raises(_rate, lambda r: httpx.Response(200, content=b"<html>"))
    assert error.kind is KIND.UNEXPECTED


@pytest.mark.parametrize("remaining", [0, 1, 4999])
async def test_rate_limit_returns_remaining_including_zero(remaining):
    # checklist: falsy 0 is a valid value, not "missing"
    body = {"resources": {"core": {"remaining": remaining, "limit": 5000}}}
    assert await _rate(_respond(200, body)) == remaining


# --- missing token ---------------------------------------------------------


@pytest.mark.parametrize("call", CALLS)
@pytest.mark.parametrize("value", [None, "", "   ", "\t\n", "tökén"])
async def test_missing_or_unusable_token_raises_token_rejected_without_request(
    monkeypatch: pytest.MonkeyPatch, caplog, call, value
):
    # decision (report): same class as a 401, no request is made; precedent
    # verify_user (missing/empty/whitespace/non-ASCII token)
    if value is None:
        monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    else:
        monkeypatch.setenv("GITHUB_TOKEN", value)
    caplog.set_level(logging.DEBUG)
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json=[])

    error = await _raises(call, handler)

    assert error.kind is KIND.TOKEN_REJECTED
    assert error.status_code is None
    assert requests == []
    errors = [r for r in caplog.records if r.levelno == logging.ERROR]
    assert len(errors) == 1
    assert "GITHUB_TOKEN" in errors[0].getMessage()
    assert "tökén" not in caplog.text


# --- last_rate_limit_remaining -------------------------------------------


async def test_last_rate_limit_remaining_is_none_before_any_call():
    # spec 003 §6.5
    async with _client(_respond(200, [])) as client:
        assert HttpGitHubReader(client).last_rate_limit_remaining is None


async def test_last_rate_limit_remaining_follows_each_response():
    # CA-F1-01-08, spec 003 §6.5
    values = iter(["4000", "3999", "0"])

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, json=[], headers={"x-ratelimit-remaining": next(values)}
        )

    async with _client(handler) as client:
        reader = HttpGitHubReader(client)
        seen = []
        for _ in range(3):
            await reader.list_repositories("a")
            seen.append(reader.last_rate_limit_remaining)

    assert seen == [4000, 3999, 0]


async def test_last_rate_limit_remaining_is_kept_when_header_is_missing():
    responses = iter(
        [
            httpx.Response(200, json=[], headers={"x-ratelimit-remaining": "42"}),
            httpx.Response(200, json=[]),
        ]
    )
    async with _client(lambda request: next(responses)) as client:
        reader = HttpGitHubReader(client)
        await reader.list_repositories("a")
        await reader.list_repositories("a")
        assert reader.last_rate_limit_remaining == 42


@pytest.mark.parametrize("value", ["abc", "", " ", "1.5", "-3", "NaN", "٣".encode()])
async def test_last_rate_limit_remaining_ignores_non_numeric_header(value):
    # checklist: non-numeric x-ratelimit-remaining must not break the call
    responses = iter(
        [
            httpx.Response(200, json=[], headers={"x-ratelimit-remaining": "42"}),
            httpx.Response(200, json=[], headers={"x-ratelimit-remaining": value}),
        ]
    )
    async with _client(lambda request: next(responses)) as client:
        reader = HttpGitHubReader(client)
        await reader.list_repositories("a")
        assert await reader.list_repositories("a") == []
        assert reader.last_rate_limit_remaining == 42


async def test_last_rate_limit_remaining_is_updated_on_error_responses():
    # spec 003 §6.5: every response, also failed ones
    async with _client(_respond(403, {}, {"x-ratelimit-remaining": "0"})) as client:
        reader = HttpGitHubReader(client)
        with pytest.raises(GitHubReadError):
            await reader.list_repositories("a")
        assert reader.last_rate_limit_remaining == 0


async def test_last_rate_limit_remaining_is_updated_by_rate_limit_call():
    body = {"resources": {"core": {"remaining": 10}}}
    async with _client(_respond(200, body, {"x-ratelimit-remaining": "10"})) as client:
        reader = HttpGitHubReader(client)
        await reader.rate_limit_remaining()
        assert reader.last_rate_limit_remaining == 10


async def test_last_rate_limit_remaining_is_updated_on_404_listing():
    async with _client(_respond(404, {}, {"x-ratelimit-remaining": "77"})) as client:
        reader = HttpGitHubReader(client)
        assert await reader.list_repositories("a") == []
        assert reader.last_rate_limit_remaining == 77


# --- logs ----------------------------------------------------------------


def _assert_no_sensitive_data(caplog: pytest.LogCaptureFixture) -> None:
    for secret in (USERNAME, REPO_NAME, TOKEN, "api.github.com", "github.com/"):
        assert secret not in caplog.text


async def test_401_logs_error_about_rejected_token_without_data(
    caplog: pytest.LogCaptureFixture,
):
    # T-BE-02.02, CA-API-39
    caplog.set_level(logging.DEBUG)
    await _raises(_list, _respond(401, {"message": "Bad credentials"}))
    errors = [r for r in caplog.records if r.levelno == logging.ERROR]
    assert len(errors) == 1
    assert "GITHUB_TOKEN" in errors[0].getMessage()
    assert "rejected" in errors[0].getMessage()
    assert "401" in errors[0].getMessage()
    _assert_no_sensitive_data(caplog)


@pytest.mark.parametrize("status", [400, 403, 410, 422, 301, 304])
async def test_unexpected_status_logs_error_with_http_code(
    caplog: pytest.LogCaptureFixture, status
):
    # T-BE-02.02: "unexpected con el código HTTP en el log"
    caplog.set_level(logging.DEBUG)
    await _raises(_list, _respond(status, {"message": f"{USERNAME} {REPO_NAME}"}))
    mine = [r for r in caplog.records if r.levelno == logging.ERROR]
    assert any(str(status) in r.getMessage() for r in mine)
    _assert_no_sensitive_data(caplog)


async def test_unexpected_json_logs_http_code_without_body(
    caplog: pytest.LogCaptureFixture,
):
    caplog.set_level(logging.DEBUG)
    await _raises(_list, _respond(200, {"message": f"{USERNAME} {REPO_NAME}"}))
    assert any(
        "200" in r.getMessage() for r in caplog.records if r.levelno == logging.ERROR
    )
    _assert_no_sensitive_data(caplog)


@pytest.mark.parametrize(
    "exc",
    [
        httpx.ConnectError(f"cannot reach https://api.github.com/users/{USERNAME}"),
        httpx.ReadTimeout(f"timeout {USERNAME}"),
        httpx.DecodingError(f"decoding {USERNAME}/{REPO_NAME}"),
        httpx.InvalidURL(f"invalid {USERNAME} {TOKEN}"),
    ],
    ids=lambda e: type(e).__name__,
)
async def test_exceptions_log_only_the_class_name(
    caplog: pytest.LogCaptureFixture, exc
):
    # spec 003 §14: exception text can carry the URL or the token
    caplog.set_level(logging.DEBUG)
    await _raises(_list, _raiser(exc))
    assert any(type(exc).__name__ in r.getMessage() for r in caplog.records)
    _assert_no_sensitive_data(caplog)


@pytest.mark.parametrize(
    ("status", "headers"),
    [(500, None), (403, {"Retry-After": "5"}), (429, {"x-ratelimit-remaining": "0"})],
)
async def test_other_failures_log_status_without_data(
    caplog: pytest.LogCaptureFixture, status, headers
):
    caplog.set_level(logging.DEBUG)
    await _raises(_list, _respond(status, {"message": USERNAME}, headers))
    assert any(str(status) in r.getMessage() for r in caplog.records)
    _assert_no_sensitive_data(caplog)


async def test_successful_listing_logs_no_user_repo_url_or_token_at_debug(
    caplog: pytest.LogCaptureFixture,
):
    # CA-API-39: production wiring, real client over MockTransport, httpx and
    # httpcore loggers at WARNING from code_hosts (plan P-04 of 002)
    caplog.set_level(logging.DEBUG)
    assert logging.getLogger("httpx").level == logging.WARNING
    assert logging.getLogger("httpcore").level == logging.WARNING
    await _list(_respond(200, [_repo()]))
    await _rate(_respond(200, {"resources": {"core": {"remaining": 1}}}))
    _assert_no_sensitive_data(caplog)


async def test_logger_of_the_module_is_the_github_one():
    assert github.logger.name == "app.integrations.github"


# =========================================================================
# T-BE-02.03: get_languages, get_tree, get_file
# spec 003 §6.3, §7.2, §10, §14; plan P-02, P-13, P-16; CA-API-38, CA-F1-01-05,
# CA-API-39
# =========================================================================

FULL_NAME = "laura-dev/portfolio"
BRANCH = "main"
FILE_PATH = "backend/pyproject.toml"
RAW_ACCEPT = "application/vnd.github.raw+json"


async def _languages(handler, full_name: str = FULL_NAME):
    async with _client(handler) as client:
        return await HttpGitHubReader(client).get_languages(full_name)


async def _tree(handler, full_name: str = FULL_NAME, branch: str = BRANCH):
    async with _client(handler) as client:
        return await HttpGitHubReader(client).get_tree(full_name, branch)


async def _file(
    handler,
    full_name: str = FULL_NAME,
    branch: str = BRANCH,
    path: str = FILE_PATH,
):
    async with _client(handler) as client:
        return await HttpGitHubReader(client).get_file(full_name, branch, path)


def _capture(response: httpx.Response):
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return response

    return captured, handler


def _tree_body(entries=None, truncated=False) -> dict:
    return {
        "sha": "abc",
        "tree": [] if entries is None else entries,
        "truncated": truncated,
    }


def _file_response(content: bytes = b"hello") -> httpx.Response:
    return httpx.Response(200, content=content)


def _ok_for(call) -> httpx.Response:
    """A valid 200 answer for each of the three new methods."""
    if call is _languages:
        return httpx.Response(200, json={"Python": 10})
    if call is _tree:
        return httpx.Response(200, json=_tree_body())
    return _file_response()


REPO_CALLS = [
    pytest.param(_languages, id="languages"),
    pytest.param(_tree, id="tree"),
    pytest.param(_file, id="file"),
]


# --- request shape -------------------------------------------------------


async def test_get_languages_request_url_headers_and_timeout():
    # CA-API-38, plan P-13, P-16
    captured, handler = _capture(httpx.Response(200, json={"Python": 1}))

    await _languages(handler, "laura-dev/portfolio")

    (request,) = captured
    assert request.method == "GET"
    assert request.url.scheme == "https"
    assert request.url.host == "api.github.com"
    assert request.url.path == "/repos/laura-dev/portfolio/languages"
    assert request.url.query == b""
    assert request.headers["Authorization"] == f"Bearer {TOKEN}"
    assert request.headers["Accept"] == "application/vnd.github+json"
    assert request.headers["X-GitHub-Api-Version"] == "2022-11-28"
    assert request.headers["User-Agent"] == "nexotech-backend"
    assert request.extensions["timeout"] == {
        "connect": 10,
        "read": 10,
        "write": 10,
        "pool": 10,
    }


async def test_get_tree_request_url_params_headers_and_timeout():
    # CA-API-38, plan P-13, P-16
    captured, handler = _capture(httpx.Response(200, json=_tree_body()))

    await _tree(handler, "laura-dev/portfolio", "main")

    (request,) = captured
    assert request.method == "GET"
    assert request.url.host == "api.github.com"
    assert request.url.path == "/repos/laura-dev/portfolio/git/trees/main"
    assert dict(request.url.params) == {"recursive": "1"}
    assert request.headers["Authorization"] == f"Bearer {TOKEN}"
    assert request.headers["Accept"] == "application/vnd.github+json"
    assert request.headers["X-GitHub-Api-Version"] == "2022-11-28"
    assert request.headers["User-Agent"] == "nexotech-backend"
    assert request.extensions["timeout"]["read"] == 10


async def test_get_file_request_url_params_raw_accept_and_timeout():
    # CA-API-38, plan P-13, P-16: raw media type, ref as query parameter
    captured, handler = _capture(_file_response())

    await _file(handler, "laura-dev/portfolio", "main", "backend/pyproject.toml")

    (request,) = captured
    assert request.method == "GET"
    assert request.url.host == "api.github.com"
    assert (
        request.url.path == "/repos/laura-dev/portfolio/contents/backend/pyproject.toml"
    )
    assert dict(request.url.params) == {"ref": "main"}
    assert request.headers["Accept"] == RAW_ACCEPT
    assert request.headers["Authorization"] == f"Bearer {TOKEN}"
    assert request.headers["X-GitHub-Api-Version"] == "2022-11-28"
    assert request.headers["User-Agent"] == "nexotech-backend"
    assert request.extensions["timeout"]["read"] == 10


async def test_get_file_root_file_path_has_no_extra_slash():
    captured, handler = _capture(_file_response())
    await _file(handler, path="Dockerfile")
    assert captured[0].url.path == f"/repos/{FULL_NAME}/contents/Dockerfile"


@pytest.mark.parametrize("call", [_languages, _tree, _file])
async def test_repo_name_segments_are_percent_encoded(call):
    # spec 003 §14, plan P-13: owner and repo are quoted one by one
    captured, handler = _capture(_ok_for(call))

    await call(handler, "ow ner/re#po?x%")

    request = captured[0]
    assert request.url.host == "api.github.com"
    assert request.url.raw_path.startswith(b"/repos/ow%20ner/re%23po%3Fx%25/")


async def _assert_no_request(call_with_handler) -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={})

    with pytest.raises(GitHubReadError) as info:
        await call_with_handler(handler)
    assert info.value.kind is KIND.REPOSITORY
    assert requests == []


@pytest.mark.parametrize("call", [_languages, _tree, _file])
@pytest.mark.parametrize(
    "full_name", ["..", ".", "", "../x", "x/..", "../orgs/x/y", "a/b/c", "x/", "/x"]
)
async def test_unsafe_repo_name_is_refused_without_a_request(call, full_name):
    # spec 003 §14: httpx collapses "." and ".." and would send the token elsewhere
    await _assert_no_request(lambda handler: call(handler, full_name))


@pytest.mark.parametrize("path", ["../a", "a/../b", "./a", "", "a//b", "..", "a/."])
async def test_unsafe_file_path_is_refused_without_a_request(path):
    await _assert_no_request(lambda handler: _file(handler, path=path))


@pytest.mark.parametrize("branch", ["..", ".", ""])
async def test_unsafe_tree_branch_is_refused_without_a_request(branch):
    await _assert_no_request(lambda handler: _tree(handler, branch=branch))


async def test_get_tree_branch_with_slash_is_one_encoded_segment():
    # checklist: branch with "/"; quote(branch, safe="")
    captured, handler = _capture(httpx.Response(200, json=_tree_body()))

    await _tree(handler, branch="feature/x y#1%")

    request = captured[0]
    assert request.url.raw_path.startswith(
        f"/repos/{FULL_NAME}/git/trees/feature%2Fx%20y%231%25?".encode()
    )
    assert dict(request.url.params) == {"recursive": "1"}


async def test_get_file_branch_with_slash_goes_unmodified_in_ref_param():
    # checklist: the branch is a query parameter here, httpx encodes it
    captured, handler = _capture(_file_response())

    await _file(handler, branch="feature/x y#1&z=2")

    request = captured[0]
    assert request.url.path == f"/repos/{FULL_NAME}/contents/{FILE_PATH}"
    assert dict(request.url.params) == {"ref": "feature/x y#1&z=2"}


@pytest.mark.parametrize(
    ("path", "raw_path"),
    [
        ("docs/my file.md", b"docs/my%20file.md"),
        ("a/b#c.md", b"a/b%23c.md"),
        ("a/100%.md", b"a/100%25.md"),
        ("a/b?c.md", b"a/b%3Fc.md"),
        ("café/ñandú.txt", b"caf%C3%A9/%C3%B1and%C3%BA.txt"),
        ("日本/語.md", b"%E6%97%A5%E6%9C%AC/%E8%AA%9E.md"),
        (".github/workflows/ci.yml", b".github/workflows/ci.yml"),
    ],
)
async def test_get_file_path_is_encoded_by_segments(path, raw_path):
    # spec 003 §7.4: the slash stays, each segment is quoted
    captured, handler = _capture(_file_response())

    await _file(handler, path=path)

    request = captured[0]
    prefix = f"/repos/{FULL_NAME}/contents/".encode()
    assert request.url.raw_path.split(b"?")[0] == prefix + raw_path
    assert dict(request.url.params) == {"ref": BRANCH}


async def test_get_file_path_cannot_inject_a_query_or_fragment():
    captured, handler = _capture(_file_response())

    await _file(handler, path="x?ref=evil#frag")

    request = captured[0]
    assert dict(request.url.params) == {"ref": BRANCH}
    assert request.url.fragment == ""


async def test_token_is_sent_per_request_and_not_set_on_client_for_new_methods():
    # precedent verify_user
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers["Authorization"])
        return httpx.Response(200, json={})

    async with _client(handler) as client:
        reader = HttpGitHubReader(client)
        await reader.get_languages(FULL_NAME)
        assert "authorization" not in client.headers
    assert seen == [f"Bearer {TOKEN}"]


# --- languages mapping ---------------------------------------------------


async def test_get_languages_converts_bytes_to_percent():
    # CA-F1-01-05, spec 003 §7.2, plan P-02
    result = await _languages(_respond(200, {"Python": 750, "Shell": 250}))
    assert result == {"Python": pytest.approx(75.0), "Shell": pytest.approx(25.0)}


async def test_get_languages_percentages_add_up_to_100():
    # spec 003 §7.2: with a reasonable rounding the shares still sum to 100
    body = {"Python": 1, "TypeScript": 1, "Go": 1}
    result = await _languages(_respond(200, body))
    assert sum(result.values()) == pytest.approx(100, abs=0.5)
    for share in result.values():
        assert share == pytest.approx(100 / 3, abs=0.5)


async def test_get_languages_keeps_language_names_exactly():
    result = await _languages(_respond(200, {"C#": 1, "C++": 1, "Jupyter Notebook": 2}))
    assert set(result) == {"C#", "C++", "Jupyter Notebook"}
    assert result["Jupyter Notebook"] == pytest.approx(50.0)


async def test_get_languages_single_language_is_100():
    assert await _languages(_respond(200, {"Python": 123})) == {
        "Python": pytest.approx(100.0)
    }


async def test_get_languages_empty_object_returns_empty_dict():
    # CA-API-38: repo with no languages
    assert await _languages(_respond(200, {})) == {}


async def test_get_languages_zero_bytes_entry_is_a_valid_zero_share():
    # checklist: falsy 0 is a valid byte count, not "missing"
    result = await _languages(_respond(200, {"Python": 100, "Empty": 0}))
    assert result["Python"] == pytest.approx(100.0)
    assert result["Empty"] == 0


async def test_get_languages_all_zero_bytes_does_not_divide_by_zero():
    assert await _languages(_respond(200, {"Python": 0})) == {"Python": 0.0}


@pytest.mark.parametrize(
    "body",
    [
        {"Python": "100"},
        {"Python": 12.5},
        {"Python": 1.0},
        {"Python": -1},
        {"Python": None},
        {"Python": True},
        {"Python": False},
        {"Python": []},
        {"Python": {}},
        {"Python": 5, "Shell": "x"},
        {"Python": 5, "Shell": -5},
    ],
    ids=str,
)
async def test_get_languages_wrong_value_types_are_unexpected(body):
    # checklist: non-integer or negative values (bool is not a byte count)
    error = await _raises(_languages, _respond(200, body))
    assert error.kind is KIND.UNEXPECTED
    assert error.status_code == 200


@pytest.mark.parametrize("body", [None, [], ["Python"], "text", 0, 5])
async def test_get_languages_non_object_json_is_unexpected(body):
    # checklist: JSON of another type (0, [] are falsy but not an object)
    error = await _raises(_languages, _respond(200, body))
    assert error.kind is KIND.UNEXPECTED
    assert error.status_code == 200


@pytest.mark.parametrize("content", [b"", b"not json", b"<html>", b"\xff\xfe"])
async def test_get_languages_unparseable_body_is_unexpected(content):
    error = await _raises(_languages, lambda r: httpx.Response(200, content=content))
    assert error.kind is KIND.UNEXPECTED
    assert error.status_code == 200


# --- tree mapping --------------------------------------------------------


async def test_get_tree_maps_entries_to_tree_entry():
    # CA-F1-01-05, spec 003 §7.2, plan P-02
    entries = [
        {"path": "README.md", "type": "blob", "size": 120, "sha": "a", "mode": "1"},
        {"path": "backend", "type": "tree", "sha": "b", "mode": "040000"},
        {"path": "backend/pyproject.toml", "type": "blob", "size": 2048, "sha": "c"},
        {"path": ".github/workflows/ci.yml", "type": "blob", "size": 0, "sha": "d"},
    ]

    result = await _tree(_respond(200, _tree_body(entries)))

    assert result == [
        TreeEntry(path="README.md", is_file=True, size_bytes=120),
        TreeEntry(path="backend", is_file=False, size_bytes=None),
        TreeEntry(path="backend/pyproject.toml", is_file=True, size_bytes=2048),
        TreeEntry(path=".github/workflows/ci.yml", is_file=True, size_bytes=0),
    ]


async def test_get_tree_zero_size_file_keeps_zero_not_none():
    # checklist: falsy 0
    (entry,) = await _tree(
        _respond(200, _tree_body([{"path": "empty.txt", "type": "blob", "size": 0}]))
    )
    assert entry.size_bytes == 0
    assert entry.is_file is True


async def test_get_tree_folder_size_is_none_even_if_github_sends_one():
    # spec 003 §7.2: folders have no size
    (entry,) = await _tree(
        _respond(200, _tree_body([{"path": "src", "type": "tree", "size": 99}]))
    )
    assert entry.is_file is False
    assert entry.size_bytes is None


@pytest.mark.parametrize("kind", ["commit", "symlink", "weird", "", "BLOB", "Blob"])
async def test_get_tree_unknown_entry_type_is_not_a_file(kind):
    # a submodule is type "commit": is_file only when type == "blob"
    (entry,) = await _tree(
        _respond(200, _tree_body([{"path": "vendor/lib", "type": kind}]))
    )
    assert entry.is_file is False
    assert entry.path == "vendor/lib"
    assert entry.size_bytes is None


async def test_get_tree_keeps_order_of_the_response():
    entries = [{"path": p, "type": "blob", "size": 1} for p in ("z", "a", "m")]
    result = await _tree(_respond(200, _tree_body(entries)))
    assert [e.path for e in result] == ["z", "a", "m"]


async def test_get_tree_keeps_non_ascii_and_spaced_paths_as_they_come():
    entries = [
        {"path": "docs/mi archivo.md", "type": "blob", "size": 1},
        {"path": "café/日本.txt", "type": "blob", "size": 1},
    ]
    result = await _tree(_respond(200, _tree_body(entries)))
    assert [e.path for e in result] == ["docs/mi archivo.md", "café/日本.txt"]


async def test_get_tree_empty_tree_returns_empty_list():
    assert await _tree(_respond(200, _tree_body([]))) == []


async def test_get_tree_truncated_true_uses_what_arrives():
    # CA-F1-01-05, spec 003 §6.3: "Un árbol truncado se usa tal como llega"
    entries = [{"path": "a.py", "type": "blob", "size": 5}]

    result = await _tree(_respond(200, _tree_body(entries, truncated=True)))

    assert result == [TreeEntry(path="a.py", is_file=True, size_bytes=5)]


async def test_get_tree_without_truncated_key_is_accepted():
    body = {"tree": [{"path": "a.py", "type": "blob", "size": 5}]}
    assert len(await _tree(_respond(200, body))) == 1


@pytest.mark.parametrize(
    "body",
    [
        None,
        [],
        {},
        "text",
        0,
        {"tree": None},
        {"tree": {}},
        {"tree": "x"},
        {"tree": 0},
        {"sha": "abc"},
        ["tree"],
    ],
    ids=str,
)
async def test_get_tree_unexpected_top_level_json_is_unexpected(body):
    # checklist: falsy / wrong-typed JSON; "tree" must be a list
    error = await _raises(_tree, _respond(200, body))
    assert error.kind is KIND.UNEXPECTED
    assert error.status_code == 200


@pytest.mark.parametrize(
    "entry",
    [
        None,
        "README.md",
        [],
        0,
        {},
        {"type": "blob", "size": 1},
        {"path": None, "type": "blob", "size": 1},
        {"path": 5, "type": "blob", "size": 1},
        {"path": "", "type": "blob", "size": 1},
        {"path": "a", "size": 1},
        {"path": "a", "type": None, "size": 1},
        {"path": "a", "type": 5, "size": 1},
        {"path": "a", "type": "blob", "size": "10"},
        {"path": "a", "type": "blob", "size": 1.5},
        {"path": "a", "type": "blob", "size": -1},
        {"path": "a", "type": "blob", "size": True},
        {"path": "a", "type": "blob", "size": None},
        {"path": "a", "type": "blob", "size": []},
    ],
    ids=str,
)
async def test_get_tree_malformed_entry_is_unexpected(entry):
    # checklist: JSON with odd types; never a bare KeyError/TypeError
    good = {"path": "ok.py", "type": "blob", "size": 1}
    error = await _raises(_tree, _respond(200, _tree_body([good, entry])))
    assert error.kind is KIND.UNEXPECTED
    assert error.status_code == 200


@pytest.mark.parametrize("content", [b"", b"not json", b"<html>", b"\xff\xfe"])
async def test_get_tree_unparseable_body_is_unexpected(content):
    error = await _raises(_tree, lambda r: httpx.Response(200, content=content))
    assert error.kind is KIND.UNEXPECTED
    assert error.status_code == 200


# --- file mapping --------------------------------------------------------


async def test_get_file_returns_decoded_text():
    # spec 003 §7.2
    assert await _file(lambda r: _file_response(b"flask==3.0\nrequests\n")) == (
        "flask==3.0\nrequests\n"
    )


async def test_get_file_decodes_utf8_non_ascii():
    text = "# café ñandú 日本語 \U0001f600\n"
    assert await _file(lambda r: _file_response(text.encode())) == text


async def test_get_file_empty_body_is_empty_string_not_none():
    # checklist: empty body (falsy) is an empty file, not "uninterpretable"
    assert await _file(lambda r: _file_response(b"")) == ""


async def test_get_file_returns_text_even_if_it_is_not_json():
    # the raw media type is not JSON: the body must not be parsed as such
    assert await _file(lambda r: _file_response(b"{not json")) == "{not json"


async def test_get_file_returns_json_looking_text_untouched():
    body = b'{"dependencies": {"react": "^18"}}'
    assert await _file(lambda r: _file_response(body)) == body.decode()


async def test_get_file_keeps_bom_as_u_feff_decoding_with_utf8_not_utf8_sig():
    # review of T-BE-01.04: utf-8, not utf-8-sig; the analysers deal with it
    result = await _file(lambda r: _file_response(b"\xef\xbb\xbfflask\n"))
    assert result == "\ufeffflask\n"


@pytest.mark.parametrize(
    "content",
    [b"\xff\xfe\x00\x01", b"abc\x80def", b"\xc3", b"\xed\xa0\x80", b"\x00\xff"],
    ids=repr,
)
async def test_get_file_non_utf8_bytes_return_none_not_an_error(content):
    # review of T-BE-01.04, spec 003 §6.3: "no se puede interpretar" is skipped
    assert await _file(lambda r: _file_response(content)) is None


async def test_get_file_utf16_encoded_text_is_none():
    assert await _file(lambda r: _file_response("hola".encode("utf-16"))) is None


async def test_get_file_ignores_declared_charset_and_decodes_as_utf8():
    # a latin-1 charset header must not make invalid UTF-8 "readable"
    response = httpx.Response(
        200,
        content="café".encode("latin-1"),
        headers={"content-type": "text/plain; charset=latin-1"},
    )
    assert await _file(lambda r: response) is None


async def test_get_file_utf8_text_with_wrong_declared_charset_still_decodes():
    response = httpx.Response(
        200,
        content="café".encode(),
        headers={"content-type": "text/plain; charset=latin-1"},
    )
    assert await _file(lambda r: response) == "café"


# --- failure classes (table per endpoint) --------------------------------

REPOSITORY_FAILURES = [
    pytest.param(404, None, id="404"),
    pytest.param(409, None, id="409"),
    pytest.param(301, {"Location": "https://api.github.com/x"}, id="301"),
    pytest.param(302, {"Location": "https://api.github.com/x"}, id="302"),
    pytest.param(307, {"Location": "https://api.github.com/x"}, id="307"),
    pytest.param(308, {"Location": "https://api.github.com/x"}, id="308"),
    pytest.param(301, None, id="301-no-location"),
    pytest.param(304, None, id="304"),
]

# The 3xx of the 02.02 table are UNEXPECTED for the listing, REPOSITORY here.
OTHER_FAILURES = [
    pytest.param(status, headers, kind, id=f"{status}-{kind.value}")
    for status, headers, kind in (
        (401, None, KIND.TOKEN_REJECTED),
        (403, {"x-ratelimit-remaining": "0"}, KIND.RATE_LIMITED),
        (429, {"x-ratelimit-remaining": "0"}, KIND.RATE_LIMITED),
        (403, {"Retry-After": "60"}, KIND.RATE_LIMITED),
        (429, {"Retry-After": "60"}, KIND.RATE_LIMITED),
        (500, None, KIND.TRANSIENT),
        (502, None, KIND.TRANSIENT),
        (503, None, KIND.TRANSIENT),
        (403, None, KIND.UNEXPECTED),
        (403, {"x-ratelimit-remaining": "7"}, KIND.UNEXPECTED),
        (429, None, KIND.UNEXPECTED),
        (400, None, KIND.UNEXPECTED),
        (410, None, KIND.UNEXPECTED),
        (422, None, KIND.UNEXPECTED),
    )
]


@pytest.mark.parametrize("call", REPO_CALLS)
@pytest.mark.parametrize(("status", "headers"), REPOSITORY_FAILURES)
async def test_repo_or_file_class_404_409_and_redirects_map_to_repository(
    call, status, headers
):
    # CA-API-38, spec 003 §6.3 "Del repo o del archivo"
    error = await _raises(call, _respond(status, {"message": "x"}, headers))
    assert error.kind is KIND.REPOSITORY
    assert error.status_code == status


@pytest.mark.parametrize("call", REPO_CALLS)
@pytest.mark.parametrize(("status", "headers", "kind"), OTHER_FAILURES)
async def test_other_error_statuses_keep_the_02_02_classes(call, status, headers, kind):
    # spec 003 §6.3, plan P-01
    error = await _raises(call, _respond(status, {"message": "x"}, headers))
    assert error.kind is kind
    assert error.status_code == status


@pytest.mark.parametrize("call", REPO_CALLS)
async def test_repository_class_with_non_json_error_body(call):
    # checklist: an empty or HTML body on a 404 must not break the mapping
    error = await _raises(call, lambda r: httpx.Response(404, content=b"<html>"))
    assert error.kind is KIND.REPOSITORY


@pytest.mark.parametrize("call", REPO_CALLS)
@pytest.mark.parametrize(
    "exc",
    [
        httpx.ConnectTimeout("t"),
        httpx.ReadTimeout("t"),
        httpx.PoolTimeout("t"),
        httpx.ConnectError("c"),
        httpx.ReadError("r"),
        httpx.RemoteProtocolError("p"),
    ],
    ids=lambda e: type(e).__name__,
)
async def test_new_methods_network_errors_and_timeouts_map_to_transient(call, exc):
    # spec 003 §6.3
    error = await _raises(call, _raiser(exc))
    assert error.kind is KIND.TRANSIENT


@pytest.mark.parametrize("call", REPO_CALLS)
@pytest.mark.parametrize(
    "exc",
    [
        httpx.DecodingError("bad gzip"),
        httpx.InvalidURL("bad url"),
        httpx.UnsupportedProtocol("proto"),
        httpx.TooManyRedirects("m"),
        ValueError("odd"),
    ],
    ids=lambda e: type(e).__name__,
)
async def test_new_methods_non_transport_errors_map_to_unexpected(call, exc):
    # checklist: exceptions outside httpx.TransportError / HTTPError
    error = await _raises(call, _raiser(exc))
    assert error.kind is KIND.UNEXPECTED


@pytest.mark.parametrize("call", REPO_CALLS)
@pytest.mark.parametrize("value", [None, "", "   ", "\t\n", "tökén"])
async def test_new_methods_missing_or_unusable_token_raises_without_request(
    monkeypatch: pytest.MonkeyPatch, call, value
):
    # same decision as 02.02: token_rejected, no request
    if value is None:
        monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    else:
        monkeypatch.setenv("GITHUB_TOKEN", value)
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return _ok_for(call)

    error = await _raises(call, handler)

    assert error.kind is KIND.TOKEN_REJECTED
    assert requests == []


@pytest.mark.parametrize("call", REPO_CALLS)
async def test_new_methods_never_follow_redirects_with_the_token(call):
    # 3xx is "repository": the second hop must not be requested
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.host)
        return httpx.Response(302, headers={"Location": "https://evil.example/x"})

    error = await _raises(call, handler)

    assert error.kind is KIND.REPOSITORY
    assert seen == ["api.github.com"]


# --- last_rate_limit_remaining -------------------------------------------


@pytest.mark.parametrize("call", REPO_CALLS)
async def test_new_methods_update_last_rate_limit_remaining(call):
    # spec 003 §6.5, CA-F1-01-08
    response = _ok_for(call)
    response.headers["x-ratelimit-remaining"] = "123"
    async with _client(lambda r: response) as client:
        reader = HttpGitHubReader(client)
        assert reader.last_rate_limit_remaining is None
        await _call_on(reader, call)
        assert reader.last_rate_limit_remaining == 123


@pytest.mark.parametrize("call", REPO_CALLS)
@pytest.mark.parametrize("status", [404, 409, 302, 403, 500])
async def test_new_methods_update_last_rate_limit_remaining_on_failures(call, status):
    headers = {"x-ratelimit-remaining": "0"}
    async with _client(_respond(status, {}, headers)) as client:
        reader = HttpGitHubReader(client)
        with pytest.raises(GitHubReadError):
            await _call_on(reader, call)
        assert reader.last_rate_limit_remaining == 0


async def _call_on(reader: HttpGitHubReader, call):
    if call is _languages:
        return await reader.get_languages(FULL_NAME)
    if call is _tree:
        return await reader.get_tree(FULL_NAME, BRANCH)
    return await reader.get_file(FULL_NAME, BRANCH, FILE_PATH)


# --- logs ----------------------------------------------------------------

SECRET_FULL_NAME = "secret-owner/secret-repo-name"
SECRET_BRANCH = "secret-branch/feature"
SECRET_PATH = "secret-dir/secret-file.txt"
SECRET_CONTENT = "secret-file-content-line"


def _assert_no_repo_data(caplog: pytest.LogCaptureFixture) -> None:
    for secret in (
        "secret-owner",
        "secret-repo-name",
        "secret-branch",
        "secret-dir",
        "secret-file",
        SECRET_CONTENT,
        TOKEN,
        "api.github.com",
        "github.com/",
        "/repos/",
    ):
        assert secret not in caplog.text


async def _call_secret(call, handler):
    if call is _languages:
        return await call(handler, SECRET_FULL_NAME)
    if call is _tree:
        return await call(handler, SECRET_FULL_NAME, SECRET_BRANCH)
    return await call(handler, SECRET_FULL_NAME, SECRET_BRANCH, SECRET_PATH)


@pytest.mark.parametrize("call", REPO_CALLS)
async def test_successful_calls_log_no_repo_branch_path_url_or_content_at_debug(
    caplog: pytest.LogCaptureFixture, call
):
    # CA-API-39, spec 003 §14: production wiring (real client, MockTransport)
    caplog.set_level(logging.DEBUG)
    if call is _file:
        response = _file_response(SECRET_CONTENT.encode())
    elif call is _tree:
        response = httpx.Response(
            200, json=_tree_body([{"path": SECRET_PATH, "type": "blob", "size": 1}])
        )
    else:
        response = httpx.Response(200, json={"Secret-Lang": 5})

    await _call_secret(call, lambda r: response)

    _assert_no_repo_data(caplog)
    assert "Secret-Lang" not in caplog.text


@pytest.mark.parametrize("call", REPO_CALLS)
@pytest.mark.parametrize(
    ("status", "headers"),
    [
        (404, None),
        (409, None),
        (302, {"Location": "https://api.github.com/repos/secret-owner/x"}),
        (401, None),
        (403, {"Retry-After": "5"}),
        (500, None),
        (422, None),
    ],
)
async def test_failures_log_without_repo_branch_path_or_body(
    caplog: pytest.LogCaptureFixture, call, status, headers
):
    caplog.set_level(logging.DEBUG)
    body = {"message": f"{SECRET_FULL_NAME} {SECRET_BRANCH} {SECRET_PATH}"}

    await _raises(lambda h: _call_secret(call, h), _respond(status, body, headers))

    _assert_no_repo_data(caplog)


@pytest.mark.parametrize("call", REPO_CALLS)
@pytest.mark.parametrize(
    "exc",
    [
        httpx.ConnectError(
            f"cannot reach https://api.github.com/repos/{SECRET_FULL_NAME}"
        ),
        httpx.ReadTimeout(f"timeout {SECRET_PATH}"),
        httpx.DecodingError(f"decoding {SECRET_FULL_NAME}"),
        httpx.InvalidURL(f"invalid {SECRET_BRANCH} {TOKEN}"),
    ],
    ids=lambda e: type(e).__name__,
)
async def test_exceptions_in_new_methods_log_only_the_class_name(
    caplog: pytest.LogCaptureFixture, call, exc
):
    caplog.set_level(logging.DEBUG)

    await _raises(lambda h: _call_secret(call, h), _raiser(exc))

    assert any(type(exc).__name__ in r.getMessage() for r in caplog.records)
    _assert_no_repo_data(caplog)


async def test_uninterpretable_file_logs_no_path_repo_or_bytes(
    caplog: pytest.LogCaptureFixture,
):
    caplog.set_level(logging.DEBUG)
    content = SECRET_CONTENT.encode() + b"\xff"

    result = await _call_secret(_file, lambda r: _file_response(content))

    assert result is None
    _assert_no_repo_data(caplog)


@pytest.mark.parametrize(
    "call_and_body",
    [
        (_languages, {"Secret-Lang": "x"}),
        (_tree, {"tree": [{"path": SECRET_PATH, "type": "blob", "size": "x"}]}),
        (_tree, {"tree": [{"path": SECRET_PATH}]}),
    ],
    ids=["languages", "tree-size", "tree-type"],
)
async def test_malformed_200_logs_http_code_without_body_or_repo(
    caplog: pytest.LogCaptureFixture, call_and_body
):
    call, body = call_and_body
    caplog.set_level(logging.DEBUG)

    error = await _raises(lambda h: _call_secret(call, h), _respond(200, body))

    assert error.kind is KIND.UNEXPECTED
    assert any(
        "200" in r.getMessage() for r in caplog.records if r.levelno == logging.ERROR
    )
    _assert_no_repo_data(caplog)
    assert "Secret-Lang" not in caplog.text


# === T-BE-02.04: pinned repositories (GraphQL) ============================
# CA-API-38 (GraphQL), CA-F1-01-11; plan P-11, P-16; spec 003 §7.1, §10.

GRAPHQL_URL = "https://api.github.com/graphql"
PINNED_FIELDS = (
    "nameWithOwner",
    "url",
    "isFork",
    "isArchived",
    "pushedAt",
    "owner",
    "login",
    "defaultBranchRef",
    "name",
)


def _node(**overrides) -> dict:
    node = {
        "nameWithOwner": f"{USERNAME}/{REPO_NAME}",
        "url": f"https://github.com/{USERNAME}/{REPO_NAME}",
        "isFork": False,
        "isArchived": False,
        "pushedAt": "2025-03-04T05:06:07Z",
        "owner": {"login": USERNAME},
        "defaultBranchRef": {"name": "main"},
    }
    node.update(overrides)
    return node


def _pinned_body(nodes) -> dict:
    return {"data": {"user": {"pinnedItems": {"nodes": nodes}}}}


async def _pinned(handler, username: str = USERNAME):
    async with _client(handler) as client:
        return await HttpGitHubReader(client).list_pinned_repositories(username)


def _node_info(**overrides) -> RepositoryInfo:
    values = {
        "full_name": f"{USERNAME}/{REPO_NAME}",
        "url": f"https://github.com/{USERNAME}/{REPO_NAME}",
        "default_branch": "main",
        "last_activity_at": datetime(2025, 3, 4, 5, 6, 7, tzinfo=UTC),
        "is_fork": False,
        "is_archived": False,
        "owner": USERNAME,
    }
    values.update(overrides)
    return RepositoryInfo(**values)


async def test_list_pinned_repositories_request_is_a_graphql_post_with_token_and_timeout():
    # CA-API-38 (GraphQL), plan P-11, P-16
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json=_pinned_body([]))

    await _pinned(handler, "laura-dev")

    assert len(captured) == 1
    request = captured[0]
    assert request.method == "POST"
    assert str(request.url) == GRAPHQL_URL
    assert request.headers["Authorization"] == f"Bearer {TOKEN}"
    assert request.headers["Accept"] == "application/vnd.github+json"
    assert request.headers["X-GitHub-Api-Version"] == "2022-11-28"
    assert request.headers["User-Agent"] == "nexotech-backend"
    assert request.headers["Content-Type"].startswith("application/json")
    assert request.extensions["timeout"] == {
        "connect": 10,
        "read": 10,
        "write": 10,
        "pool": 10,
    }


async def test_list_pinned_repositories_sends_the_p11_query_with_login_as_variable():
    # plan P-11: the query of the plan, the user only as a variable
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json=_pinned_body([]))

    await _pinned(handler, "laura-dev")

    body = json.loads(captured[0].content)
    assert set(body) == {"query", "variables"}
    assert body["variables"] == {"login": "laura-dev"}
    query = body["query"]
    assert "laura-dev" not in query
    squashed = "".join(query.split())
    assert "user(login:$login)" in squashed
    assert "pinnedItems(first:6,types:REPOSITORY)" in squashed
    assert "...onRepository" in squashed
    for field in PINNED_FIELDS:
        assert field in query
    assert "owner{login}" in squashed
    assert "defaultBranchRef{name}" in squashed
    assert "$login:String!" in squashed


@pytest.mark.parametrize(
    "username",
    [
        'x") { id } } #',
        "../orgs/x?y#z",
        "a\"b\\c'd",
        "línea\nnueva",
        "${login}{{x}}",
        "",
    ],
)
async def test_list_pinned_repositories_user_is_never_interpolated_in_the_query(
    username,
):
    # spec 003 §14: no GraphQL injection through the username
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json=_pinned_body([]))

    await _pinned(handler, username)

    request = captured[0]
    assert str(request.url) == GRAPHQL_URL
    body = json.loads(request.content)
    assert body["variables"] == {"login": username}
    if username:
        assert username not in body["query"]


async def test_list_pinned_repositories_token_is_per_request_and_stripped(
    monkeypatch: pytest.MonkeyPatch,
):
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers["Authorization"])
        return httpx.Response(200, json=_pinned_body([]))

    async with _client(handler) as client:
        reader = HttpGitHubReader(client)
        monkeypatch.setenv("GITHUB_TOKEN", "first\n")
        await reader.list_pinned_repositories("a")
        monkeypatch.setenv("GITHUB_TOKEN", " second ")
        await reader.list_pinned_repositories("a")
        assert "authorization" not in client.headers

    assert seen == ["Bearer first", "Bearer second"]


async def test_list_pinned_repositories_maps_nodes_to_repository_info():
    # CA-API-38 (GraphQL), spec 003 §7.1, §7.4
    nodes = [
        _node(),
        _node(
            nameWithOwner="other/forked",
            url="https://github.com/other/forked",
            defaultBranchRef={"name": "dev"},
            pushedAt="2024-01-02T03:04:05+02:00",
            isFork=True,
            isArchived=True,
            owner={"login": "other"},
        ),
    ]

    result = await _pinned(_respond(200, _pinned_body(nodes)))

    assert result == [
        _node_info(),
        _node_info(
            full_name="other/forked",
            url="https://github.com/other/forked",
            default_branch="dev",
            last_activity_at=datetime(2024, 1, 2, 1, 4, 5, tzinfo=UTC),
            is_fork=True,
            is_archived=True,
            owner="other",
        ),
    ]
    assert result[0].last_activity_at.utcoffset().total_seconds() == 0


async def test_list_pinned_repositories_url_is_the_web_url():
    # spec 003 §7.4
    (info,) = await _pinned(_respond(200, _pinned_body([_node()])))
    assert info.url.startswith("https://github.com/")
    assert "api.github.com" not in info.url


async def test_list_pinned_repositories_keeps_order_and_does_not_filter_by_owner():
    # plan P-11: the owner filter belongs to select_repositories
    nodes = [_node(nameWithOwner=f"x/r{i}", owner={"login": "x"}) for i in (3, 1, 2)]
    result = await _pinned(_respond(200, _pinned_body(nodes)))
    assert [r.full_name for r in result] == ["x/r3", "x/r1", "x/r2"]


async def test_list_pinned_repositories_empty_nodes_returns_empty_list():
    assert await _pinned(_respond(200, _pinned_body([]))) == []


async def test_list_pinned_repositories_ignores_empty_object_nodes():
    # a pinned gist (or anything that is not a repo) arrives as {}
    body = _pinned_body(
        [{}, _node(nameWithOwner="u/a"), {}, _node(nameWithOwner="u/b")]
    )
    result = await _pinned(_respond(200, body))
    assert [r.full_name for r in result] == ["u/a", "u/b"]


async def test_list_pinned_repositories_only_empty_nodes_returns_empty_list():
    assert await _pinned(_respond(200, _pinned_body([{}, {}]))) == []


@pytest.mark.parametrize(
    "overrides",
    [
        {"pushedAt": None},
        {"defaultBranchRef": None},
        {"pushedAt": None, "defaultBranchRef": None},
    ],
)
async def test_list_pinned_repositories_drops_empty_repos_with_null_fields(overrides):
    # review of T-BE-01.01, spec 003 §7.1
    body = _pinned_body([_node(nameWithOwner="u/empty", **overrides), _node()])
    result = await _pinned(_respond(200, body))
    assert [r.full_name for r in result] == [f"{USERNAME}/{REPO_NAME}"]


@pytest.mark.parametrize("missing", ["pushedAt", "defaultBranchRef"])
async def test_list_pinned_repo_node_with_missing_key_is_unexpected(missing):
    # only an explicit null means "empty repo" (as in 02.02)
    node = _node()
    del node[missing]
    error = await _raises(_pinned, _respond(200, _pinned_body([node])))
    assert error.kind is KIND.UNEXPECTED


@pytest.mark.parametrize(
    "overrides",
    [
        {"nameWithOwner": ""},
        {"nameWithOwner": None},
        {"nameWithOwner": 7},
        {"url": ""},
        {"url": None},
        {"isFork": None},
        {"isFork": "false"},
        {"isFork": 0},
        {"isArchived": None},
        {"isArchived": 1},
        {"owner": None},
        {"owner": {}},
        {"owner": {"login": ""}},
        {"owner": {"login": 5}},
        {"owner": "u"},
        {"pushedAt": ""},
        {"pushedAt": "yesterday"},
        {"pushedAt": 1700000000},
        {"pushedAt": 0},
        {"pushedAt": []},
        {"defaultBranchRef": {}},
        {"defaultBranchRef": {"name": None}},
        {"defaultBranchRef": {"name": ""}},
        {"defaultBranchRef": "main"},
        {"defaultBranchRef": []},
    ],
    ids=repr,
)
async def test_list_pinned_malformed_node_is_unexpected(overrides):
    error = await _raises(_pinned, _respond(200, _pinned_body([_node(**overrides)])))
    assert error.kind is KIND.UNEXPECTED
    assert error.status_code == 200


@pytest.mark.parametrize(
    "key", ["nameWithOwner", "url", "isFork", "isArchived", "owner"]
)
async def test_list_pinned_node_with_missing_required_key_is_unexpected(key):
    node = _node()
    del node[key]
    error = await _raises(_pinned, _respond(200, _pinned_body([node])))
    assert error.kind is KIND.UNEXPECTED


@pytest.mark.parametrize("node", [None, "repo", 0, False, [], ["x"], 3.5], ids=repr)
async def test_list_pinned_node_that_is_not_an_object_is_unexpected(node):
    # a falsy non-object (0, False, [], null) is malformed, not an empty node
    error = await _raises(_pinned, _respond(200, _pinned_body([node])))
    assert error.kind is KIND.UNEXPECTED


@pytest.mark.parametrize(
    "body",
    [
        {
            "errors": [{"type": "NOT_FOUND", "message": "Could not resolve"}],
            "data": {"user": None},
        },
        {"errors": [{"type": "NOT_FOUND"}], "data": None},
        {"errors": [{"message": "boom"}]},
        {"errors": [{"type": "RATE_LIMITED", "message": "limit"}]},
        {"errors": [{"message": "x"}], "data": _pinned_body([_node()])["data"]},
        {"errors": ["x"], "data": _pinned_body([])["data"]},
        {"errors": "boom", "data": _pinned_body([_node()])["data"]},
        {"errors": {"message": "boom"}, "data": _pinned_body([_node()])["data"]},
    ],
    ids=lambda b: (
        f"errors-{type(b['errors']).__name__}-{'data' if b.get('data') else 'nodata'}"
    ),
)
async def test_list_pinned_200_with_errors_is_unexpected(body):
    # plan P-11: GraphQL answers 200 on failure; `errors` is a failure
    error = await _raises(_pinned, _respond(200, body))
    assert error.kind is KIND.UNEXPECTED
    assert error.status_code == 200


async def test_list_pinned_200_with_empty_errors_list_is_not_a_failure():
    # AMBIGUOUS in plan P-11 ("cualquier error"): an empty list means no errors
    body = {**_pinned_body([_node()]), "errors": []}
    assert await _pinned(_respond(200, body)) == [_node_info()]


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"data": None},
        {"data": {}},
        {"data": []},
        {"data": "x"},
        {"data": {"user": None}},
        {"data": {"user": {}}},
        {"data": {"user": []}},
        {"data": {"user": {"pinnedItems": None}}},
        {"data": {"user": {"pinnedItems": {}}}},
        {"data": {"user": {"pinnedItems": []}}},
        {"data": {"user": {"pinnedItems": {"nodes": None}}}},
        {"data": {"user": {"pinnedItems": {"nodes": {}}}}},
        {"data": {"user": {"pinnedItems": {"nodes": "x"}}}},
        {"data": {"user": {"pinnedItems": {"nodes": 0}}}},
        {"data": {"user": {"pinnedItems": {"nodes": False}}}},
        [],
        [_node()],
        "text",
        None,
        0,
    ],
    ids=repr,
)
async def test_list_pinned_unexpected_response_shape_is_unexpected(body):
    # no `errors`, but not the shape of plan P-11 either
    error = await _raises(_pinned, _respond(200, body))
    assert error.kind is KIND.UNEXPECTED
    assert error.status_code == 200


@pytest.mark.parametrize("content", [b"", b"<html>", b"{", b"\xff\xfe"])
async def test_list_pinned_unparseable_body_is_unexpected(content):
    error = await _raises(_pinned, lambda r: httpx.Response(200, content=content))
    assert error.kind is KIND.UNEXPECTED


# --- failure classes ------------------------------------------------------


@pytest.mark.parametrize(("status", "headers", "kind"), FAILURES)
async def test_list_pinned_error_status_maps_to_failure_class(status, headers, kind):
    # same table as 02.02
    error = await _raises(_pinned, _respond(status, {"message": "x"}, headers))
    assert error.kind is kind
    assert error.status_code == status


async def test_list_pinned_404_is_unexpected_not_an_empty_list():
    # unlike the REST listing, GraphQL has no "unknown user" 404
    error = await _raises(_pinned, _respond(404, {"message": "Not Found"}))
    assert error.kind is KIND.UNEXPECTED
    assert error.status_code == 404


@pytest.mark.parametrize(
    "exc",
    [
        httpx.ConnectTimeout("t"),
        httpx.ReadTimeout("t"),
        httpx.PoolTimeout("t"),
        httpx.WriteTimeout("t"),
        httpx.ConnectError("c"),
        httpx.ReadError("r"),
        httpx.RemoteProtocolError("p"),
    ],
    ids=lambda e: type(e).__name__,
)
async def test_list_pinned_network_errors_and_timeouts_map_to_transient(exc):
    error = await _raises(_pinned, _raiser(exc))
    assert error.kind is KIND.TRANSIENT


@pytest.mark.parametrize(
    "exc",
    [
        httpx.DecodingError("bad gzip"),
        httpx.InvalidURL("bad url"),
        httpx.UnsupportedProtocol("proto"),
        httpx.TooManyRedirects("m"),
        ValueError("odd"),
    ],
    ids=lambda e: type(e).__name__,
)
async def test_list_pinned_non_transport_errors_map_to_unexpected(exc):
    error = await _raises(_pinned, _raiser(exc))
    assert error.kind is KIND.UNEXPECTED


@pytest.mark.parametrize("value", [None, "", "   ", "\t\n", "tökén"])
async def test_list_pinned_missing_or_unusable_token_raises_without_request(
    monkeypatch: pytest.MonkeyPatch, value
):
    if value is None:
        monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    else:
        monkeypatch.setenv("GITHUB_TOKEN", value)
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json=_pinned_body([]))

    error = await _raises(_pinned, handler)

    assert error.kind is KIND.TOKEN_REJECTED
    assert requests == []


async def test_list_pinned_never_follows_redirects_with_the_token():
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.host)
        return httpx.Response(307, headers={"Location": "https://evil.example/x"})

    error = await _raises(_pinned, handler)

    assert error.kind is KIND.UNEXPECTED
    assert seen == ["api.github.com"]


async def test_list_pinned_401_logs_the_rejected_token_error(
    caplog: pytest.LogCaptureFixture,
):
    # as in 002: ERROR "GitHub rejected GITHUB_TOKEN"
    caplog.set_level(logging.DEBUG)
    await _raises(_pinned, _respond(401, {"message": "Bad credentials"}))
    assert any(
        r.levelno == logging.ERROR and "GitHub rejected GITHUB_TOKEN" in r.getMessage()
        for r in caplog.records
    )


# --- last_rate_limit_remaining -------------------------------------------


async def test_list_pinned_does_not_update_last_rate_limit_remaining():
    # spec 003 §6.5: the reserve protects REST `core`; GraphQL has its own bucket
    response = httpx.Response(
        200,
        json=_pinned_body([]),
        headers={"x-ratelimit-remaining": "4321", "x-ratelimit-resource": "graphql"},
    )
    async with _client(lambda r: response) as client:
        reader = HttpGitHubReader(client)
        assert reader.last_rate_limit_remaining is None
        await reader.list_pinned_repositories(USERNAME)
        assert reader.last_rate_limit_remaining is None


async def test_rest_response_with_core_resource_updates_last_rate_limit_remaining():
    response = httpx.Response(
        200,
        json=[],
        headers={"x-ratelimit-remaining": "4321", "x-ratelimit-resource": "core"},
    )
    async with _client(lambda r: response) as client:
        reader = HttpGitHubReader(client)
        await reader.list_repositories(USERNAME)
        assert reader.last_rate_limit_remaining == 4321


@pytest.mark.parametrize("status", [200, 401, 403, 500])
async def test_list_pinned_updates_last_rate_limit_remaining_on_failures(status):
    headers = {"x-ratelimit-remaining": "0"}
    body = {"errors": [{"type": "NOT_FOUND"}]} if status == 200 else {}
    async with _client(_respond(status, body, headers)) as client:
        reader = HttpGitHubReader(client)
        with pytest.raises(GitHubReadError):
            await reader.list_pinned_repositories(USERNAME)
        assert reader.last_rate_limit_remaining == 0


# --- logs ----------------------------------------------------------------


def _assert_no_pinned_data(caplog: pytest.LogCaptureFixture) -> None:
    for secret in (USERNAME, REPO_NAME, TOKEN, "api.github.com", "github.com/"):
        assert secret not in caplog.text


async def test_list_pinned_success_logs_no_user_repo_url_or_token_at_debug(
    caplog: pytest.LogCaptureFixture,
):
    # CA-API-39, spec 003 §14: real client on MockTransport
    caplog.set_level(logging.DEBUG)
    await _pinned(_respond(200, _pinned_body([_node()])))
    _assert_no_pinned_data(caplog)


async def test_list_pinned_200_with_errors_logs_no_user_or_graphql_message(
    caplog: pytest.LogCaptureFixture,
):
    caplog.set_level(logging.DEBUG)
    body = {
        "data": {"user": None},
        "errors": [
            {
                "type": "NOT_FOUND",
                "message": f"Could not resolve to a User with the login of '{USERNAME}'.",
            }
        ],
    }

    error = await _raises(_pinned, _respond(200, body))

    assert error.kind is KIND.UNEXPECTED
    _assert_no_pinned_data(caplog)
    assert "Could not resolve" not in caplog.text
    assert "Could not resolve" not in str(error)
    assert USERNAME not in str(error)
    assert any(
        "200" in r.getMessage() for r in caplog.records if r.levelno == logging.ERROR
    )


@pytest.mark.parametrize(
    ("status", "headers"),
    [(401, None), (403, {"Retry-After": "5"}), (500, None), (422, None)],
)
async def test_list_pinned_failures_log_without_user_repo_or_body(
    caplog: pytest.LogCaptureFixture, status, headers
):
    caplog.set_level(logging.DEBUG)
    body = {"message": f"{USERNAME}/{REPO_NAME}"}
    await _raises(_pinned, _respond(status, body, headers))
    _assert_no_pinned_data(caplog)


@pytest.mark.parametrize(
    "exc",
    [
        httpx.ConnectError(f"cannot reach https://api.github.com/graphql {USERNAME}"),
        httpx.ReadTimeout(f"timeout {USERNAME}"),
        httpx.DecodingError(f"decoding {REPO_NAME}"),
        httpx.InvalidURL(f"invalid {USERNAME} {TOKEN}"),
    ],
    ids=lambda e: type(e).__name__,
)
async def test_list_pinned_exceptions_log_only_the_class_name(
    caplog: pytest.LogCaptureFixture, exc
):
    caplog.set_level(logging.DEBUG)
    await _raises(_pinned, _raiser(exc))
    assert any(type(exc).__name__ in r.getMessage() for r in caplog.records)
    _assert_no_pinned_data(caplog)


async def test_list_pinned_malformed_node_logs_no_repo_data(
    caplog: pytest.LogCaptureFixture,
):
    caplog.set_level(logging.DEBUG)
    node = _node(isFork="secret-not-a-bool")
    await _raises(_pinned, _respond(200, _pinned_body([node])))
    _assert_no_pinned_data(caplog)
    assert "secret-not-a-bool" not in caplog.text


# === T-BE-02.05: bio ======================================================
# RF-F1-06 (CA-F1-06-10); spec 003 §8.2; plan P-12, P-16.

BIO = "Mi bio secreta: nexotech-verify-ABC123"


async def _bio(handler, username: str = USERNAME):
    async with _client(handler) as client:
        return await HttpGitHubReader(client).get_bio(username)


def _user_body(**overrides) -> dict:
    body = {"login": USERNAME, "type": "User", "bio": BIO}
    body.update(overrides)
    return body


async def test_get_bio_request_url_headers_and_default_verify_timeout(
    monkeypatch: pytest.MonkeyPatch,
):
    # spec 003 §8.2, plan P-12, P-16
    monkeypatch.delenv("CODE_HOST_VERIFY_TIMEOUT_SECONDS", raising=False)
    from app.integrations.code_hosts import get_verify_timeout_seconds

    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json=_user_body())

    await _bio(handler, "laura-dev")

    assert len(captured) == 1
    request = captured[0]
    assert request.method == "GET"
    assert str(request.url) == "https://api.github.com/users/laura-dev"
    assert request.headers["Authorization"] == f"Bearer {TOKEN}"
    assert request.headers["Accept"] == "application/vnd.github+json"
    assert request.headers["X-GitHub-Api-Version"] == "2022-11-28"
    assert request.headers["User-Agent"] == "nexotech-backend"
    expected = get_verify_timeout_seconds()
    assert expected != 10
    assert request.extensions["timeout"] == {
        "connect": expected,
        "read": expected,
        "write": expected,
        "pool": expected,
    }


async def test_get_bio_uses_the_timeout_from_the_environment_on_every_call(
    monkeypatch: pytest.MonkeyPatch,
):
    # plan P-16: `get_bio` uses the 002 timeout, not the 10 s of the reader
    timeouts: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        timeouts.append(request.extensions["timeout"]["read"])
        return httpx.Response(200, json=_user_body())

    async with _client(handler) as client:
        reader = HttpGitHubReader(client)
        monkeypatch.setenv("CODE_HOST_VERIFY_TIMEOUT_SECONDS", "3.5")
        await reader.get_bio(USERNAME)
        monkeypatch.setenv("CODE_HOST_VERIFY_TIMEOUT_SECONDS", "0.7")
        await reader.get_bio(USERNAME)

    assert timeouts == [3.5, 0.7]


@pytest.mark.parametrize(
    "username",
    ["../orgs/x?y#z", "a/b", "línea\nnueva", "a b", "%2e%2e", "x%2Fy"],
)
async def test_get_bio_username_is_percent_encoded(username):
    # spec 003 §14: the token must not go to another path
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json=_user_body())

    await _bio(handler, username)

    request = captured[0]
    assert request.url.host == "api.github.com"
    assert request.url.query == b""
    assert request.url.fragment == ""
    raw_path = request.url.raw_path.decode("ascii")
    assert raw_path.startswith("/users/")
    assert "/" not in raw_path[len("/users/") :]
    assert "?" not in raw_path and "#" not in raw_path


async def test_get_bio_special_characters_exact_encoding():
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json=_user_body())

    await _bio(handler, "../orgs/x?y#z")

    assert captured[0].url.raw_path == b"/users/..%2Forgs%2Fx%3Fy%23z"


async def test_get_bio_token_is_per_request_and_stripped(
    monkeypatch: pytest.MonkeyPatch,
):
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers["Authorization"])
        return httpx.Response(200, json=_user_body())

    async with _client(handler) as client:
        reader = HttpGitHubReader(client)
        monkeypatch.setenv("GITHUB_TOKEN", "first\n")
        await reader.get_bio("a")
        monkeypatch.setenv("GITHUB_TOKEN", " second ")
        await reader.get_bio("a")
        assert "authorization" not in client.headers

    assert seen == ["Bearer first", "Bearer second"]


@pytest.mark.parametrize(
    "bio",
    [
        "hola",
        "  padded with spaces \n",
        "   ",
        "\t\n",
        "línea 1\nlínea 2 ñ ✓",
        "a" * 5000,
    ],
    ids=lambda b: repr(b[:12]),
)
async def test_get_bio_returns_the_bio_text_untouched(bio):
    # spec 003 §8.2: the service looks for the code; the reader does not trim
    assert await _bio(_respond(200, _user_body(bio=bio))) == bio


async def test_get_bio_empty_string_bio_is_empty_string():
    assert await _bio(_respond(200, _user_body(bio=""))) == ""


async def test_get_bio_null_bio_is_empty_string():
    # plan P-12
    assert await _bio(_respond(200, _user_body(bio=None))) == ""


@pytest.mark.parametrize("body", [{}, {"login": USERNAME, "type": "User"}])
async def test_get_bio_missing_bio_key_is_unexpected(body):
    error = await _raises(_bio, _respond(200, body))
    assert error.kind is KIND.UNEXPECTED
    assert error.status_code == 200


async def test_get_bio_invalid_timeout_setting_raises_runtime_error_without_request(
    monkeypatch: pytest.MonkeyPatch,
):
    # a misconfigured variable propagates as in 002 (configuration error)
    monkeypatch.setenv("CODE_HOST_VERIFY_TIMEOUT_SECONDS", "abc")
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json=_user_body())

    with pytest.raises(RuntimeError):
        await _bio(handler)

    assert requests == []


async def test_get_bio_user_without_extra_fields_still_returns_the_bio():
    assert await _bio(_respond(200, {"bio": BIO})) == BIO


@pytest.mark.parametrize("bio", [0, 1, False, True, [], ["x"], {}, {"a": 1}, 3.5])
async def test_get_bio_non_string_bio_is_unexpected(bio):
    # falsy non-strings (0, False, [], {}) are malformed, not an empty bio
    error = await _raises(_bio, _respond(200, _user_body(bio=bio)))
    assert error.kind is KIND.UNEXPECTED
    assert error.status_code == 200


@pytest.mark.parametrize("body", [[], [_user_body()], "text", None, 0, False])
async def test_get_bio_body_that_is_not_an_object_is_unexpected(body):
    error = await _raises(_bio, _respond(200, body))
    assert error.kind is KIND.UNEXPECTED


@pytest.mark.parametrize("content", [b"", b"<html>", b"{", b"\xff\xfe"])
async def test_get_bio_unparseable_body_is_unexpected(content):
    error = await _raises(_bio, lambda r: httpx.Response(200, content=content))
    assert error.kind is KIND.UNEXPECTED


@pytest.mark.parametrize("body", [{"message": "Not Found"}, {}, None])
async def test_get_bio_404_returns_none_not_an_error(body):
    # spec 003 §6.3 (H-10): unknown user is not an error
    assert await _bio(_respond(404, body)) is None


async def test_get_bio_404_with_non_json_body_returns_none():
    assert await _bio(lambda r: httpx.Response(404, content=b"<html>")) is None


# --- failure classes ------------------------------------------------------


@pytest.mark.parametrize(("status", "headers", "kind"), FAILURES)
async def test_get_bio_error_status_maps_to_failure_class(status, headers, kind):
    # same table as 02.02 (404 is the `None` case above)
    error = await _raises(_bio, _respond(status, {"message": "x"}, headers))
    assert error.kind is kind
    assert error.status_code == status


@pytest.mark.parametrize(
    "exc",
    [
        httpx.ConnectTimeout("t"),
        httpx.ReadTimeout("t"),
        httpx.PoolTimeout("t"),
        httpx.ConnectError("c"),
        httpx.ReadError("r"),
        httpx.RemoteProtocolError("p"),
    ],
    ids=lambda e: type(e).__name__,
)
async def test_get_bio_network_errors_and_timeouts_map_to_transient(exc):
    error = await _raises(_bio, _raiser(exc))
    assert error.kind is KIND.TRANSIENT


@pytest.mark.parametrize(
    "exc",
    [
        httpx.DecodingError("bad gzip"),
        httpx.InvalidURL("bad url"),
        httpx.UnsupportedProtocol("proto"),
        httpx.TooManyRedirects("m"),
        ValueError("odd"),
    ],
    ids=lambda e: type(e).__name__,
)
async def test_get_bio_non_transport_errors_map_to_unexpected(exc):
    error = await _raises(_bio, _raiser(exc))
    assert error.kind is KIND.UNEXPECTED


@pytest.mark.parametrize("value", [None, "", "   ", "\t\n", "tökén"])
async def test_get_bio_missing_or_unusable_token_raises_without_request(
    monkeypatch: pytest.MonkeyPatch, value
):
    if value is None:
        monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    else:
        monkeypatch.setenv("GITHUB_TOKEN", value)
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json=_user_body())

    error = await _raises(_bio, handler)

    assert error.kind is KIND.TOKEN_REJECTED
    assert requests == []


async def test_get_bio_never_follows_redirects_with_the_token():
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.host)
        return httpx.Response(301, headers={"Location": "https://evil.example/x"})

    error = await _raises(_bio, handler)

    assert error.kind is KIND.UNEXPECTED
    assert seen == ["api.github.com"]


async def test_get_bio_401_logs_the_rejected_token_error(
    caplog: pytest.LogCaptureFixture,
):
    caplog.set_level(logging.DEBUG)
    await _raises(_bio, _respond(401, {"message": "Bad credentials"}))
    assert any(
        r.levelno == logging.ERROR and "GitHub rejected GITHUB_TOKEN" in r.getMessage()
        for r in caplog.records
    )


async def test_get_bio_updates_last_rate_limit_remaining():
    response = httpx.Response(
        200, json=_user_body(), headers={"x-ratelimit-remaining": "77"}
    )
    async with _client(lambda r: response) as client:
        reader = HttpGitHubReader(client)
        assert reader.last_rate_limit_remaining is None
        await reader.get_bio(USERNAME)
        assert reader.last_rate_limit_remaining == 77


@pytest.mark.parametrize("status", [404, 403, 500])
async def test_get_bio_updates_last_rate_limit_remaining_when_not_ok(status):
    headers = {"x-ratelimit-remaining": "0"}
    async with _client(_respond(status, {}, headers)) as client:
        reader = HttpGitHubReader(client)
        try:
            await reader.get_bio(USERNAME)
        except GitHubReadError:
            pass
        assert reader.last_rate_limit_remaining == 0


# --- logs: the bio never appears (CA-F1-06-10, spec 003 §14) --------------


def _assert_no_bio_data(caplog: pytest.LogCaptureFixture) -> None:
    for secret in (
        BIO,
        "secreta",
        "nexotech-verify",
        "ABC123",
        USERNAME,
        TOKEN,
        "api.github.com",
        "github.com/",
    ):
        assert secret not in caplog.text


async def test_get_bio_success_logs_no_bio_user_or_token_at_debug(
    caplog: pytest.LogCaptureFixture,
):
    caplog.set_level(logging.DEBUG)
    assert await _bio(_respond(200, _user_body())) == BIO
    _assert_no_bio_data(caplog)


async def test_get_bio_not_found_logs_no_user_at_debug(
    caplog: pytest.LogCaptureFixture,
):
    caplog.set_level(logging.DEBUG)
    assert await _bio(_respond(404, {"message": f"{USERNAME} {BIO}"})) is None
    _assert_no_bio_data(caplog)


@pytest.mark.parametrize(
    ("status", "headers"),
    [(401, None), (403, {"Retry-After": "5"}), (500, None), (422, None), (301, None)],
)
async def test_get_bio_failures_log_and_raise_without_bio(
    caplog: pytest.LogCaptureFixture, status, headers
):
    caplog.set_level(logging.DEBUG)
    body = {"message": BIO, "bio": BIO}

    error = await _raises(_bio, _respond(status, body, headers))

    _assert_no_bio_data(caplog)
    assert BIO not in str(error)
    assert BIO not in repr(error)
    assert "secreta" not in str(error)


@pytest.mark.parametrize(
    "body",
    [
        _user_body(bio=[BIO]),
        _user_body(bio={"text": BIO}),
        _user_body(bio=12345),
        [BIO],
    ],
    ids=["list", "object", "number", "array-body"],
)
async def test_get_bio_malformed_200_logs_http_code_without_the_bio(
    caplog: pytest.LogCaptureFixture, body
):
    caplog.set_level(logging.DEBUG)

    error = await _raises(_bio, _respond(200, body))

    assert error.kind is KIND.UNEXPECTED
    assert any(
        "200" in r.getMessage() for r in caplog.records if r.levelno == logging.ERROR
    )
    _assert_no_bio_data(caplog)
    assert BIO not in str(error)
    assert "secreta" not in str(error)


@pytest.mark.parametrize(
    "exc",
    [
        httpx.ConnectError(f"cannot reach https://api.github.com/users/{USERNAME}"),
        httpx.ReadTimeout(f"timeout {USERNAME}"),
        httpx.DecodingError(f"decoding {BIO}"),
        httpx.InvalidURL(f"invalid {USERNAME} {TOKEN} {BIO}"),
    ],
    ids=lambda e: type(e).__name__,
)
async def test_get_bio_exceptions_log_only_the_class_name(
    caplog: pytest.LogCaptureFixture, exc
):
    caplog.set_level(logging.DEBUG)

    error = await _raises(_bio, _raiser(exc))

    assert any(type(exc).__name__ in r.getMessage() for r in caplog.records)
    _assert_no_bio_data(caplog)
    assert BIO not in str(error)
