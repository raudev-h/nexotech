"""``on_application_created`` launches the analysis (T-BE-04.02).

Spec 003 §4, §6.1, §6.2, §14 · CA-F1-01-01; spec 002 §4 (a failing extension
point after the commit still gives ``201``). Goes through the real
``on_application_created`` (no monkeypatch of it) and the public endpoint of 002.
The autouse ``recording_launcher`` fixture stands in for the process launcher.
"""

import asyncio
import hashlib
import logging
import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import select

from app.models import Application
from app.models.enums import AnalysisStatus
from app.services import analysis_launcher
from app.services.analysis_launcher import AnalysisLauncher
from tests.helpers import OpeningRef, body, published_opening, stored, url

pytestmark = pytest.mark.anyio


@pytest.fixture
async def opening(db_session, recruiter, skills):
    job_opening = await published_opening(db_session, recruiter, skills)
    return OpeningRef(id=job_opening.id, title=job_opening.title)


async def test_create_with_github_account_launches_created_once_with_the_response_id(
    client,
    verifier,
    opening,
    recording_launcher,
):
    # spec 003 §4, §6.1 · CA-F1-01-01
    response = await client.post(url(opening.id), json=body())
    assert response.status_code == 201, response.text
    application_id = uuid.UUID(response.json()["application_id"])
    assert recording_launcher.launched == [(application_id, "created", None)]


async def test_created_application_with_account_is_pending(
    client,
    verifier,
    opening,
    db_session,
    recording_launcher,
):
    # spec 003 §6.1: pending when created with an account
    response = await client.post(url(opening.id), json=body())
    assert response.status_code == 201, response.text
    [saved] = await stored(db_session, opening.id)
    assert saved.analysis_status == AnalysisStatus.PENDING
    assert recording_launcher.launched[0][0] == saved.id


async def test_create_without_account_launches_nothing_and_is_not_applicable(
    client,
    verifier,
    opening,
    db_session,
    recording_launcher,
    skills,
):
    # spec 003 §4, §6.1
    response = await client.post(
        url(opening.id),
        json=body(
            github_username=None,
            repo_analysis_consent=False,
            declared_skill_ids=[str(skills["docker"])],
        ),
    )
    assert response.status_code == 201, response.text
    [saved] = await stored(db_session, opening.id)
    assert saved.analysis_status == AnalysisStatus.NOT_APPLICABLE
    assert recording_launcher.launched == []


async def test_empty_github_username_is_no_account_and_never_launches(
    client,
    verifier,
    opening,
    db_session,
    recording_launcher,
    skills,
):
    # edge: "" is normalized to no account
    response = await client.post(
        url(opening.id),
        json=body(github_username="", declared_skill_ids=[str(skills["docker"])]),
    )
    assert response.status_code == 201, response.text
    [saved] = await stored(db_session, opening.id)
    assert saved.analysis_status == AnalysisStatus.NOT_APPLICABLE
    assert recording_launcher.launched == []
    assert verifier.calls == []


@pytest.mark.parametrize("username", ["   ", "\t", "\n"])
async def test_whitespace_github_username_is_422_and_never_launches(
    client,
    verifier,
    opening,
    db_session,
    recording_launcher,
    skills,
    username,
):
    response = await client.post(
        url(opening.id),
        json=body(
            github_username=username,
            declared_skill_ids=[str(skills["docker"])],
        ),
    )
    assert response.status_code == 422, response.text
    assert await stored(db_session) == []
    assert recording_launcher.launched == []
    assert verifier.calls == []


async def test_padded_valid_username_is_422_and_never_launches(
    client,
    verifier,
    opening,
    db_session,
    recording_launcher,
):
    response = await client.post(
        url(opening.id), json=body(github_username=" octocat ")
    )
    assert response.status_code == 422, response.text
    assert await stored(db_session) == []
    assert recording_launcher.launched == []
    assert verifier.calls == []


async def test_duplicate_email_409_does_not_launch_again(
    client,
    verifier,
    opening,
    recording_launcher,
):
    first = await client.post(url(opening.id), json=body())
    assert first.status_code == 201
    assert len(recording_launcher.launched) == 1
    second = await client.post(url(opening.id), json=body())
    assert second.status_code == 409
    assert len(recording_launcher.launched) == 1


