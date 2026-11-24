"""``fail_exhausted_stuck``, ``list_stuck_ids`` and ``sweep_stuck_analyses``
(T-BE-04.03): spec 003 §6.2 (sweep, cap of 3 starts, 20 per pass), plan P-07
and §7.2. ``now`` is passed by the caller and is far from the real clock.
"""

import logging
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.models import Application
from app.models.enums import AnalysisError, AnalysisStatus
from app.repositories import applications as applications_repository
from app.services import analysis as analysis_service
from app.services import applications as applications_service
from app.services import recruiters as recruiters_service
from tests.conftest import RECRUITER_PASSWORD
from tests.helpers import (
    add_analysis_application,
    add_application,
    create,
    seed_published_opening,
)

NOW = datetime(2030, 6, 1, 12, 0, tzinfo=UTC)
STUCK_AFTER = timedelta(minutes=5)
OLD = timedelta(minutes=30)


def _snapshot(application):
    return (
        application.analysis_status,
        application.analysis_started_at,
        application.analysis_finished_at,
        application.analysis_error,
        application.analysis_attempts,
    )


async def _stuck_running(db_session, recruiter, skills, attempts, **kw):
    return await add_analysis_application(
        db_session,
        recruiter,
        skills,
        status=AnalysisStatus.RUNNING,
        started_at=NOW - OLD,
        attempts=attempts,
        **kw,
    )


async def _stuck_pending(db_session, recruiter, skills, attempts, **kw):
    kw.setdefault("created_at", NOW - OLD)
    return await add_analysis_application(
        db_session, recruiter, skills, attempts=attempts, **kw
    )


# ---------------------------------------------------------------- fail_exhausted_stuck


@pytest.mark.parametrize("attempts", [3, 4])
@pytest.mark.parametrize("kind", ["running", "pending"])
async def test_fail_exhausted_stuck_marks_a_stuck_application_with_3_or_more_attempts_failed(
    db_session, recruiter, skills, kind, attempts
):
    # spec 003 §6.2, CA-F1-01-15
    make = _stuck_running if kind == "running" else _stuck_pending
    application = await make(db_session, recruiter, skills, attempts)
    count = await applications_repository.fail_exhausted_stuck(db_session, NOW)
    assert count == 1
    await db_session.refresh(application)
    assert application.analysis_status == AnalysisStatus.FAILED
    assert application.analysis_error == AnalysisError.UNEXPECTED_ERROR
    assert application.analysis_finished_at == NOW


async def test_fail_exhausted_stuck_uses_the_now_passed_by_the_caller(
    db_session, recruiter, skills
):
    application = await _stuck_running(db_session, recruiter, skills, 3)
    other = NOW + timedelta(days=2, seconds=9)
    await applications_repository.fail_exhausted_stuck(db_session, other)
    await db_session.refresh(application)
    assert application.analysis_finished_at == other


async def test_fail_exhausted_stuck_returns_how_many_it_marked(
    db_session, recruiter, skills
):
    await _stuck_running(db_session, recruiter, skills, 3)
    await _stuck_pending(db_session, recruiter, skills, 3)
    await _stuck_running(db_session, recruiter, skills, 1)
    assert await applications_repository.fail_exhausted_stuck(db_session, NOW) == 2


async def test_fail_exhausted_stuck_with_nothing_to_do_returns_zero(
    db_session, recruiter, skills
):
    assert await applications_repository.fail_exhausted_stuck(db_session, NOW) == 0


@pytest.mark.parametrize("attempts", [0, 1, 2])
@pytest.mark.parametrize("kind", ["running", "pending"])
async def test_fail_exhausted_stuck_leaves_a_stuck_application_with_fewer_than_3_attempts(
    db_session, recruiter, skills, kind, attempts
):
    # spec 003 §6.2: 2 is still retried; 0 is a falsy count
    make = _stuck_running if kind == "running" else _stuck_pending
    application = await make(db_session, recruiter, skills, attempts)
    before = _snapshot(application)
    assert await applications_repository.fail_exhausted_stuck(db_session, NOW) == 0
    await db_session.refresh(application)
    assert _snapshot(application) == before


