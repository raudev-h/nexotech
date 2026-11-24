"""Fase 9 of spec 003 (T-BE-09.02, T-BE-09.03, T-BE-09.04).

T-BE-09.01 (relaunch at once, CA-F1-01-14) is covered by
``test_recruiter_applications_relaunch.py::
test_two_simultaneous_relaunches_give_202_and_409_and_launch_once``.

Real commits, one connection per session (``committed_*``). Only GitHub is a
double, or the real ``HttpGitHubReader`` over ``MockTransport`` in the log tests.
"""

import asyncio
import logging
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import select

from app.api.dependencies import get_github_reader
from app.integrations.github import HttpGitHubReader, new_github_reader
from app.main import app
from app.models import Application
from app.models.enums import AnalysisError, AnalysisStatus
from app.repositories import applications as applications_repository
from app.services import analysis as analysis_service
from app.services import recruiters as recruiters_service
from tests.conftest import RECRUITER_PASSWORD
from tests.fakes import FakeGitHubReader
from tests.helpers import (
    API,
    USERNAME,
    add_application,
    body,
    logged,
    race,
    run,
    seed_published_opening,
    state,
)

NOW = datetime(2030, 6, 1, 12, 0, tzinfo=UTC)
OLD = timedelta(minutes=30)
TOKEN = "ghp_zq-phase9-secret-token"
SECRET_BIO = "zq-phase9-secret-bio"
PATH = "/v1/applications/tracking/ownership-verification"
OWNER = "zq-phase9-owner"


# --- T-BE-09.02: sweep in two instances (CA-F1-01-16) ---------------------------


async def test_two_sweeps_at_once_claim_each_stuck_analysis_only_once(
    committed_session_factory,
):
    # spec 003 §6.2 · CA-F1-01-16: sweep + claim(mode="sweep") from two sessions
    async with committed_session_factory() as session:
        await recruiters_service.create_or_update(
            session,
            email="ana@example.com",
            full_name="Ana Pérez",
            password=RECRUITER_PASSWORD,
        )
        opening, _ = await seed_published_opening(session)
        ids = []
        for index in range(6):
            application = await add_application(
                session,
                opening.id,
                email=f"stuck{index}@example.com",
                github_username=f"zq-stuck-{index}",
            )
            application.analysis_status = AnalysisStatus.RUNNING
            application.analysis_started_at = NOW - OLD
            application.analysis_attempts = 1
            ids.append(application.id)
        await session.commit()

    async def instance() -> list:
        """One instance: sweep, then claim every id the sweep returned."""
        async with committed_session_factory() as session:
            swept = await analysis_service.sweep_stuck_analyses(session, NOW)
        claimed = []
        for application_id in swept:
            async with committed_session_factory() as session:
                started = await applications_repository.claim_for_analysis(
                    session, application_id, "sweep", NOW
                )
                await session.commit()
            if started is not None:
                claimed.append(application_id)
        return claimed

    first, second = await race(instance(), instance())
    assert sorted(first + second) == sorted(ids)  # each exactly once, none lost
    assert set(first).isdisjoint(second)
    async with committed_session_factory() as session:
        rows = (await session.scalars(select(Application))).all()
    assert {r.analysis_attempts for r in rows} == {2}  # one start counted per row
    assert {r.analysis_started_at for r in rows} == {NOW}  # claimed by a sweep


async def test_two_simultaneous_sweep_claims_of_the_same_row_give_one_winner(
    committed_session_factory,
):
    # spec 003 §6.2 · CA-F1-01-16: both instances got the same id from the sweep
    async with committed_session_factory() as session:
        await recruiters_service.create_or_update(
            session,
            email="ana@example.com",
            full_name="Ana Pérez",
            password=RECRUITER_PASSWORD,
        )
        opening, _ = await seed_published_opening(session)
        rows = []
        for index in range(8):
            application = await add_application(
                session,
                opening.id,
                email=f"claim{index}@example.com",
                github_username="zq-claim-user",
            )
            application.analysis_status = AnalysisStatus.PENDING
            application.created_at = NOW - OLD
            rows.append(application.id)
        await session.commit()

    async def claim(application_id):
        async with committed_session_factory() as session:
            started = await applications_repository.claim_for_analysis(
                session, application_id, "sweep", NOW
            )
            await session.commit()
            return started

    for application_id in rows:
        results = await race(claim(application_id), claim(application_id))
        assert sorted(r is None for r in results) == [False, True]
        async with committed_session_factory() as session:
            row = await session.get(Application, application_id)
            assert row.analysis_attempts == 1


# --- T-BE-09.03: verify at once (CA-F1-06-08) -----------------------------------


