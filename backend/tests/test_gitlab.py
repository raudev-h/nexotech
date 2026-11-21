"""GitLab account verification (T-BE-01.05, spec 002-postulaciones §6.2, §6.3, §12)."""

import logging

import httpx
import pytest

from app.core.ports import AccountCheck, AccountCheckOutcome
from app.integrations import gitlab

LOGGER_NAME = "app.integrations.gitlab"
USERNAME = "secret-user-42"
GITHUB_TOKEN = "github-secret-token"


@pytest.fixture(autouse=True)
def _gitlab_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GITLAB_BASE_URL", raising=False)
    monkeypatch.setenv("GITHUB_TOKEN", GITHUB_TOKEN)


def _client(handler) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


def _respond(status: int, headers: dict[str, str] | None = None, **kwargs):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, headers=headers, **kwargs)

    return handler


async def test_empty_list_returns_user_not_found(caplog: pytest.LogCaptureFixture):
    """CA-API-27, spec §6.3, T-BE-01.05."""
    result, records = await _verify_with_logs(caplog, _respond(200, json=[]))

    assert result == AccountCheck(AccountCheckOutcome.USER_NOT_FOUND)
    assert records == []


async def test_active_user_returns_canonical_username(
    caplog: pytest.LogCaptureFixture,
):
    """CA-B-07-04, spec §6.2, §6.3, T-BE-01.05: name as the API returns it."""
    body = [{"id": 7, "username": "Canon", "state": "active", "name": "Canon X"}]

    result, records = await _verify_with_logs(caplog, _respond(200, json=body))

    assert result == AccountCheck(AccountCheckOutcome.VALID, canonical_username="Canon")
    assert records == []


@pytest.mark.parametrize(
    "user",
    [
        {"username": "x", "state": "blocked"},
        {"username": "x", "state": "deactivated"},
    ],
    ids=["blocked", "deactivated"],
)
async def test_user_not_active_returns_user_not_found(
    caplog: pytest.LogCaptureFixture, user: dict
):
    """CA-API-27, spec §6.3, T-BE-01.05: any state other than active."""
    result, records = await _verify_with_logs(caplog, _respond(200, json=[user]))

    assert result == AccountCheck(AccountCheckOutcome.USER_NOT_FOUND)
    assert records == []


async def test_request_url_method_and_headers():
    """Spec §6.2, T-BE-01.05: username in params, no credentials."""
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json=[])

    async with _client(handler) as client:
        await gitlab.verify_user(client, "laura-dev")

    assert len(captured) == 1
    request = captured[0]
    assert request.method == "GET"
    assert request.url.scheme == "https"
    assert request.url.host == "gitlab.com"
    assert request.url.path == "/api/v4/users"
    assert dict(request.url.params) == {"username": "laura-dev"}
    assert "Authorization" not in request.headers
    assert "PRIVATE-TOKEN" not in request.headers
    assert request.headers["User-Agent"] == "nexotech-backend"


async def test_github_token_is_never_sent_to_gitlab():
    """Spec §6.2, T-BE-01.05: GITHUB_TOKEN must not reach GitLab."""
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json=[])

    async with _client(handler) as client:
        await gitlab.verify_user(client, "laura-dev")

    assert len(captured) == 1
    request = captured[0]
    assert all(GITHUB_TOKEN not in value for value in request.headers.values())
    assert GITHUB_TOKEN not in str(request.url)


@pytest.mark.parametrize(
    ("configured", "expected_host", "expected_path"),
    [
        ("https://git.example.org", "git.example.org", "/api/v4/users"),
        ("https://git.example.org/", "git.example.org", "/api/v4/users"),
        ("https://example.org/gitlab", "example.org", "/gitlab/api/v4/users"),
    ],
    ids=["custom-host", "trailing-slash", "subpath"],
)
async def test_custom_base_url_is_respected(
    monkeypatch: pytest.MonkeyPatch,
    configured: str,
    expected_host: str,
    expected_path: str,
):
    """Spec §6.2, §6.6, T-BE-01.05: GITLAB_BASE_URL."""
    monkeypatch.setenv("GITLAB_BASE_URL", configured)
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json=[])

    async with _client(handler) as client:
        await gitlab.verify_user(client, "laura-dev")

    assert len(captured) == 1
    assert captured[0].url.host == expected_host
    assert captured[0].url.path == expected_path


async def test_username_with_special_chars_is_one_encoded_param():
    """Spec §6.2, plan §7, T-BE-01.05: params= encodes, nothing leaks out."""
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json=[])

    async with _client(handler) as client:
        await gitlab.verify_user(client, "a&b=c")

    assert len(captured) == 1
    request = captured[0]
    assert request.url.path == "/api/v4/users"
    assert request.url.params.multi_items() == [("username", "a&b=c")]
    assert b"a&b=c" not in request.url.raw_path
    assert b"&b=c" not in request.url.query


async def _verify_with_logs(
    caplog: pytest.LogCaptureFixture, handler
) -> tuple[AccountCheck, list[logging.LogRecord]]:
    caplog.set_level(logging.DEBUG)
    async with _client(handler) as client:
        result = await gitlab.verify_user(client, USERNAME)
    records = [r for r in caplog.records if r.name == LOGGER_NAME]
    return result, records