@pytest.mark.parametrize("kind", ["running", "pending"])
async def test_fail_exhausted_stuck_leaves_a_recent_application_even_with_3_attempts(
    db_session, recruiter, skills, kind
):
    if kind == "running":
        application = await add_analysis_application(
            db_session,
            recruiter,
            skills,
            status=AnalysisStatus.RUNNING,
            started_at=NOW - timedelta(minutes=4),
            attempts=3,
        )
    else:
        application = await add_analysis_application(
            db_session,
            recruiter,
            skills,
            created_at=NOW - timedelta(minutes=4),
            attempts=3,
        )
    before = _snapshot(application)
    assert await applications_repository.fail_exhausted_stuck(db_session, NOW) == 0
    await db_session.refresh(application)
    assert _snapshot(application) == before


@pytest.mark.parametrize(
    "status",
    [AnalysisStatus.COMPLETED, AnalysisStatus.FAILED, AnalysisStatus.NOT_APPLICABLE],
)
async def test_fail_exhausted_stuck_ignores_finished_or_not_applicable_even_if_old_with_3_attempts(
    db_session, recruiter, skills, status
):
    na = status == AnalysisStatus.NOT_APPLICABLE
    application = await add_analysis_application(
        db_session,
        recruiter,
        skills,
        status=status,
        created_at=NOW - timedelta(days=2),
        started_at=None if na else NOW - timedelta(days=2),
        attempts=3,
        github_username=None if na else "lucia-dev",
    )
    before = _snapshot(application)
    assert await applications_repository.fail_exhausted_stuck(db_session, NOW) == 0
    await db_session.refresh(application)
    assert _snapshot(application) == before


@pytest.mark.parametrize("kind", ["running", "pending"])
async def test_fail_exhausted_stuck_exactly_five_minutes_old_is_not_stuck(
    db_session, recruiter, skills, kind
):
    # plan §7.2: strict `<`
    if kind == "running":
        application = await add_analysis_application(
            db_session,
            recruiter,
            skills,
            status=AnalysisStatus.RUNNING,
            started_at=NOW - STUCK_AFTER,
            attempts=3,
        )
    else:
        application = await add_analysis_application(
            db_session, recruiter, skills, created_at=NOW - STUCK_AFTER, attempts=3
        )
    assert await applications_repository.fail_exhausted_stuck(db_session, NOW) == 0
    await db_session.refresh(application)
    assert application.analysis_status != AnalysisStatus.FAILED


@pytest.mark.parametrize("kind", ["running", "pending"])
async def test_fail_exhausted_stuck_just_over_five_minutes_old_is_stuck(
    db_session, recruiter, skills, kind
):
    over = NOW - STUCK_AFTER - timedelta(seconds=1)
    if kind == "running":
        application = await add_analysis_application(
            db_session,
            recruiter,
            skills,
            status=AnalysisStatus.RUNNING,
            started_at=over,
            attempts=3,
        )
    else:
        application = await add_analysis_application(
            db_session, recruiter, skills, created_at=over, attempts=3
        )
    assert await applications_repository.fail_exhausted_stuck(db_session, NOW) == 1
    await db_session.refresh(application)
    assert application.analysis_status == AnalysisStatus.FAILED


async def test_fail_exhausted_stuck_judges_a_running_row_by_started_at_not_created_at(
    db_session, recruiter, skills
):
    application = await add_analysis_application(
        db_session,
        recruiter,
        skills,
        status=AnalysisStatus.RUNNING,
        created_at=NOW - timedelta(hours=3),
        started_at=NOW - timedelta(minutes=1),
        attempts=3,
    )
    assert await applications_repository.fail_exhausted_stuck(db_session, NOW) == 0
    await db_session.refresh(application)
    assert application.analysis_status == AnalysisStatus.RUNNING


async def test_fail_exhausted_stuck_does_not_commit(db_session, recruiter, skills):
    # The caller owns the transaction (plan §7.2): a rollback undoes it.
    application = await _stuck_running(db_session, recruiter, skills, 3)
    await db_session.commit()  # savepoint of the fixture: row is now in the outer tx
    application_id = application.id  # the rollback expires the loaded object
    await applications_repository.fail_exhausted_stuck(db_session, NOW)
    await db_session.rollback()
    row = await db_session.get(Application, application_id, populate_existing=True)
    assert row.analysis_status == AnalysisStatus.RUNNING


# ---------------------------------------------------------------- list_stuck_ids


@pytest.mark.parametrize("attempts", [0, 1, 2])
@pytest.mark.parametrize("kind", ["running", "pending"])
async def test_list_stuck_ids_returns_a_stuck_application_with_fewer_than_3_attempts(
    db_session, recruiter, skills, kind, attempts
):
    # spec 003 §6.2: 0 (falsy) and 2 (edge) come out
    make = _stuck_running if kind == "running" else _stuck_pending
    application = await make(db_session, recruiter, skills, attempts)
    assert await applications_repository.list_stuck_ids(db_session, NOW) == [
        application.id
    ]


