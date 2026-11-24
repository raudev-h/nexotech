"""HttpGitHubReader: listing and rate limit (T-BE-02.02).

spec 003 §6.3, §6.5, §10, §14; plan P-01, P-13, P-16; CA-API-38, CA-F1-01-07,
CA-F1-01-08, CA-API-39.
"""

import logging
from datetime import UTC, datetime

import httpx
import pytest

from app.core.ports import GitHubReadError, GitHubReadErrorKind, RepositoryInfo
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