async def test_launch_happens_after_the_application_is_committed(
    client,
    verifier,
    opening,
    db_session,
    recording_launcher,
    monkeypatch,
):
    # spec 002 §4 "after the commit": no open transaction at the launch (it would
    # be open if the call went before the final commit); precedent in
    # test_applications_service.py.
    in_transaction: list[bool] = []
    real_launch = recording_launcher.launch

    def spy(*args, **kwargs):
        in_transaction.append(db_session.in_transaction())
        real_launch(*args, **kwargs)

    monkeypatch.setattr(recording_launcher, "launch", spy)
    response = await client.post(url(opening.id), json=body())
    assert response.status_code == 201, response.text
    assert in_transaction == [False]


async def test_response_does_not_wait_for_a_blocked_real_launcher(
    client,
    verifier,
    opening,
    monkeypatch,
):
    # spec 003 §6.2, RNF-BE-10: production wiring (real AnalysisLauncher); its
    # run blocks forever and the 201 still arrives.
    gate = asyncio.Event()
    started = asyncio.Event()

    async def blocked_run(application_id, started_at, reader, session_factory):
        started.set()
        await gate.wait()

    class FakeSession:
        async def commit(self):
            return None

    class FakeSessionContext:
        async def __aenter__(self):
            return FakeSession()

        async def __aexit__(self, *exc):
            return False

    async def claim(session, application_id, mode, now):
        return datetime.now(UTC)

    monkeypatch.setattr(
        analysis_launcher.applications_repository, "claim_for_analysis", claim
    )
    launcher = AnalysisLauncher(
        session_factory=lambda: FakeSessionContext(),
        reader_factory=lambda: object(),
        run=blocked_run,
    )
    monkeypatch.setattr(analysis_launcher, "get_analysis_launcher", lambda: launcher)
    try:
        response = await asyncio.wait_for(
            client.post(url(opening.id), json=body()), timeout=10
        )
        assert response.status_code == 201, response.text
        # The task was created and is still blocked when the response is in.
        await asyncio.wait_for(started.wait(), timeout=5)
        assert not gate.is_set()
    finally:
        gate.set()
        await launcher.shutdown()


async def test_failing_launch_still_returns_201_and_keeps_the_application(
    client,
    verifier,
    opening,
    db_session,
    recording_launcher,
    monkeypatch,
):
    # spec 002 §4, CA-B-07-12: an extension point that fails after the commit
    # gives 201 with the token.
    def boom(*args, **kwargs):
        raise RuntimeError("zq-launch-failure")

    monkeypatch.setattr(recording_launcher, "launch", boom)
    response = await client.post(url(opening.id), json=body())
    assert response.status_code == 201, response.text
    data = response.json()
    assert data["tracking_token"]
    [saved] = await stored(db_session, opening.id)
    assert str(saved.id) == data["application_id"]
    # Persisted: roll back and read again.
    await db_session.rollback()
    rows = (await db_session.scalars(select(Application))).all()
    assert [str(row.id) for row in rows] == [data["application_id"]]


async def test_failing_launch_is_logged_without_candidate_data(
    client,
    verifier,
    opening,
    recording_launcher,
    monkeypatch,
    caplog,
):
    # spec 003 §14, spec 002 §4
    def boom(*args, **kwargs):
        raise RuntimeError("zq-launch-failure")

    monkeypatch.setattr(recording_launcher, "launch", boom)
    caplog.set_level(logging.DEBUG)
    response = await client.post(
        url(opening.id),
        json=body(
            candidate_name="Zq Privada Nombre",
            candidate_email="zq.privado@example.com",
            github_username="zq-priv-gh",
        ),
    )
    assert response.status_code == 201, response.text
    token = response.json()["tracking_token"]
    errors = [
        r
        for r in caplog.records
        if r.name.startswith("app") and r.levelno >= logging.ERROR
    ]
    assert len(errors) == 1
    assert errors[0].exc_info is not None
    assert errors[0].exc_info[0] is RuntimeError
    assert response.json()["application_id"] in errors[0].getMessage()
    text = "\n".join(
        r.getMessage() + " " + logging.Formatter().format(r)
        for r in caplog.records
        if r.name.startswith("app")
    )
    for private in (
        token,
        hashlib.sha256(token.encode()).hexdigest(),
        "zq.privado@example.com",
        "Zq Privada Nombre",
        "zq-priv-gh",
    ):
        assert private not in text