@pytest.mark.parametrize("kind", ["running", "pending"])
async def test_list_stuck_ids_does_not_return_a_stuck_application_with_3_attempts(
    db_session, recruiter, skills, kind
):
    make = _stuck_running if kind == "running" else _stuck_pending
    await make(db_session, recruiter, skills, 3)
    assert await applications_repository.list_stuck_ids(db_session, NOW) == []


async def test_list_stuck_ids_returns_a_list_of_uuids(db_session, recruiter, skills):
    await _stuck_running(db_session, recruiter, skills, 1)
    ids = await applications_repository.list_stuck_ids(db_session, NOW)
    assert isinstance(ids, list)
    assert all(isinstance(i, uuid.UUID) for i in ids)


async def test_list_stuck_ids_with_nothing_stuck_returns_an_empty_list(
    db_session, recruiter, skills
):
    assert await applications_repository.list_stuck_ids(db_session, NOW) == []


async def test_list_stuck_ids_skips_recent_finished_and_not_applicable_applications(
    db_session, recruiter, skills
):
    await add_analysis_application(
        db_session,
        recruiter,
        skills,
        status=AnalysisStatus.RUNNING,
        started_at=NOW - timedelta(minutes=4),
    )
    await add_analysis_application(
        db_session, recruiter, skills, created_at=NOW - timedelta(minutes=4)
    )
    for status in (AnalysisStatus.COMPLETED, AnalysisStatus.FAILED):
        await add_analysis_application(
            db_session,
            recruiter,
            skills,
            status=status,
            created_at=NOW - timedelta(days=2),
            started_at=NOW - timedelta(days=2),
        )
    await add_analysis_application(
        db_session,
        recruiter,
        skills,
        status=AnalysisStatus.NOT_APPLICABLE,
        created_at=NOW - timedelta(days=2),
        github_username=None,
    )
    assert await applications_repository.list_stuck_ids(db_session, NOW) == []


@pytest.mark.parametrize("kind", ["running", "pending"])
async def test_list_stuck_ids_five_minutes_exactly_is_not_stuck_and_one_second_more_is(
    db_session, recruiter, skills, kind
):
    # plan §7.2: strict `<`
    if kind == "running":
        edge = await add_analysis_application(
            db_session,
            recruiter,
            skills,
            status=AnalysisStatus.RUNNING,
            started_at=NOW - STUCK_AFTER,
        )
        over = await add_analysis_application(
            db_session,
            recruiter,
            skills,
            status=AnalysisStatus.RUNNING,
            started_at=NOW - STUCK_AFTER - timedelta(seconds=1),
        )
    else:
        edge = await add_analysis_application(
            db_session, recruiter, skills, created_at=NOW - STUCK_AFTER
        )
        over = await add_analysis_application(
            db_session,
            recruiter,
            skills,
            created_at=NOW - STUCK_AFTER - timedelta(seconds=1),
        )
    ids = await applications_repository.list_stuck_ids(db_session, NOW)
    assert ids == [over.id]
    assert edge.id not in ids


async def test_list_stuck_ids_orders_by_created_at_oldest_first(
    db_session, recruiter, skills
):
    opening = await create(db_session, recruiter, skills)
    newest = await _stuck_pending(
        db_session,
        recruiter,
        skills,
        0,
        opening=opening,
        created_at=NOW - timedelta(minutes=10),
    )
    oldest = await _stuck_pending(
        db_session,
        recruiter,
        skills,
        0,
        opening=opening,
        created_at=NOW - timedelta(hours=5),
    )
    middle = await _stuck_pending(
        db_session,
        recruiter,
        skills,
        0,
        opening=opening,
        created_at=NOW - timedelta(hours=1),
    )
    assert await applications_repository.list_stuck_ids(db_session, NOW) == [
        oldest.id,
        middle.id,
        newest.id,
    ]


async def test_list_stuck_ids_orders_running_and_pending_together_by_created_at(
    db_session, recruiter, skills
):
    opening = await create(db_session, recruiter, skills)
    running = await _stuck_running(
        db_session,
        recruiter,
        skills,
        1,
        opening=opening,
        created_at=NOW - timedelta(hours=2),
    )
    pending = await _stuck_pending(
        db_session,
        recruiter,
        skills,
        0,
        opening=opening,
        created_at=NOW - timedelta(hours=3),
    )
    assert await applications_repository.list_stuck_ids(db_session, NOW) == [
        pending.id,
        running.id,
    ]


