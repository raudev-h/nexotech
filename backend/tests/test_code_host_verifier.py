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
from app.models.enums import CodeHostingProvider
from tests.fakes import FakeCodeHostVerifier


@pytest.fixture(autouse=True)
async def _reset_client():
    """Never share the process-wide client between tests."""
    yield
    await close_http_client()


def _client(requests: list[httpx.Request]) -> httpx.AsyncClient:
    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.host == "api.github.com":
            return httpx.Response(200, json={"type": "User", "login": "Octocat"})
        return httpx.Response(200, json=[{"username": "tanuki", "state": "active"}])

    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


async def test_github_provider_is_checked_on_github(monkeypatch):
    # spec 002 §6.1
    monkeypatch.setenv("GITHUB_TOKEN", "ghp_test")
    requests: list[httpx.Request] = []
    async with _client(requests) as client:
        verifier = HttpCodeHostVerifier(client=client)
        result = await verifier.verify(CodeHostingProvider.GITHUB, "octocat")

    assert [r.url.host for r in requests] == ["api.github.com"]
    assert result == AccountCheck(AccountCheckOutcome.VALID, "Octocat")


async def test_gitlab_provider_is_checked_on_gitlab(monkeypatch):
    # spec 002 §6.1
    monkeypatch.delenv("GITLAB_BASE_URL", raising=False)
    requests: list[httpx.Request] = []
    async with _client(requests) as client:
        verifier = HttpCodeHostVerifier(client=client)
        result = await verifier.verify(CodeHostingProvider.GITLAB, "tanuki")

    assert [r.url.host for r in requests] == ["gitlab.com"]
    assert result.outcome is AccountCheckOutcome.VALID


async def test_string_provider_values_are_dispatched_too(monkeypatch):
    # spec 002 §6.1: CodeHostingProvider is a StrEnum, "github" equals GITHUB
    monkeypatch.setenv("GITHUB_TOKEN", "ghp_test")
    requests: list[httpx.Request] = []
    async with _client(requests) as client:
        verifier = HttpCodeHostVerifier(client=client)
        await verifier.verify("github", "octocat")  # type: ignore[arg-type]

    assert [r.url.host for r in requests] == ["api.github.com"]


async def test_without_client_the_shared_one_is_resolved_on_verify(monkeypatch):
    # spec 002 §6.1: production path, no client given
    monkeypatch.setenv("GITHUB_TOKEN", "ghp_test")
    requests: list[httpx.Request] = []
    verifier = HttpCodeHostVerifier()
    assert get_http_client.cache_info().currsize == 0

    async with _client(requests) as client:
        monkeypatch.setattr(code_hosts, "get_http_client", lambda: client)
        result = await verifier.verify(CodeHostingProvider.GITHUB, "octocat")

    assert [r.url.host for r in requests] == ["api.github.com"]
    assert result.outcome is AccountCheckOutcome.VALID


async def test_unsupported_provider_raises_value_error():
    async with _client([]) as client:
        verifier = HttpCodeHostVerifier(client=client)
        with pytest.raises(ValueError):
            await verifier.verify("bitbucket", "x")  # type: ignore[arg-type]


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
        check = await verifier.verify(CodeHostingProvider.GITHUB, "octocat")
        return {"type": type(verifier).__name__, "outcome": check.outcome.value}

    fake = FakeCodeHostVerifier(
        results={
            (CodeHostingProvider.GITHUB, "octocat"): AccountCheck(
                AccountCheckOutcome.USER_NOT_FOUND
            )
        }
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
    assert fake.calls == [(CodeHostingProvider.GITHUB, "octocat")]
