"""``claim_for_analysis`` (T-BE-03.01): the conditional UPDATE ... RETURNING that
reserves an analysis, spec 003 §6.1/§6.2, plan P-06 and §7.2.

``now`` is passed by the caller; it is far from the real clock so a value taken
from the database ``now()`` would be caught.
"""

import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.models.enums import AnalysisStatus
from app.repositories import applications as applications_repository
from tests.helpers import add_analysis_application

NOW = datetime(2030, 6, 1, 12, 0, tzinfo=UTC)
STUCK_AFTER = timedelta(minutes=5)


def _snapshot(application):
    return (
        application.analysis_status,
        application.analysis_started_at,
        application.analysis_finished_at,
        application.analysis_error,
        application.analysis_attempts,
    )


async def test_claim_created_reserves_a_pending_application(
    db_session, recruiter, skills
):
    # spec 003 §6.1, plan P-06
    application = await add_analysis_application(db_session, recruiter, skills)
    started_at = await applications_repository.claim_for_analysis(
        db_session, application.id, "created", NOW
    )
    assert started_at == NOW
    await db_session.refresh(application)
    assert application.analysis_status == AnalysisStatus.RUNNING
    assert application.analysis_started_at == NOW
    assert application.analysis_finished_at is None
    assert application.analysis_error is None
    assert application.analysis_attempts == 1


async def test_claim_created_uses_the_now_passed_by_the_caller(
    db_session, recruiter, skills
):
    # plan §7.2: signature claim_for_analysis(id, mode, now)
    application = await add_analysis_application(db_session, recruiter, skills)
    other = NOW + timedelta(days=3, seconds=7)
    assert await applications_repository.claim_for_analysis(
        db_session, application.id, "created", other
    ) == (other)
    await db_session.refresh(application)
    assert application.analysis_started_at == other


async def test_claim_created_adds_one_to_the_existing_attempts(
    db_session, recruiter, skills
):
    # spec 003 §6.2: attempts counts the starts
    application = await add_analysis_application(
        db_session, recruiter, skills, attempts=2
    )
    assert await applications_repository.claim_for_analysis(
        db_session, application.id, "created", NOW
    )
    await db_session.refresh(application)
    assert application.analysis_attempts == 3


@pytest.mark.parametrize(
    "status",
    [
        AnalysisStatus.RUNNING,
        AnalysisStatus.COMPLETED,
        AnalysisStatus.FAILED,
        AnalysisStatus.NOT_APPLICABLE,
    ],
)
async def test_claim_created_on_a_non_pending_application_returns_none_and_changes_nothing(
    db_session, recruiter, skills, status
):
    # spec 003 §6.1: created requires pending
    application = await add_analysis_application(
        db_session,
        recruiter,
        skills,
        status=status,
        started_at=NOW - timedelta(hours=2)
        if status != AnalysisStatus.NOT_APPLICABLE
        else None,
        attempts=1,
        github_username=None
        if status == AnalysisStatus.NOT_APPLICABLE
        else "lucia-dev",
    )
    before = _snapshot(application)
    assert (
        await applications_repository.claim_for_analysis(
            db_session, application.id, "created", NOW
        )
        is None
    )
    await db_session.refresh(application)
    assert _snapshot(application) == before


async def test_second_created_claim_of_the_same_row_returns_none(
    db_session, recruiter, skills
):
    # spec 003 §6.2: the second task finds it already claimed
    application = await add_analysis_application(db_session, recruiter, skills)
    assert (
        await applications_repository.claim_for_analysis(
            db_session, application.id, "created", NOW
        )
        == NOW
    )
    later = NOW + timedelta(seconds=30)
    assert (
        await applications_repository.claim_for_analysis(
            db_session, application.id, "created", later
        )
        is None
    )
    await db_session.refresh(application)
    assert application.analysis_started_at == NOW
    assert application.analysis_attempts == 1


async def test_claim_sweep_reclaims_a_stuck_running_application(
    db_session, recruiter, skills
):
    # spec 003 §6.2: running with analysis_started_at older than 5 minutes
    application = await add_analysis_application(
        db_session,
        recruiter,
        skills,
        status=AnalysisStatus.RUNNING,
        started_at=NOW - timedelta(minutes=6),
        attempts=1,
    )
    assert (
        await applications_repository.claim_for_analysis(
            db_session, application.id, "sweep", NOW
        )
        == NOW
    )
    await db_session.refresh(application)
    assert application.analysis_status == AnalysisStatus.RUNNING
    assert application.analysis_started_at == NOW
    assert application.analysis_finished_at is None
    assert application.analysis_error is None
    assert application.analysis_attempts == 2


