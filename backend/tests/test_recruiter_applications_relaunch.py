"""``POST /v1/recruiter/applications/{id}/analysis`` (T-BE-06.01, T-BE-06.02).

Spec 003 §6.1, §6.4, §11, §12; CA-F1-01-12, CA-F1-01-13, CA-F1-01-14,
CA-API-36; plan P-06, §7.2.

The claim is made by the endpoint itself (plan P-06): the response is the detail
already in ``running`` and the launcher receives ``("relaunch", started_at)``
after the ``commit``. Tests that need real commits (persistence, concurrency)
use the ``committed_*`` fixtures; the rest use ``client`` + ``db_session``.
"""

import logging
import uuid
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from sqlalchemy import event, select, update
from sqlalchemy.orm import Session

from app.models import Application
from app.models.enums import AnalysisError, AnalysisStatus
from app.models.enums import ApplicationStage as Stage
from tests.helpers import (
    DETAIL_KEYS,
    MISSING_ID,
    add_analysis_application,
    add_application,
    logged,
    published_opening,
    race,
    seed_published_opening,
)

ITERATIONS = 8
NOT_RELAUNCHABLE = [
    AnalysisStatus.PENDING,
    AnalysisStatus.RUNNING,
    AnalysisStatus.COMPLETED,
    AnalysisStatus.NOT_APPLICABLE,
]


def relaunch_url(application_id) -> str:
    return f"/v1/recruiter/applications/{application_id}/analysis"


async def make_row(db_session, recruiter, skills, status, **kwargs):
    """Committed (savepoint) application in ``status``; ``not_applicable`` has
    no account (table CHECK)."""
    if status == AnalysisStatus.NOT_APPLICABLE:
        kwargs["github_username"] = None
    row = await add_analysis_application(
        db_session, recruiter, skills, status=status, **kwargs
    )
    await db_session.commit()
    return row.id


async def stored(db_session, application_id):
    db_session.expire_all()
    return (
        await db_session.execute(
            select(
                Application.analysis_status,
                Application.analysis_error,
                Application.analysis_started_at,
                Application.analysis_finished_at,
                Application.analysis_attempts,
            ).where(Application.id == application_id)
        )
    ).one()


# --- 202 ----------------------------------------------------------------------------


async def test_relaunch_a_failed_analysis_returns_202_with_the_detail_in_running(
    client, auth_headers, db_session, recruiter, skills
):
    # spec 003 §6.4 · CA-F1-01-12 · CA-API-36
    row_id = await make_row(
        db_session, recruiter, skills, AnalysisStatus.FAILED, attempts=3
    )
    response = await client.post(relaunch_url(row_id), headers=auth_headers)
    assert response.status_code == 202, response.text
    data = response.json()
    assert set(data) == DETAIL_KEYS
    assert data["id"] == str(row_id)
    assert data["analysis_status"] == "running"
    assert data["analysis_error"] is None
    assert data["analysis_finished_at"] is None
    assert response.headers.get_list("Cache-Control") == ["no-store"]


async def test_relaunch_returns_the_same_fit_as_the_detail(
    client, auth_headers, db_session, recruiter, skills
):
    # spec 004 §8.2: the relaunch response shares ApplicationDetail, fit included
    row_id = await make_row(
        db_session, recruiter, skills, AnalysisStatus.FAILED, attempts=3
    )
    await db_session.execute(
        update(Application)
        .where(Application.id == row_id)
        .values(
            fit_score=Decimal("50.00"),
            covers_all_required_skills=False,
            fit_computed_at=datetime(2026, 11, 1, 10, 0, tzinfo=UTC),
        )
    )
    await db_session.commit()
    detail = await client.get(
        f"/v1/recruiter/applications/{row_id}", headers=auth_headers
    )
    response = await client.post(relaunch_url(row_id), headers=auth_headers)
    assert response.status_code == 202, response.text
    assert detail.json()["fit"] is not None
    assert response.json()["fit"] == detail.json()["fit"]


async def test_relaunch_claims_the_row_and_restarts_the_attempts(
    client, auth_headers, db_session, recruiter, skills
):
    # spec 003 §6.4, §6.1: attempts back to 0, then the claim adds 1
    row_id = await make_row(
        db_session, recruiter, skills, AnalysisStatus.FAILED, attempts=3
    )
    response = await client.post(relaunch_url(row_id), headers=auth_headers)
    assert response.status_code == 202, response.text
    status, error, started_at, finished_at, attempts = await stored(db_session, row_id)
    assert status == AnalysisStatus.RUNNING
    assert error is None
    assert finished_at is None
    assert started_at is not None
    assert attempts == 1


async def test_relaunch_a_failed_analysis_with_zero_attempts_still_works(
    client, auth_headers, db_session, recruiter, skills
):
    # edge: attempts == 0 is falsy but a valid value
    row_id = await make_row(
        db_session, recruiter, skills, AnalysisStatus.FAILED, attempts=0
    )
    response = await client.post(relaunch_url(row_id), headers=auth_headers)
    assert response.status_code == 202, response.text
    assert (await stored(db_session, row_id)).analysis_attempts == 1


