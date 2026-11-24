"""Verifying the account does not touch the fit cache (T-BE-02.04).

Spec 004 §6 (Q-09); CA-F3-01-13; spec 003 §8.2. The score only depends on the
evidence and the declared skills, never on the ownership state. Real routes and
database (``committed_client``); only GitHub is a double. State is read with a
fresh session, so a write that only lives in the request session would show up.
"""

# ruff: noqa: F811
import pytest
from sqlalchemy import select, update

from app.api.dependencies import get_github_reader
from app.core.security import hash_session_token
from app.main import app
from app.models import Application
from app.services import fit_scores
from tests.fakes import FakeGitHubReader
from tests.helpers import USERNAME
from tests.test_fit_on_analysis_saved import (  # noqa: F401  (fixtures and helpers)
    SAVE_NOW,
    STRONG_FASTAPI_WEAK_DOCKER,
    application,
    cache,
    save,
    snapshot,
    thresholds_env,
)

PATH = "/v1/applications/tracking/ownership-verification"
TOKEN = "zq-tracking-token-for-fit"


@pytest.fixture
def reader():
    fake = FakeGitHubReader()
    app.dependency_overrides[get_github_reader] = lambda: fake
    try:
        yield fake
    finally:
        app.dependency_overrides.pop(get_github_reader, None)


async def set_token_and_bio(application, reader):
    async with application["factory"]() as session:
        await session.execute(
            update(Application)
            .where(Application.id == application["id"])
            .values(tracking_token_hash=hash_session_token(TOKEN))
        )
        await session.commit()
        code = await session.scalar(
            select(Application.ownership_challenge_code).where(
                Application.id == application["id"]
            )
        )
    reader.responses[("get_bio", USERNAME)] = f"hello {code}"


async def verified_at(application):
    async with application["factory"]() as session:
        return await session.scalar(
            select(Application.github_ownership_verified_at)
            .where(Application.id == application["id"])
            .execution_options(populate_existing=True)
        )


# spec 004 §6 (Q-09), CA-F3-01-13
async def test_verifying_the_account_after_a_saved_analysis_keeps_the_fit_cache(
    committed_client,
    application,
    reader,
):
    await save(application, STRONG_FASTAPI_WEAK_DOCKER)
    before = await snapshot(application)
    assert cache(before)[0] is not None and cache(before)[2] == SAVE_NOW
    assert await verified_at(application) is None
    await set_token_and_bio(application, reader)

    response = await committed_client.post(PATH, headers={"X-Tracking-Token": TOKEN})

    assert response.status_code == 200, response.text
    assert await verified_at(application) is not None  # it did verify and commit
    after = await snapshot(application)
    assert cache(after) == cache(before)  # fit_score, covers, fit_computed_at
    assert after == before


# spec 004 §6 (Q-09): the ownership path does not call recompute_fit at all
async def test_verifying_the_account_does_not_recompute_the_fit(
    committed_client,
    application,
    reader,
    monkeypatch,
):
    await save(application, STRONG_FASTAPI_WEAK_DOCKER)
    await set_token_and_bio(application, reader)
    calls = []

    async def spy(*args, **kwargs):
        calls.append(args)

    monkeypatch.setattr(fit_scores, "recompute_fit", spy)

    response = await committed_client.post(PATH, headers={"X-Tracking-Token": TOKEN})

    assert response.status_code == 200, response.text
    # The success branch was reached: otherwise ``calls == []`` proves nothing.
    assert await verified_at(application) is not None
    assert calls == []