async def test_list_stuck_ids_returns_at_most_20_oldest_by_default(
    db_session, recruiter, skills
):
    # spec 003 §6.2: 20 per pass
    opening = await create(db_session, recruiter, skills)
    made = [
        await _stuck_pending(
            db_session,
            recruiter,
            skills,
            0,
            opening=opening,
            created_at=NOW - timedelta(hours=30) + timedelta(minutes=i),
        )
        for i in range(21)
    ]
    ids = await applications_repository.list_stuck_ids(db_session, NOW)
    assert ids == [a.id for a in made[:20]]


async def test_list_stuck_ids_with_exactly_20_returns_all_20(
    db_session, recruiter, skills
):
    opening = await create(db_session, recruiter, skills)
    for i in range(20):
        await _stuck_pending(
            db_session,
            recruiter,
            skills,
            0,
            opening=opening,
            created_at=NOW - timedelta(hours=30) + timedelta(minutes=i),
        )
    assert len(await applications_repository.list_stuck_ids(db_session, NOW)) == 20


async def test_list_stuck_ids_honours_a_smaller_limit(db_session, recruiter, skills):
    opening = await create(db_session, recruiter, skills)
    for i in range(3):
        await _stuck_pending(
            db_session,
            recruiter,
            skills,
            0,
            opening=opening,
            created_at=NOW - timedelta(hours=30) + timedelta(minutes=i),
        )
    assert (
        len(await applications_repository.list_stuck_ids(db_session, NOW, limit=2)) == 2
    )


async def test_list_stuck_ids_does_not_return_what_fail_exhausted_stuck_just_marked(
    db_session, recruiter, skills
):
    # plan P-07: first mark the exhausted, then list
    await _stuck_running(db_session, recruiter, skills, 3)
    retry = await _stuck_running(db_session, recruiter, skills, 2)
    await applications_repository.fail_exhausted_stuck(db_session, NOW)
    assert await applications_repository.list_stuck_ids(db_session, NOW) == [retry.id]


async def test_list_stuck_ids_does_not_change_the_rows(db_session, recruiter, skills):
    application = await _stuck_running(db_session, recruiter, skills, 1)
    before = _snapshot(application)
    await applications_repository.list_stuck_ids(db_session, NOW)
    await db_session.refresh(application)
    assert _snapshot(application) == before


# ---------------------------------------------------------------- sweep_stuck_analyses


async def test_sweep_stuck_analyses_fails_the_exhausted_and_returns_the_retryable_ids(
    db_session, recruiter, skills
):
    # spec 003 §6.2, CA-F1-01-15
    opening = await create(db_session, recruiter, skills)
    exhausted = await _stuck_running(db_session, recruiter, skills, 3, opening=opening)
    retry_running = await _stuck_running(
        db_session,
        recruiter,
        skills,
        1,
        opening=opening,
        created_at=NOW - timedelta(hours=2),
    )
    retry_pending = await _stuck_pending(
        db_session,
        recruiter,
        skills,
        0,
        opening=opening,
        created_at=NOW - timedelta(hours=3),
    )
    ids = await analysis_service.sweep_stuck_analyses(db_session, NOW)
    assert ids == [retry_pending.id, retry_running.id]
    await db_session.refresh(exhausted)
    assert exhausted.analysis_status == AnalysisStatus.FAILED
    assert exhausted.analysis_error == AnalysisError.UNEXPECTED_ERROR
    assert exhausted.analysis_finished_at == NOW


async def test_sweep_stuck_analyses_does_not_claim_the_returned_ones(
    db_session, recruiter, skills
):
    # claiming is the launcher's job (mode=sweep); the sweep only lists
    application = await _stuck_running(db_session, recruiter, skills, 1)
    before = _snapshot(application)
    await analysis_service.sweep_stuck_analyses(db_session, NOW)
    await db_session.refresh(application)
    assert _snapshot(application) == before


async def test_sweep_stuck_analyses_with_nothing_stuck_returns_an_empty_list(
    db_session, recruiter, skills
):
    assert await analysis_service.sweep_stuck_analyses(db_session, NOW) == []