@pytest.mark.parametrize(
    "stage",
    [Stage.RECEIVED, Stage.IN_REVIEW, Stage.INTERVIEW, Stage.OFFER, Stage.REJECTED],
)
async def test_relaunch_works_in_every_stage_of_the_application(
    client, auth_headers, db_session, recruiter, skills, stage
):
    # spec 003 §6.4: "en cualquier etapa de la postulación"
    opening = await published_opening(db_session, recruiter, skills)
    row = await add_application(
        db_session, opening.id, github_username="lucia-dev", stage=stage
    )
    row.analysis_status = AnalysisStatus.FAILED
    row.analysis_error = AnalysisError.NETWORK_ERROR
    row.analysis_finished_at = row.created_at
    await db_session.commit()
    response = await client.post(relaunch_url(row.id), headers=auth_headers)
    assert response.status_code == 202, response.text
    assert response.json()["stage"] == stage.value
    assert response.json()["analysis_status"] == "running"


async def test_relaunch_launches_the_task_with_the_claimed_started_at(
    client, auth_headers, db_session, recruiter, skills, recording_launcher
):
    # spec 003 §6.4, plan P-06: launch(id, mode=relaunch, started_at)
    row_id = await make_row(db_session, recruiter, skills, AnalysisStatus.FAILED)
    response = await client.post(relaunch_url(row_id), headers=auth_headers)
    assert response.status_code == 202, response.text
    started_at = (await stored(db_session, row_id)).analysis_started_at
    assert recording_launcher.launched == [(row_id, "relaunch", started_at)]


# --- 409 ----------------------------------------------------------------------------


@pytest.mark.parametrize("status", NOT_RELAUNCHABLE)
async def test_relaunch_of_a_non_failed_analysis_is_409_and_changes_nothing(
    client, auth_headers, db_session, recruiter, skills, recording_launcher, status
):
    # spec 003 §6.4 · CA-F1-01-13
    row_id = await make_row(db_session, recruiter, skills, status, attempts=2)
    before = tuple(await stored(db_session, row_id))
    response = await client.post(relaunch_url(row_id), headers=auth_headers)
    assert response.status_code == 409
    assert response.json()["code"] == "analysis_not_relaunchable"
    assert tuple(await stored(db_session, row_id)) == before
    assert recording_launcher.launched == []


# --- 404 ----------------------------------------------------------------------------


@pytest.mark.parametrize("application_id", [MISSING_ID, "not-a-uuid", "0"])
async def test_relaunch_of_a_missing_or_malformed_id_is_404(
    client, auth_headers, recording_launcher, application_id
):
    # spec 003 §6.4 · CA-API-36
    response = await client.post(relaunch_url(application_id), headers=auth_headers)
    assert response.status_code == 404
    assert response.json()["code"] == "application_not_found"
    assert recording_launcher.launched == []


# --- 401 ----------------------------------------------------------------------------
# Without a session the parametrized test in test_job_openings.py covers the route
# (its count goes from 11 to 12).


async def test_relaunch_without_a_session_is_401_and_changes_nothing(
    client, db_session, recruiter, skills, recording_launcher
):
    # spec 003 §11 · CA-API-36
    row_id = await make_row(db_session, recruiter, skills, AnalysisStatus.FAILED)
    before = tuple(await stored(db_session, row_id))
    response = await client.post(relaunch_url(row_id))
    assert response.status_code == 401
    assert response.json()["code"] == "authentication_required"
    assert tuple(await stored(db_session, row_id)) == before
    assert recording_launcher.launched == []


async def test_relaunch_with_an_invalid_token_is_401(
    client, db_session, recruiter, skills, recording_launcher
):
    row_id = await make_row(db_session, recruiter, skills, AnalysisStatus.FAILED)
    response = await client.post(
        relaunch_url(row_id), headers={"Authorization": "Bearer not-a-real-token"}
    )
    assert response.status_code == 401
    assert recording_launcher.launched == []


# --- logs ---------------------------------------------------------------------------


async def test_relaunch_logs_nothing_about_the_candidate(
    client, auth_headers, db_session, recruiter, skills, caplog
):
    # spec 003 §14
    row_id = await make_row(db_session, recruiter, skills, AnalysisStatus.FAILED)
    caplog.set_level(logging.DEBUG)
    response = await client.post(relaunch_url(row_id), headers=auth_headers)
    assert response.status_code == 202, response.text
    text = logged(caplog)
    for secret in ("lucia-dev", "lucia", "gómez", "@example.com"):
        assert secret not in text