def _assert_unavailable_and_logged(
    result: AccountCheck,
    records: list[logging.LogRecord],
    caplog: pytest.LogCaptureFixture,
    level: int,
    *,
    mentions: tuple[str, ...] = (),
) -> None:
    assert result == AccountCheck(AccountCheckOutcome.UNAVAILABLE)
    assert len(records) == 1
    assert records[0].levelno == level
    message = records[0].getMessage()
    assert "gitlab" in message.lower()
    for fragment in mentions:
        assert fragment in message
    assert USERNAME not in caplog.text
    assert GITHUB_TOKEN not in caplog.text


@pytest.mark.parametrize("status", [429, 500, 502, 503])
async def test_rate_limit_and_server_errors_warn_and_return_unavailable(
    caplog: pytest.LogCaptureFixture, status: int
):
    """CA-API-26, spec §6.3, T-BE-01.05: transient failures log a WARNING."""
    result, records = await _verify_with_logs(caplog, _respond(status))

    _assert_unavailable_and_logged(result, records, caplog, logging.WARNING)


@pytest.mark.parametrize(
    "exception",
    [
        httpx.ConnectTimeout("timeout"),
        httpx.ReadTimeout("timeout"),
        httpx.ConnectError("refused"),
    ],
    ids=["connect-timeout", "read-timeout", "connect-error"],
)
async def test_network_failures_warn_and_return_unavailable(
    caplog: pytest.LogCaptureFixture, exception: httpx.HTTPError
):
    """CA-API-26, spec §6.3, T-BE-01.05: network errors never propagate."""

    def handler(request: httpx.Request) -> httpx.Response:
        raise exception

    result, records = await _verify_with_logs(caplog, handler)

    _assert_unavailable_and_logged(result, records, caplog, logging.WARNING)


@pytest.mark.parametrize(
    ("status", "headers"),
    [
        (301, {"Location": "https://gitlab.com/elsewhere"}),
        (302, {"Location": "https://gitlab.com/elsewhere"}),
        (401, None),
        (403, None),
        (404, None),
        (418, None),
    ],
    ids=["301", "302", "401", "403", "404", "418"],
)
async def test_unexpected_status_logs_error_with_status_code(
    caplog: pytest.LogCaptureFixture,
    status: int,
    headers: dict[str, str] | None,
):
    """CA-API-26, spec §6.3, T-BE-01.05: any other status is an ERROR."""
    result, records = await _verify_with_logs(caplog, _respond(status, headers))

    _assert_unavailable_and_logged(
        result, records, caplog, logging.ERROR, mentions=(str(status),)
    )


@pytest.mark.parametrize(
    "handler",
    [
        _respond(200, content=b"<html>not json</html>"),
        _respond(200, content=b"null"),
        _respond(200, json={"username": "x", "state": "active"}),
        _respond(200, json="active"),
        _respond(200, json=["x"]),
        _respond(200, json=[{"state": "active"}]),
        _respond(200, json=[{"username": 123, "state": "active"}]),
        _respond(200, json=[{"username": None, "state": "active"}]),
        _respond(
            200,
            json=[
                {"username": "x", "state": "active"},
                {"username": "y", "state": "active"},
            ],
        ),
        _respond(200, json=[{"username": "x"}]),
        _respond(200, json=[{"username": "x", "state": 123}]),
    ],
    ids=[
        "not-json",
        "null",
        "object",
        "string",
        "non-dict-item",
        "no-username",
        "username-int",
        "username-null",
        "two-users",
        "missing-state",
        "state-int",
    ],
)
async def test_unexpected_200_body_logs_error_with_status_code(
    caplog: pytest.LogCaptureFixture, handler
):
    """CA-API-26, spec §6.3, T-BE-01.05: malformed 200 body is an ERROR."""
    result, records = await _verify_with_logs(caplog, handler)

    _assert_unavailable_and_logged(
        result, records, caplog, logging.ERROR, mentions=("200",)
    )


async def test_undecodable_body_logs_error_and_returns_unavailable(
    caplog: pytest.LogCaptureFixture,
):
    """CA-API-26, spec §6.3, T-BE-01.05: a body that cannot be decoded."""
    handler = _respond(200, headers={"Content-Encoding": "gzip"}, content=b"not gzip")

    result, records = await _verify_with_logs(caplog, handler)

    _assert_unavailable_and_logged(result, records, caplog, logging.ERROR)


async def test_invalid_url_logs_error_and_returns_unavailable(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
):
    """Spec §6.3, T-BE-01.05: httpx.InvalidURL is not an HTTPError."""
    # The environment cannot hold a null byte, so patch the getter instead.
    monkeypatch.setattr(gitlab, "get_gitlab_base_url", lambda: "https://git\x00lab.com")

    result, records = await _verify_with_logs(caplog, _respond(200, json=[]))

    _assert_unavailable_and_logged(
        result, records, caplog, logging.ERROR, mentions=("InvalidURL",)
    )


@pytest.mark.parametrize(
    "handler",
    [
        _respond(200, json=[{"username": USERNAME, "state": "active"}]),
        _respond(200, json=[]),
        _respond(404),
        _respond(500),
    ],
    ids=["valid", "not-found", "error", "warning"],
)
async def test_username_never_appears_in_any_log(
    caplog: pytest.LogCaptureFixture, handler
):
    """Spec §6.3, §12, RNF-BE-29, T-BE-01.05: no log of any logger has it."""
    await _verify_with_logs(caplog, handler)

    assert USERNAME not in caplog.text
    assert all(USERNAME not in r.getMessage() for r in caplog.records)
