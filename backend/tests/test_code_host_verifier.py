"""HttpCodeHostVerifier and its FastAPI dependency (T-BE-01.06, spec 002 §6.1)."""

import httpx
import pytest
from fastapi import FastAPI

from app.api.dependencies import CodeHostVerifierDep, get_code_host_verifier
from app.core.ports import AccountCheck, AccountCheckOutcome
from app.integrations import code_hosts
from app.integrations.code_hosts import (
    HttpCodeHostVerifier,
    close_http_client,
    get_http_client,
)
from tests.fakes import FakeCodeHostVerifier


@pytest.fixture(autouse=True)
async def _reset_client():
    """Never share the process-wide client between tests."""
    yield
    await close_http_client()


def _client(requests: list[httpx.Request]) -> httpx.AsyncClient:
    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"type": "User", "login": "Octocat"})

    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


async def test_the_account_is_checked_on_github(monkeypatch):
    # spec 002 §6.1 (GitHub only since v0.5)
    monkeypatch.setenv("GITHUB_TOKEN", "ghp_test")
    requests: list[httpx.Request] = []
    async with _client(requests) as client:
        verifier = HttpCodeHostVerifier(client=client)
        result = await verifier.verify("octocat")

    assert [r.url.host for r in requests] == ["api.github.com"]
    assert result == AccountCheck(AccountCheckOutcome.VALID, "Octocat")


async def test_without_client_the_shared_one_is_resolved_on_verify(monkeypatch):
    # spec 002 §6.1: production path, no client given
    monkeypatch.setenv("GITHUB_TOKEN", "ghp_test")
    requests: list[httpx.Request] = []
    verifier = HttpCodeHostVerifier()
    assert get_http_client.cache_info().currsize == 0

    async with _client(requests) as client:
        monkeypatch.setattr(code_hosts, "get_http_client", lambda: client)
        result = await verifier.verify("octocat")

    assert [r.url.host for r in requests] == ["api.github.com"]
    assert result.outcome is AccountCheckOutcome.VALID


async def test_timeout_seconds_is_read_from_env_on_access(monkeypatch):
    # spec 002 §6.1, §6.5
    monkeypatch.setenv("CODE_HOST_VERIFY_TIMEOUT_SECONDS", "0.7")
    async with _client([]) as client:
        verifier = HttpCodeHostVerifier(client=client)
        assert verifier.timeout_seconds == 0.7

        monkeypatch.setenv("CODE_HOST_VERIFY_TIMEOUT_SECONDS", "2.5")
        assert verifier.timeout_seconds == 2.5


async def test_bad_timeout_env_does_not_raise_when_building_verifier(monkeypatch):
    # spec 002 §6.1: the setting is read lazily, never in __init__
    monkeypatch.setenv("CODE_HOST_VERIFY_TIMEOUT_SECONDS", "abc")

    async with _client([]) as client:
        verifier = HttpCodeHostVerifier(client=client)
        assert isinstance(get_code_host_verifier(), HttpCodeHostVerifier)

        with pytest.raises(RuntimeError):
            verifier.timeout_seconds  # noqa: B018


async def test_get_code_host_verifier_returns_http_verifier():
    # spec 002 §6.1
    assert isinstance(get_code_host_verifier(), HttpCodeHostVerifier)


async def test_dependency_override_replaces_verifier_with_fake():
    # spec 002 §6.1: tests swap the verifier via app.dependency_overrides
    app = FastAPI()

    @app.get("/probe")
    async def probe(verifier: CodeHostVerifierDep) -> dict[str, object]:
        check = await verifier.verify("octocat")
        return {"type": type(verifier).__name__, "outcome": check.outcome.value}

    fake = FakeCodeHostVerifier(
        results={"octocat": AccountCheck(AccountCheckOutcome.USER_NOT_FOUND)}
    )
    app.dependency_overrides[get_code_host_verifier] = lambda: fake

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/probe")

    assert response.json() == {
        "type": "FakeCodeHostVerifier",
        "outcome": "user_not_found",
    }
    assert fake.calls == ["octocat"]


# --- GitHubReaderDep (T-BE-02.05, spec 003 §8.2, plan P-12) ----------------


async def test_get_github_reader_returns_http_reader_on_the_shared_client():
    # spec 003 §8.2: the dependency wraps the process-wide client
    from app.api.dependencies import get_github_reader
    from app.integrations.github import HttpGitHubReader

    reader = get_github_reader()

    assert isinstance(reader, HttpGitHubReader)
    assert reader._client is get_http_client()


async def test_get_github_reader_returns_a_new_reader_on_every_call():
    # each use has its own last_rate_limit_remaining
    from app.api.dependencies import get_github_reader

    first = get_github_reader()
    second = get_github_reader()

    assert first is not second
    assert first._client is second._client


async def test_readers_from_the_dependency_do_not_share_last_rate_limit_remaining(
    monkeypatch,
):
    from app.api import dependencies
    from app.api.dependencies import get_github_reader

    monkeypatch.setenv("GITHUB_TOKEN", "ghp_test")
    remaining = iter(["11", "22"])

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"bio": "x"},
            headers={"x-ratelimit-remaining": next(remaining)},
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        monkeypatch.setattr(dependencies, "get_http_client", lambda: client)
        first = get_github_reader()
        second = get_github_reader()
        await first.get_bio("a")
        await second.get_bio("a")

    assert first.last_rate_limit_remaining == 11
    assert second.last_rate_limit_remaining == 22


async def test_get_github_reader_building_it_does_not_read_the_environment(
    monkeypatch,
):
    # like get_code_host_verifier: a bad setting must not fail at injection
    # (the shared client already exists, as in production after the first use)
    from app.api.dependencies import get_github_reader
    from app.integrations.code_hosts import get_http_client

    get_http_client()
    monkeypatch.setenv("CODE_HOST_VERIFY_TIMEOUT_SECONDS", "abc")
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)

    get_github_reader()


async def test_github_reader_dependency_uses_the_real_reader_without_override():
    # production path: the route receives an HttpGitHubReader
    from app.api.dependencies import GitHubReaderDep
    from app.integrations.github import HttpGitHubReader

    app = FastAPI()

    @app.get("/probe")
    async def probe(reader: GitHubReaderDep) -> dict[str, object]:
        return {"type": type(reader).__name__}

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/probe")

    assert response.json() == {"type": HttpGitHubReader.__name__}


async def test_dependency_override_replaces_github_reader_with_fake():
    # spec 003 §8.2: tests swap the reader via app.dependency_overrides
    from app.api.dependencies import GitHubReaderDep, get_github_reader
    from tests.fakes import FakeGitHubReader

    app = FastAPI()

    @app.get("/probe")
    async def probe(reader: GitHubReaderDep) -> dict[str, object]:
        return {"type": type(reader).__name__, "bio": await reader.get_bio("octocat")}

    fake = FakeGitHubReader(responses={("get_bio", "octocat"): "hola"})
    app.dependency_overrides[get_github_reader] = lambda: fake

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/probe")

    assert response.json() == {"type": "FakeGitHubReader", "bio": "hola"}
    assert fake.calls == [("get_bio", ("octocat",))]