async def test_relaunch_still_202_when_the_launcher_fails_after_the_commit(
    client, auth_headers, db_session, recruiter, skills, recording_launcher, caplog
):
    # spec 003 §6.2, §14: the claim is already saved, so a launcher failure is
    # logged (id only) and the sweep recovers the row; never a 500.
    row_id = await make_row(
        db_session, recruiter, skills, AnalysisStatus.FAILED, attempts=2
    )

    def failing_launch(*args, **kwargs):
        raise RuntimeError("launcher down")

    recording_launcher.launch = failing_launch
    caplog.set_level(logging.DEBUG)
    response = await client.post(relaunch_url(row_id), headers=auth_headers)
    assert response.status_code == 202, response.text
    assert response.json()["analysis_status"] == "running"
    status, _, started_at, _, attempts = await stored(db_session, row_id)
    assert status == AnalysisStatus.RUNNING
    assert started_at is not None
    assert attempts == 1
    text = logged(caplog)
    assert str(row_id) in text
    for secret in ("lucia-dev", "lucia", "gómez", "@example.com"):
        assert secret not in text


# --- real commits -------------------------------------------------------------------


async def seed_failed(factory, count=1, status=AnalysisStatus.FAILED):
    async with factory() as session:
        opening, _ = await seed_published_opening(session)
        ids = []
        for index in range(count):
            row = await add_analysis_application(
                session, None, None, status=status, attempts=3, opening=opening
            )
            ids.append(row.id)
        await session.commit()
    return ids


async def read_row(factory, application_id):
    async with factory() as session:
        row = await session.get(Application, application_id, populate_existing=True)
        return (row.analysis_status, row.analysis_started_at, row.analysis_attempts)


async def test_relaunch_persists_the_claim_with_a_real_commit(
    committed_client, committed_auth_headers, committed_session_factory
):
    # spec 003 §6.4: the claim survives the request (a missing commit is hidden
    # by the savepoints of db_session)
    (row_id,) = await seed_failed(committed_session_factory)
    response = await committed_client.post(
        relaunch_url(row_id), headers=committed_auth_headers
    )
    assert response.status_code == 202, response.text
    status, started_at, attempts = await read_row(committed_session_factory, row_id)
    assert status == AnalysisStatus.RUNNING
    assert started_at is not None
    assert attempts == 1


async def test_relaunch_launches_only_after_the_commit(
    committed_client,
    committed_auth_headers,
    committed_session_factory,
    recording_launcher,
):
    # spec 003 §6.4, plan P-06: the task must find the claim already visible
    (row_id,) = await seed_failed(committed_session_factory)
    events: list[str] = []
    original = recording_launcher.launch

    def spy_launch(*args, **kwargs):
        events.append("launch")
        return original(*args, **kwargs)

    def spy_commit(session):
        events.append("commit")

    recording_launcher.launch = spy_launch
    event.listen(Session, "after_commit", spy_commit)
    try:
        response = await committed_client.post(
            relaunch_url(row_id), headers=committed_auth_headers
        )
    finally:
        event.remove(Session, "after_commit", spy_commit)
    assert response.status_code == 202, response.text
    assert events.count("launch") == 1
    assert "commit" in events
    assert events.index("commit") < events.index("launch")
    started_at = (await read_row(committed_session_factory, row_id))[1]
    assert recording_launcher.launched == [(row_id, "relaunch", started_at)]


async def test_two_simultaneous_relaunches_give_202_and_409_and_launch_once(
    committed_client,
    committed_auth_headers,
    committed_session_factory,
    recording_launcher,
):
    # spec 003 §6.4 · CA-F1-01-14 (row locked with FOR UPDATE), never 500
    ids = await seed_failed(committed_session_factory, ITERATIONS)
    for row_id in ids:
        responses = await race(
            committed_client.post(relaunch_url(row_id), headers=committed_auth_headers),
            committed_client.post(relaunch_url(row_id), headers=committed_auth_headers),
        )
        assert sorted(r.status_code for r in responses) == [202, 409], [
            r.text for r in responses
        ]
        loser = next(r for r in responses if r.status_code == 409)
        assert loser.json()["code"] == "analysis_not_relaunchable"
        assert (await read_row(committed_session_factory, row_id))[2] == 1
    assert sorted(entry[0] for entry in recording_launcher.launched) == sorted(ids)
    assert {entry[1] for entry in recording_launcher.launched} == {"relaunch"}


async def test_relaunching_a_row_twice_in_a_row_gives_202_then_409(
    committed_client, committed_auth_headers, committed_session_factory
):
    # spec 003 §6.4: after the first claim the row is running
    (row_id,) = await seed_failed(committed_session_factory)
    first = await committed_client.post(
        relaunch_url(row_id), headers=committed_auth_headers
    )
    second = await committed_client.post(
        relaunch_url(row_id), headers=committed_auth_headers
    )
    assert (first.status_code, second.status_code) == (202, 409)
    assert uuid.UUID(first.json()["id"]) == row_id