async def test_claim_sweep_reclaims_a_stuck_pending_application(
    db_session, recruiter, skills
):
    # spec 003 §6.2: pending with created_at older than 5 minutes
    application = await add_analysis_application(
        db_session, recruiter, skills, created_at=NOW - timedelta(minutes=6)
    )
    assert (
        await applications_repository.claim_for_analysis(
            db_session, application.id, "sweep", NOW
        )
        == NOW
    )
    await db_session.refresh(application)
    assert application.analysis_status == AnalysisStatus.RUNNING
    assert application.analysis_started_at == NOW
    assert application.analysis_attempts == 1


async def test_claim_sweep_clears_finished_at_and_error_left_on_a_stuck_row(
    db_session, recruiter, skills
):
    # spec 003 §6.1: reclaiming clears finished_at and error. The CHECK only
    # allows an error on failed rows, so a running row with a leftover
    # finished_at is the reachable case.
    application = await add_analysis_application(
        db_session,
        recruiter,
        skills,
        status=AnalysisStatus.RUNNING,
        started_at=NOW - timedelta(minutes=10),
    )
    application.analysis_finished_at = NOW - timedelta(minutes=9)
    await db_session.flush()
    assert await applications_repository.claim_for_analysis(
        db_session, application.id, "sweep", NOW
    )
    await db_session.refresh(application)
    assert application.analysis_finished_at is None
    assert application.analysis_error is None


async def test_claim_sweep_ignores_a_recent_running_application(
    db_session, recruiter, skills
):
    application = await add_analysis_application(
        db_session,
        recruiter,
        skills,
        status=AnalysisStatus.RUNNING,
        started_at=NOW - timedelta(minutes=4),
        attempts=1,
    )
    before = _snapshot(application)
    assert (
        await applications_repository.claim_for_analysis(
            db_session, application.id, "sweep", NOW
        )
        is None
    )
    await db_session.refresh(application)
    assert _snapshot(application) == before


async def test_claim_sweep_judges_a_running_row_by_started_at_not_created_at(
    db_session, recruiter, skills
):
    # plan §7.2: the running condition uses started_at
    application = await add_analysis_application(
        db_session,
        recruiter,
        skills,
        status=AnalysisStatus.RUNNING,
        created_at=NOW - timedelta(hours=3),
        started_at=NOW - timedelta(minutes=1),
    )
    assert (
        await applications_repository.claim_for_analysis(
            db_session, application.id, "sweep", NOW
        )
        is None
    )


async def test_claim_sweep_ignores_a_recent_pending_application(
    db_session, recruiter, skills
):
    application = await add_analysis_application(
        db_session, recruiter, skills, created_at=NOW - timedelta(minutes=4)
    )
    assert (
        await applications_repository.claim_for_analysis(
            db_session, application.id, "sweep", NOW
        )
        is None
    )
    await db_session.refresh(application)
    assert application.analysis_status == AnalysisStatus.PENDING
    assert application.analysis_attempts == 0


@pytest.mark.parametrize(
    "status",
    [AnalysisStatus.COMPLETED, AnalysisStatus.FAILED, AnalysisStatus.NOT_APPLICABLE],
)
async def test_claim_sweep_ignores_finished_or_not_applicable_applications_even_if_old(
    db_session, recruiter, skills, status
):
    application = await add_analysis_application(
        db_session,
        recruiter,
        skills,
        status=status,
        created_at=NOW - timedelta(days=2),
        started_at=NOW - timedelta(days=2)
        if status != AnalysisStatus.NOT_APPLICABLE
        else None,
        github_username=None
        if status == AnalysisStatus.NOT_APPLICABLE
        else "lucia-dev",
    )
    before = _snapshot(application)
    assert (
        await applications_repository.claim_for_analysis(
            db_session, application.id, "sweep", NOW
        )
        is None
    )
    await db_session.refresh(application)
    assert _snapshot(application) == before


async def test_claim_sweep_running_exactly_five_minutes_old_is_not_stuck(
    db_session, recruiter, skills
):
    # plan §7.2: strict `<`, "more than 5 minutes" (spec 003 §6.2)
    application = await add_analysis_application(
        db_session,
        recruiter,
        skills,
        status=AnalysisStatus.RUNNING,
        started_at=NOW - STUCK_AFTER,
    )
    assert (
        await applications_repository.claim_for_analysis(
            db_session, application.id, "sweep", NOW
        )
        is None
    )


