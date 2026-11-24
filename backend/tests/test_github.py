"""GitHub account verification (T-BE-01.03, T-BE-01.04, spec 002-postulaciones §6.3, §6.6)."""

import logging

import httpx
import pytest

from app.core.ports import AccountCheck, AccountCheckOutcome
from app.integrations import github


def _client(handler) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


async def test_valid_user_returns_canonical_login(monkeypatch: pytest.MonkeyPatch):
    """CA-B-07-04, spec §6.3, T-BE-01.03: canonical name from the API."""
    monkeypatch.setenv("GITHUB_TOKEN", "test-token")

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"type": "User", "login": "Laura-Dev"})

    async with _client(handler) as client:
        result = await github.verify_user(client, "laura-dev")

    assert result == AccountCheck(
        AccountCheckOutcome.VALID, canonical_username="Laura-Dev"
    )


async def test_organization_is_rejected(monkeypatch: pytest.MonkeyPatch):
    """CA-B-07-05, spec §6.3, T-BE-01.03."""
    monkeypatch.setenv("GITHUB_TOKEN", "test-token")

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"type": "Organization", "login": "acme"})

    async with _client(handler) as client:
        result = await github.verify_user(client, "acme")

    assert result.outcome is AccountCheckOutcome.ACCOUNT_IS_ORGANIZATION
    assert result.canonical_username is None


async def test_404_returns_user_not_found(monkeypatch: pytest.MonkeyPatch):
    """Spec §6.3, T-BE-01.03."""
    monkeypatch.setenv("GITHUB_TOKEN", "test-token")

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"message": "Not Found"})

    async with _client(handler) as client:
        result = await github.verify_user(client, "nobody")

    assert result.outcome is AccountCheckOutcome.USER_NOT_FOUND
    assert result.canonical_username is None


async def test_request_url_method_and_headers(monkeypatch: pytest.MonkeyPatch):
    """Spec §6.3, T-BE-01.03: per-request headers, not on the client."""
    monkeypatch.setenv("GITHUB_TOKEN", "test-token")
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json={"type": "User", "login": "laura-dev"})

    async with _client(handler) as client:
        await github.verify_user(client, "laura-dev")

    assert len(captured) == 1
    request = captured[0]
    assert request.method == "GET"
    assert str(request.url) == "https://api.github.com/users/laura-dev"
    assert request.headers["Authorization"] == "Bearer test-token"
    assert request.headers["Accept"] == "application/vnd.github+json"
    assert request.headers["X-GitHub-Api-Version"] == "2022-11-28"
    assert request.headers["User-Agent"] == "nexotech-backend"


async def test_token_is_read_on_every_call(monkeypatch: pytest.MonkeyPatch):
    """Spec §6.3, T-BE-01.03: GITHUB_TOKEN is not cached at import."""
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers["Authorization"])
        return httpx.Response(200, json={"type": "User", "login": "laura-dev"})

    async with _client(handler) as client:
        monkeypatch.setenv("GITHUB_TOKEN", "first-token")
        await github.verify_user(client, "laura-dev")
        monkeypatch.setenv("GITHUB_TOKEN", "second-token")
        await github.verify_user(client, "laura-dev")

    assert seen == ["Bearer first-token", "Bearer second-token"]


LOGGER_NAME = "app.integrations.github"
USERNAME = "secret-user-42"
TOKEN = "test-token"


async def _verify_with_logs(
    caplog: pytest.LogCaptureFixture, handler
) -> tuple[AccountCheck, list[logging.LogRecord]]:
    caplog.set_level(logging.DEBUG, logger=LOGGER_NAME)
    async with _client(handler) as client:
        result = await github.verify_user(client, USERNAME)
    records = [r for r in caplog.records if r.name == LOGGER_NAME]
    return result, records


def _assert_unavailable_and_logged(
    result: AccountCheck,
    records: list[logging.LogRecord],
    caplog: pytest.LogCaptureFixture,
    level: int,
    *,
    mentions: tuple[str, ...] = (),
    secret: str | None = TOKEN,
) -> None:
    assert result == AccountCheck(AccountCheckOutcome.UNAVAILABLE)
    assert len(records) == 1
    assert records[0].levelno == level
    message = records[0].getMessage()
    assert "github" in message.lower()
    for fragment in mentions:
        assert fragment in message
    assert USERNAME not in caplog.text
    if secret:
        assert secret not in caplog.text


def _respond(status: int, headers: dict[str, str] | None = None, **kwargs):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, headers=headers, **kwargs)

    return handler


@pytest.mark.parametrize(
    ("status", "headers"),
    [
        (403, {"x-ratelimit-remaining": "0"}),
        (403, {"Retry-After": "60"}),
        (429, {"x-ratelimit-remaining": "0"}),
        (429, {"Retry-After": "60"}),
        (500, None),
        (503, None),
    ],
)
async def test_rate_limit_and_server_errors_warn_and_return_unavailable(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    status: int,
    headers: dict[str, str] | None,
):
    """CA-API-26, spec §6.3, T-BE-01.04: transient failures log a WARNING."""
    monkeypatch.setenv("GITHUB_TOKEN", TOKEN)

    result, records = await _verify_with_logs(caplog, _respond(status, headers))

    _assert_unavailable_and_logged(result, records, caplog, logging.WARNING)


