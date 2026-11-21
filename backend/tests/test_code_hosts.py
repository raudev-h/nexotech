"""Tests for the shared code-host HTTP client (T-BE-01.02).

spec 002-postulaciones §6.2, §6.5, §6.6, §12; plan P-03, P-04.
"""

import logging

import httpx
import pytest

from app.integrations.code_hosts import (
    DEFAULT_GITLAB_BASE_URL,
    DEFAULT_VERIFY_TIMEOUT_SECONDS,
    close_http_client,
    get_gitlab_base_url,
    get_http_client,
    get_verify_timeout_seconds,
)
from app.main import app as fastapi_app

TIMEOUT_ENV = "CODE_HOST_VERIFY_TIMEOUT_SECONDS"
GITLAB_ENV = "GITLAB_BASE_URL"


@pytest.fixture(autouse=True)
async def _reset_client():
    """T-BE-01.02: never share the process-wide client between tests."""
    yield
    await close_http_client()


async def test_defaults_match_the_spec():
    # plan P-03
    assert DEFAULT_VERIFY_TIMEOUT_SECONDS == 1.5
    assert DEFAULT_GITLAB_BASE_URL == "https://gitlab.com"


async def test_verify_timeout_defaults_when_unset(monkeypatch):
    # spec 002 §6.5 / plan P-03
    monkeypatch.delenv(TIMEOUT_ENV, raising=False)
    assert get_verify_timeout_seconds() == 1.5


async def test_verify_timeout_defaults_when_empty_string(monkeypatch):
    # .env.example leaves it empty
    monkeypatch.setenv(TIMEOUT_ENV, "")
    assert get_verify_timeout_seconds() == 1.5


async def test_verify_timeout_reads_numeric_value(monkeypatch):
    monkeypatch.setenv(TIMEOUT_ENV, "0.2")
    assert get_verify_timeout_seconds() == 0.2


@pytest.mark.parametrize("raw", ["abc", "0", "-1", "-0.5", "nan", "inf", "1e400"])
async def test_verify_timeout_invalid_value_raises_runtime_error(monkeypatch, raw):
    monkeypatch.setenv(TIMEOUT_ENV, raw)
    with pytest.raises(RuntimeError):
        get_verify_timeout_seconds()


async def test_gitlab_base_url_defaults_when_unset(monkeypatch):
    # spec 002 §6.6
    monkeypatch.delenv(GITLAB_ENV, raising=False)
    assert get_gitlab_base_url() == "https://gitlab.com"


async def test_gitlab_base_url_defaults_when_empty(monkeypatch):
    monkeypatch.setenv(GITLAB_ENV, "")
    assert get_gitlab_base_url() == "https://gitlab.com"


async def test_gitlab_base_url_strips_trailing_slash(monkeypatch):
    monkeypatch.setenv(GITLAB_ENV, "https://gitlab.example.com/")
    assert get_gitlab_base_url() == "https://gitlab.example.com"


async def test_gitlab_base_url_strips_surrounding_whitespace(monkeypatch):
    monkeypatch.setenv(GITLAB_ENV, "https://gitlab.example.com/\n")
    assert get_gitlab_base_url() == "https://gitlab.example.com"


async def test_gitlab_base_url_defaults_when_only_whitespace(monkeypatch):
    monkeypatch.setenv(GITLAB_ENV, " \n\t ")
    assert get_gitlab_base_url() == "https://gitlab.com"


async def test_http_client_is_a_process_singleton():
    # plan P-03
    assert get_http_client() is get_http_client()


async def test_http_client_config(monkeypatch):
    # plan P-03, spec §6.5: no redirects, timeout from env, no default auth
    monkeypatch.setenv(TIMEOUT_ENV, "0.7")
    client = get_http_client()
    assert client.follow_redirects is False
    assert client.timeout == httpx.Timeout(0.7)
    assert "authorization" not in client.headers


async def test_close_http_client_closes_and_next_call_creates_new_one():
    first = get_http_client()
    await close_http_client()
    assert first.is_closed is True
    second = get_http_client()
    assert second is not first
    assert second.is_closed is False


async def test_close_http_client_without_client_is_noop(monkeypatch):
    # Creating a client would read this value and raise: close must not create one.
    monkeypatch.setenv(TIMEOUT_ENV, "abc")
    await close_http_client()
    await close_http_client()


async def test_lifespan_shutdown_closes_http_client():
    # plan P-03: lifespan calls close_http_client on shutdown
    async with fastapi_app.router.lifespan_context(fastapi_app):
        client = get_http_client()
        assert client.is_closed is False
    assert client.is_closed is True


async def test_httpx_and_httpcore_loggers_are_at_warning():
    # spec 002 §12, plan P-04: INFO line of httpx includes the URL/username
    assert logging.getLogger("httpx").level == logging.WARNING
    assert logging.getLogger("httpcore").level == logging.WARNING


async def test_username_never_appears_in_logs(caplog):
    # spec 002 §12, plan P-04.
    # caplog.set_level(DEBUG) with no logger argument only changes the ROOT
    # logger level and the handler level; it does not touch the "httpx"
    # logger, whose own WARNING level (set on import of code_hosts) still
    # filters out its INFO request line. So the test is valid: without the
    # module's setLevel the INFO line with the URL would reach caplog.
    caplog.set_level(logging.DEBUG)
    assert logging.getLogger("httpx").level == logging.WARNING

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
        response = await c.get("https://api.github.com/users/secret-user-42")
    assert response.status_code == 200
    assert "secret-user-42" not in caplog.text