async def test_claim_sweep_running_just_over_five_minutes_old_is_stuck(
    db_session, recruiter, skills
):
    application = await add_analysis_application(
        db_session,
        recruiter,
        skills,
        status=AnalysisStatus.RUNNING,
        started_at=NOW - STUCK_AFTER - timedelta(seconds=1),
    )
    assert (
        await applications_repository.claim_for_analysis(
            db_session, application.id, "sweep", NOW
        )
        == NOW
    )


async def test_claim_sweep_pending_exactly_five_minutes_old_is_not_stuck(
    db_session, recruiter, skills
):
    application = await add_analysis_application(
        db_session, recruiter, skills, created_at=NOW - STUCK_AFTER
    )
    assert (
        await applications_repository.claim_for_analysis(
            db_session, application.id, "sweep", NOW
        )
        is None
    )


async def test_claim_sweep_pending_just_over_five_minutes_old_is_stuck(
    db_session, recruiter, skills
):
    application = await add_analysis_application(
        db_session,
        recruiter,
        skills,
        created_at=NOW - STUCK_AFTER - timedelta(seconds=1),
    )
    assert (
        await applications_repository.claim_for_analysis(
            db_session, application.id, "sweep", NOW
        )
        == NOW
    )


async def test_claim_sweep_twice_returns_none_the_second_time(
    db_session, recruiter, skills
):
    # the first claim leaves a fresh started_at, so it is no longer stuck
    application = await add_analysis_application(
        db_session, recruiter, skills, created_at=NOW - timedelta(minutes=30)
    )
    assert (
        await applications_repository.claim_for_analysis(
            db_session, application.id, "sweep", NOW
        )
        == NOW
    )
    assert (
        await applications_repository.claim_for_analysis(
            db_session, application.id, "sweep", NOW + timedelta(minutes=1)
        )
        is None
    )


@pytest.mark.parametrize("mode", ["created", "sweep"])
async def test_claim_of_an_unknown_id_returns_none(db_session, mode):
    assert (
        await applications_repository.claim_for_analysis(
            db_session, uuid.uuid4(), mode, NOW
        )
        is None
    )


async def test_claim_only_touches_the_requested_application(
    db_session, recruiter, skills
):
    first = await add_analysis_application(db_session, recruiter, skills)
    second = await add_analysis_application(db_session, recruiter, skills)
    assert await applications_repository.claim_for_analysis(
        db_session, first.id, "created", NOW
    )
    await db_session.refresh(second)
    assert second.analysis_status == AnalysisStatus.PENDING
    assert second.analysis_attempts == 0


@pytest.mark.parametrize("kind", ["running", "pending"])
@pytest.mark.parametrize("attempts", [3, 4])
async def test_claim_sweep_with_3_or_more_attempts_returns_none_and_changes_nothing(
    db_session, recruiter, skills, kind, attempts
):
    # spec 003 §6.2 cap; T-BE-03.01 review: a row waiting in the semaphore for
    # over 5 minutes must not pass the cap
    if kind == "running":
        application = await add_analysis_application(
            db_session,
            recruiter,
            skills,
            status=AnalysisStatus.RUNNING,
            started_at=NOW - timedelta(minutes=10),
            attempts=attempts,
        )
    else:
        application = await add_analysis_application(
            db_session,
            recruiter,
            skills,
            created_at=NOW - timedelta(minutes=10),
            attempts=attempts,
        )
    before = _snapshot(application)
    assert (
        await applications_repository.claim_for_analysis(
            db_session, application.id, "sweep", NOW
        )
        is None
    )
    await db_session.refresh(application)
    assert _snapshot(application) == before


@pytest.mark.parametrize("kind", ["running", "pending"])
async def test_claim_sweep_with_2_attempts_reclaims_and_reaches_3(
    db_session, recruiter, skills, kind
):
    if kind == "running":
        application = await add_analysis_application(
            db_session,
            recruiter,
            skills,
            status=AnalysisStatus.RUNNING,
            started_at=NOW - timedelta(minutes=10),
            attempts=2,
        )
    else:
        application = await add_analysis_application(
            db_session,
            recruiter,
            skills,
            created_at=NOW - timedelta(minutes=10),
            attempts=2,
        )
    assert (
        await applications_repository.claim_for_analysis(
            db_session, application.id, "sweep", NOW
        )
        == NOW
    )
    await db_session.refresh(application)
    assert application.analysis_attempts == 3