async def test_sweep_stuck_analyses_returns_at_most_20_ids(
    db_session, recruiter, skills
):
    opening = await create(db_session, recruiter, skills)
    for i in range(21):
        await _stuck_pending(
            db_session,
            recruiter,
            skills,
            0,
            opening=opening,
            created_at=NOW - timedelta(hours=30) + timedelta(minutes=i),
        )
    assert len(await analysis_service.sweep_stuck_analyses(db_session, NOW)) == 20


async def test_sweep_stuck_analyses_does_not_call_on_analysis_saved(
    db_session, recruiter, skills, monkeypatch
):
    # Orchestrator decision: the exhausted never saved evidence, nothing to score
    calls = []

    async def spy(session, application_id):
        calls.append(application_id)

    monkeypatch.setattr(applications_service, "on_analysis_saved", spy)
    await _stuck_running(db_session, recruiter, skills, 3)
    await analysis_service.sweep_stuck_analyses(db_session, NOW)
    assert calls == []


async def test_sweep_stuck_analyses_logs_one_warning_with_the_failed_count(
    db_session, recruiter, skills, caplog
):
    # only counts, and only when something was marked failed
    caplog.set_level(logging.DEBUG, logger="app.services.analysis")
    await analysis_service.sweep_stuck_analyses(db_session, NOW)
    assert [r for r in caplog.records if r.name == "app.services.analysis"] == []
    await _stuck_running(db_session, recruiter, skills, 3)
    await analysis_service.sweep_stuck_analyses(db_session, NOW)
    records = [r for r in caplog.records if r.name == "app.services.analysis"]
    assert len(records) == 1
    assert records[0].levelno == logging.WARNING
    assert "count=1" in records[0].getMessage()


async def test_sweep_stuck_analyses_commits_the_failures(committed_session_factory):
    # savepoint + autoflush hide a missing commit: read with a fresh session
    async with committed_session_factory() as session:
        await recruiters_service.create_or_update(
            session,
            email="ana@example.com",
            full_name="Ana Pérez",
            password=RECRUITER_PASSWORD,
        )
        opening, _ = await seed_published_opening(session)
        exhausted = await add_application(
            session, opening.id, email="a@example.com", github_username="lucia-dev"
        )
        retry = await add_application(
            session, opening.id, email="b@example.com", github_username="lucia-dev"
        )
        for application, attempts in ((exhausted, 3), (retry, 1)):
            application.analysis_status = AnalysisStatus.RUNNING
            application.analysis_started_at = NOW - OLD
            application.analysis_attempts = attempts
        await session.commit()
        exhausted_id, retry_id = exhausted.id, retry.id

    async with committed_session_factory() as session:
        ids = await analysis_service.sweep_stuck_analyses(session, NOW)
    assert ids == [retry_id]

    async with committed_session_factory() as fresh:
        row = (
            await fresh.scalars(
                select(Application).where(Application.id == exhausted_id)
            )
        ).one()
        assert row.analysis_status == AnalysisStatus.FAILED
        assert row.analysis_error == AnalysisError.UNEXPECTED_ERROR
        assert row.analysis_finished_at == NOW
        other = (
            await fresh.scalars(select(Application).where(Application.id == retry_id))
        ).one()
        assert other.analysis_status == AnalysisStatus.RUNNING


async def test_sweep_ids_can_be_claimed_with_mode_sweep_and_exhausted_cannot(
    db_session, recruiter, skills
):
    # production wiring: what the sweep returns is exactly what the claim accepts
    exhausted = await _stuck_pending(db_session, recruiter, skills, 3)
    retry = await _stuck_pending(db_session, recruiter, skills, 2)
    ids = await analysis_service.sweep_stuck_analyses(db_session, NOW)
    assert ids == [retry.id]
    assert (
        await applications_repository.claim_for_analysis(
            db_session, retry.id, "sweep", NOW
        )
        == NOW
    )
    assert (
        await applications_repository.claim_for_analysis(
            db_session, exhausted.id, "sweep", NOW
        )
        is None
    )


async def test_sweep_stuck_analyses_logs_carry_no_candidate_data(
    db_session, recruiter, skills, debug_logging, caplog
):
    # spec 003 §14: numbers and ids only
    application = await _stuck_running(db_session, recruiter, skills, 3)
    await _stuck_running(db_session, recruiter, skills, 1)
    application.github_username = "zq-secret-user"
    await db_session.flush()
    await analysis_service.sweep_stuck_analyses(db_session, NOW)
    text = caplog.text
    for secret in ("zq-secret-user", "lucia-dev", "Lucía", "@example.com"):
        assert secret not in text