class BarrierReader(FakeGitHubReader):
    """Holds both bio reads until the two requests are inside (the double)."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.barrier = asyncio.Barrier(2)

    async def get_bio(self, username):
        await asyncio.wait_for(self.barrier.wait(), timeout=10)
        return await super().get_bio(username)


async def test_two_simultaneous_verifications_keep_the_date_of_the_first(
    committed_client,
    committed_opening,
    committed_session_factory,
    verifier,
    monkeypatch,
):
    # spec 003 §8.2 · CA-F1-06-08: the first verification wins, neither is a 500
    reader = BarrierReader()
    app.dependency_overrides[get_github_reader] = lambda: reader
    # Completion order of the UPDATE: the loser waits for the winner's commit.
    finished: list[datetime] = []
    original = applications_repository.verify_ownership

    async def spy(session, application_id, now):
        await original(session, application_id, now)
        finished.append(now)

    monkeypatch.setattr(applications_repository, "verify_ownership", spy)
    try:
        created = await committed_client.post(
            committed_opening["url"], json=body(github_username=USERNAME)
        )
        assert created.status_code == 201, created.text
        candidate = created.json()
        reader.responses[("get_bio", USERNAME)] = (
            f"hola {candidate['ownership_challenge_code']}"
        )
        headers = {"X-Tracking-Token": candidate["tracking_token"]}
        responses = await race(
            committed_client.post(PATH, headers=headers),
            committed_client.post(PATH, headers=headers),
        )
    finally:
        app.dependency_overrides.pop(get_github_reader, None)
    assert [r.status_code for r in responses] == [200, 200], [r.text for r in responses]
    assert {r.json()["ownership_check"]["result"] for r in responses} == {"verified"}
    assert {
        r.json()["verified_profile"]["account"]["ownership_status"] for r in responses
    } == {"verified"}
    assert len(reader.calls) == 2  # both really read the bio together
    assert len(finished) == 2
    async with committed_session_factory() as session:
        saved = (await session.scalars(select(Application))).one()
        assert saved.github_ownership_verified_at == finished[0]
        assert finished[0] != finished[1]


# --- T-BE-09.04: logs without candidate data (CA-API-39, CA-F1-06-10, §14) ------


def _repos_json():
    return [
        {
            "full_name": API.full_name,
            "html_url": API.url,
            "default_branch": "main",
            "pushed_at": "2030-05-01T09:30:00Z",
            "fork": False,
            "archived": False,
            "owner": {"login": USERNAME},
        }
    ]


def _failing_handler(status, headers=None):
    """Valid up to the repo tree, then ``status`` there; bodies echo the secrets."""
    echo = {"message": f"{USERNAME} {API.full_name} requirements.txt {TOKEN}"}

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/rate_limit":
            return httpx.Response(
                200, json={"resources": {"core": {"remaining": 4000}}}
            )
        if path == f"/users/{USERNAME}/repos":
            return httpx.Response(200, json=_repos_json())
        if path == "/graphql":
            return httpx.Response(
                200, json={"data": {"user": {"pinnedItems": {"nodes": []}}}}
            )
        if path.endswith("/languages"):
            return httpx.Response(200, json={"Python": 800})
        return httpx.Response(status, json=echo, headers=headers)

    return handler


@pytest.mark.parametrize(
    ("status", "headers", "error"),
    [
        (503, None, AnalysisError.NETWORK_ERROR),
        (401, None, AnalysisError.UNEXPECTED_ERROR),
        (403, {"x-ratelimit-remaining": "0"}, AnalysisError.RATE_LIMITED),
    ],
)
async def test_failed_analysis_through_the_real_reader_logs_no_candidate_data(
    claimed_application, monkeypatch, debug_logging, caplog, status, headers, error
):
    # spec 003 §14 · CA-API-39: httpx/httpcore logs included (real client)
    monkeypatch.setenv("GITHUB_TOKEN", TOKEN)
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(_failing_handler(status, headers))
    ) as client:
        await run(claimed_application, HttpGitHubReader(client))
    assert (await state(claimed_application))[:2] == (AnalysisStatus.FAILED, error)
    text = logged(caplog)
    assert str(claimed_application["id"]) in text
    for secret in (
        USERNAME,
        API.full_name,
        "zq-lucia-dev/",
        "requirements.txt",
        "github.com",
        "api.github.com",
        TOKEN,
    ):
        assert secret.lower() not in text, secret


def _bio_handler(bio):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == f"/users/{OWNER}"
        return httpx.Response(200, json={"login": OWNER, "bio": bio})

    return handler


@pytest.mark.parametrize("outcome", ["verified", "code_not_found"])
async def test_verification_through_the_real_reader_logs_no_candidate_data(
    committed_client,
    committed_opening,
    verifier,
    monkeypatch,
    debug_logging,
    caplog,
    outcome,
):
    # spec 003 §14 · CA-F1-06-10, CA-API-39: real HttpGitHubReader, httpx logs
    monkeypatch.setenv("GITHUB_TOKEN", TOKEN)
    created = await committed_client.post(
        committed_opening["url"], json=body(github_username=OWNER)
    )
    assert created.status_code == 201, created.text
    candidate = created.json()
    code = candidate["ownership_challenge_code"]
    bio = f"{SECRET_BIO} {code}" if outcome == "verified" else SECRET_BIO
    http = httpx.AsyncClient(
        transport=httpx.MockTransport(_bio_handler(bio)),
        base_url="https://api.github.com",
    )
    app.dependency_overrides[get_github_reader] = lambda: new_github_reader(http)
    try:
        response = await committed_client.post(
            PATH, headers={"X-Tracking-Token": candidate["tracking_token"]}
        )
    finally:
        app.dependency_overrides.pop(get_github_reader, None)
        await http.aclose()
    assert response.status_code == 200, response.text
    assert response.json()["ownership_check"] == {"result": outcome}
    assert caplog.records  # the capture really ran at DEBUG
    text = logged(caplog)
    for secret in (SECRET_BIO, code, OWNER, TOKEN, candidate["tracking_token"]):
        assert secret.lower() not in text, secret
    assert logging.getLogger("httpx").level == logging.WARNING