async def test_401_logs_error_about_rejected_token(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
):
    """CA-API-26, spec §6.3, T-BE-01.04: rejected token is an ERROR."""
    monkeypatch.setenv("GITHUB_TOKEN", TOKEN)

    result, records = await _verify_with_logs(caplog, _respond(401))

    _assert_unavailable_and_logged(
        result, records, caplog, logging.ERROR, mentions=("GITHUB_TOKEN",)
    )
    assert "rejected" in records[0].getMessage().lower()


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
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    exception: httpx.HTTPError,
):
    """CA-API-26, spec §6.3, T-BE-01.04: network errors never propagate."""
    monkeypatch.setenv("GITHUB_TOKEN", TOKEN)

    def handler(request: httpx.Request) -> httpx.Response:
        raise exception

    result, records = await _verify_with_logs(caplog, handler)

    _assert_unavailable_and_logged(result, records, caplog, logging.WARNING)


@pytest.mark.parametrize(
    ("status", "headers"),
    [
        (301, {"Location": "https://api.github.com/elsewhere"}),
        (403, None),
        (403, {"x-ratelimit-remaining": "4999"}),
        (429, None),
        (418, None),
    ],
    ids=["301", "403-bare", "403-remaining-4999", "429-bare", "418"],
)
async def test_unexpected_status_logs_error_with_status_code(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    status: int,
    headers: dict[str, str] | None,
):
    """CA-API-26, spec §6.3, T-BE-01.04: unexpected status is an ERROR.

    GitHub sends ``x-ratelimit-remaining`` on every response; only ``0``
    means rate limited.
    """
    monkeypatch.setenv("GITHUB_TOKEN", TOKEN)

    result, records = await _verify_with_logs(caplog, _respond(status, headers))

    _assert_unavailable_and_logged(
        result, records, caplog, logging.ERROR, mentions=(str(status),)
    )


@pytest.mark.parametrize(
    "handler",
    [
        _respond(200, content=b"<html>not json</html>"),
        _respond(200, json={"type": "User"}),
        _respond(200, json={"type": "Bot", "login": "some-bot"}),
        _respond(200, json=[{"type": "User", "login": "x"}]),
        _respond(200, json={"type": "User", "login": 123}),
        _respond(200, json={"type": "User", "login": None}),
        _respond(200, content=b"null"),
    ],
    ids=["not-json", "no-login", "bot", "list", "login-int", "login-null", "null"],
)
async def test_unexpected_200_body_logs_error_with_status_code(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, handler
):
    """CA-API-26, spec §6.3, T-BE-01.04: malformed 200 body is an ERROR."""
    monkeypatch.setenv("GITHUB_TOKEN", TOKEN)

    result, records = await _verify_with_logs(caplog, handler)

    _assert_unavailable_and_logged(
        result, records, caplog, logging.ERROR, mentions=("200",)
    )


async def test_undecodable_body_logs_error_and_returns_unavailable(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
):
    """CA-API-26, spec §6.3, T-BE-01.04: a body that cannot be decoded."""
    monkeypatch.setenv("GITHUB_TOKEN", TOKEN)
    handler = _respond(200, headers={"Content-Encoding": "gzip"}, content=b"not gzip")

    result, records = await _verify_with_logs(caplog, handler)

    _assert_unavailable_and_logged(result, records, caplog, logging.ERROR)


@pytest.mark.parametrize(
    "token",
    [None, "", "  ", "ghp_\u201cquoted\u201d"],
    ids=["unset", "empty", "spaces", "non-ascii"],
)
async def test_missing_or_unusable_token_logs_error_and_makes_no_request(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    token: str | None,
):
    """CA-API-26, spec §6.6 (v0.4), T-BE-01.04: no usable token, no request."""
    if token is None:
        monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    else:
        monkeypatch.setenv("GITHUB_TOKEN", token)
    received: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        received.append(request)
        return httpx.Response(200, json={"type": "User", "login": "x"})

    result, records = await _verify_with_logs(caplog, handler)

    assert received == []
    _assert_unavailable_and_logged(
        result,
        records,
        caplog,
        logging.ERROR,
        mentions=("GITHUB_TOKEN",),
        # A blank token is not a secret, and "  " is in every formatted log line.
        secret=token.strip() if token else None,
    )
    assert "not set" in records[0].getMessage().lower()


async def test_token_with_trailing_newline_is_stripped(
    monkeypatch: pytest.MonkeyPatch,
):
    """Spec §6.6, T-BE-01.04: surrounding whitespace is not sent."""
    monkeypatch.setenv("GITHUB_TOKEN", "ghp_x\n")
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json={"type": "User", "login": "laura-dev"})

    async with _client(handler) as client:
        result = await github.verify_user(client, "laura-dev")

    assert len(captured) == 1
    assert captured[0].headers["Authorization"] == "Bearer ghp_x"
    assert result.outcome is AccountCheckOutcome.VALID


async def test_username_is_percent_encoded_in_path(monkeypatch: pytest.MonkeyPatch):
    """Spec §6.3, T-BE-01.04: "../user" must not resolve to /user."""
    monkeypatch.setenv("GITHUB_TOKEN", TOKEN)
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(404)

    async with _client(handler) as client:
        await github.verify_user(client, "../user")

    assert len(captured) == 1
    # ``url.path`` is the decoded form; ``raw_path`` is what goes on the wire.
    assert captured[0].url.raw_path == b"/users/..%2Fuser"
