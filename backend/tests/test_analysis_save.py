"""``save_analysis_result`` (T-BE-03.02): save with a check (fencing), spec 003
§6.1 "Al guardar", §6.3, §14, CA-F1-01-17, plan P-08.

Shape chosen by the test (the plan does not fix it)::

    await save_analysis_result(session_factory, application_id, started_at,
                               outcome, now) -> bool   # True if saved

    AnalysisOutcome(status: AnalysisStatus, error: AnalysisError | None = None,
                    evidence: Sequence[SkillEvidence] = ())

Everything uses ``committed_session_factory`` (real commits, one connection per
session): the service opens its own session and commits, and results are read
back with a fresh session.
"""

import logging
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import event, select
from sqlalchemy.exc import IntegrityError

from app.models import Application, Skill, SkillEvidence
from app.models.enums import AnalysisError, AnalysisStatus
from app.repositories import applications as applications_repository
from app.seed.loader import load_catalog, seed_catalog
from app.services import recruiters as recruiters_service
from app.services.analysis import AnalysisOutcome, save_analysis_result
from app.services.skill_detection import DetectedEvidence
from tests.conftest import RECRUITER_PASSWORD
from tests.helpers import add_application, detected, logged, published_opening

T1 = datetime(2030, 6, 1, 12, 0, 0, 123456, tzinfo=UTC)
T2 = T1 + timedelta(minutes=10)
SAVE_NOW = T2 + timedelta(minutes=1)
USERNAME = "zq-lucia-dev"
REPO = "zq-owner/zq-secret-repo"
PATH = "zq/secret/path/requirements.txt"
CANDIDATE_DATA = (
    USERNAME,
    REPO.lower(),
    PATH.lower(),
    "zq-secret-repo",
    "lucía",
    "example.com",
)


@pytest.fixture
async def seeded(committed_session_factory):
    """Committed application running since T1 (claimed for real), with one
    declared and one old detected evidence. Returns ids."""
    async with committed_session_factory() as session:
        recruiter = await recruiters_service.create_or_update(
            session,
            email="ana@example.com",
            full_name="Ana Pérez",
            password=RECRUITER_PASSWORD,
        )
        catalog = load_catalog()
        await seed_catalog(session, catalog)
        ids = {s.slug: s.id for s in (await session.scalars(select(Skill))).all()}
        opening = await published_opening(session, recruiter, ids)
        application = await add_application(
            session,
            opening.id,
            github_username=USERNAME,
            declared_skill_ids=[ids["fastapi"]],
        )
        session.add(
            detected(application.id, ids["python"], repo="zq-owner/old", path="old")
        )
        await session.flush()
        started = await applications_repository.claim_for_analysis(
            session, application.id, "created", T1
        )
        assert started == T1
        await session.commit()
        return {"id": application.id, "skills": ids}


async def _state(factory, application_id):
    async with factory() as session:
        application = await session.scalar(
            select(Application)
            .where(Application.id == application_id)
            .execution_options(populate_existing=True)
        )
        rows = (
            await session.scalars(
                select(SkillEvidence).where(
                    SkillEvidence.application_id == application_id
                )
            )
        ).all()
        return (
            (
                application.analysis_status,
                application.analysis_started_at,
                application.analysis_finished_at,
                application.analysis_error,
                application.analysis_attempts,
            ),
            sorted(
                (r.source.value, r.repository_full_name or "", r.file_path or "")
                for r in rows
            ),
        )


def found(slug, repo=REPO, path=PATH):
    return DetectedEvidence(
        skill_slug=slug,
        repository_full_name=repo,
        repository_url=f"https://github.com/{repo}",
        file_path=path,
        evidence_url=f"https://github.com/{repo}/blob/main/{path}",
        last_activity_at=T1,
    )


def _completed():
    return AnalysisOutcome(
        status=AnalysisStatus.COMPLETED,
        evidence=[found("python"), found("docker", path=None)],
    )


DECLARED = ("declared", "", "")


async def test_save_completed_replaces_detected_and_sets_result(
    committed_session_factory, seeded
):
    # spec 003 §6.1 (2), §6.3
    saved = await save_analysis_result(
        committed_session_factory,
        seeded["id"],
        T1,
        _completed(),
        SAVE_NOW,
    )
    assert saved is True
    # fresh session: it is really committed
    status, rows = await _state(committed_session_factory, seeded["id"])
    assert status == (AnalysisStatus.COMPLETED, T1, SAVE_NOW, None, 1)
    assert rows == sorted([DECLARED, ("detected", REPO, ""), ("detected", REPO, PATH)])


async def test_save_completed_with_zero_skills_is_valid_and_clears_old_detected(
    committed_session_factory, seeded
):
    # spec 003 §6.1 "completed ... puede no haber detectado ninguna"; falsy []
    saved = await save_analysis_result(
        committed_session_factory,
        seeded["id"],
        T1,
        AnalysisOutcome(status=AnalysisStatus.COMPLETED, evidence=[]),
        SAVE_NOW,
    )
    assert saved is True
    status, rows = await _state(committed_session_factory, seeded["id"])
    assert status[0] == AnalysisStatus.COMPLETED and status[2] == SAVE_NOW
    assert rows == [DECLARED]


@pytest.mark.parametrize("error", list(AnalysisError))
async def test_save_failed_sets_error_and_stores_no_detected_evidence(
    committed_session_factory, seeded, error
):
    # spec 003 §6.3 (Q4): a failed one saves no detected evidence, even if given
    saved = await save_analysis_result(
        committed_session_factory,
        seeded["id"],
        T1,
        AnalysisOutcome(
            status=AnalysisStatus.FAILED,
            error=error,
            evidence=[found("docker", path=None)],
        ),
        SAVE_NOW,
    )
    assert saved is True
    status, rows = await _state(committed_session_factory, seeded["id"])
    assert status == (AnalysisStatus.FAILED, T1, SAVE_NOW, error, 1)
    assert rows == [DECLARED]  # old detected deleted, none inserted


async def test_save_runs_in_a_single_commit(committed_session_factory, seeded):
    # spec 003 §6.1 H-14: one transaction
    commits = []
    session = committed_session_factory()
    engine = session.bind
    await session.close()
    listener = lambda conn: commits.append(1)
    event.listen(engine.sync_engine, "commit", listener)
    try:
        await save_analysis_result(
            committed_session_factory,
            seeded["id"],
            T1,
            _completed(),
            SAVE_NOW,
        )
    finally:
        event.remove(engine.sync_engine, "commit", listener)
    assert len(commits) == 1


async def test_failure_while_inserting_leaves_application_and_evidence_unchanged(
    committed_session_factory, seeded
):
    # spec 003 §6.1 H-14: all or nothing. Two identical rows break the unique
    # index on detected evidence.
    before = await _state(committed_session_factory, seeded["id"])
    twin = [found("docker"), found("docker")]
    with pytest.raises(IntegrityError):
        await save_analysis_result(
            committed_session_factory,
            seeded["id"],
            T1,
            AnalysisOutcome(status=AnalysisStatus.COMPLETED, evidence=twin),
            SAVE_NOW,
        )
    assert await _state(committed_session_factory, seeded["id"]) == before


async def test_save_with_another_started_at_is_discarded_and_logged_without_data(
    committed_session_factory, seeded, caplog
):
    # CA-F1-01-17, spec 003 §6.1 (1), §14
    before = await _state(committed_session_factory, seeded["id"])
    caplog.set_level(logging.DEBUG)
    saved = await save_analysis_result(
        committed_session_factory,
        seeded["id"],
        T1 - timedelta(seconds=1),
        _completed(),
        SAVE_NOW,
    )
    assert saved is False
    assert await _state(committed_session_factory, seeded["id"]) == before
    text = logged(caplog)
    assert str(seeded["id"]) in text
    for secret in CANDIDATE_DATA:
        assert secret not in text, secret
    assert any(r.levelno == logging.WARNING for r in caplog.records)


async def test_started_at_that_differs_by_a_microsecond_is_discarded(
    committed_session_factory, seeded
):
    # CA-F1-01-17: exact comparison
    before = await _state(committed_session_factory, seeded["id"])
    saved = await save_analysis_result(
        committed_session_factory,
        seeded["id"],
        T1 + timedelta(microseconds=1),
        AnalysisOutcome(status=AnalysisStatus.COMPLETED, evidence=[]),
        SAVE_NOW,
    )
    assert saved is False
    assert await _state(committed_session_factory, seeded["id"]) == before


@pytest.mark.parametrize(
    "other_status", [AnalysisStatus.COMPLETED, AnalysisStatus.FAILED]
)
async def test_save_when_status_is_not_running_is_discarded(
    committed_session_factory, seeded, caplog, other_status
):
    # spec 003 §6.1 (1): same started_at but no longer running
    async with committed_session_factory() as session:
        application = await session.get(Application, seeded["id"])
        application.analysis_status = other_status
        application.analysis_finished_at = T1 + timedelta(minutes=1)
        if other_status == AnalysisStatus.FAILED:
            application.analysis_error = AnalysisError.NETWORK_ERROR
        await session.commit()
    before = await _state(committed_session_factory, seeded["id"])
    caplog.set_level(logging.DEBUG)
    saved = await save_analysis_result(
        committed_session_factory,
        seeded["id"],
        T1,
        AnalysisOutcome(
            status=AnalysisStatus.FAILED, error=AnalysisError.UNEXPECTED_ERROR
        ),
        SAVE_NOW,
    )
    assert saved is False
    assert await _state(committed_session_factory, seeded["id"]) == before
    assert str(seeded["id"]) in logged(caplog)


async def test_late_save_of_first_claim_is_discarded_and_second_claim_is_saved(
    committed_session_factory, seeded
):
    # task case: claim twice (created, then sweep) and save the first one
    async with committed_session_factory() as session:
        second = await applications_repository.claim_for_analysis(
            session, seeded["id"], "sweep", T2
        )
        await session.commit()
    assert second == T2
    outcome_late = AnalysisOutcome(
        status=AnalysisStatus.FAILED, error=AnalysisError.NETWORK_ERROR
    )
    assert (
        await save_analysis_result(
            committed_session_factory, seeded["id"], T1, outcome_late, SAVE_NOW
        )
        is False
    )
    status, rows = await _state(committed_session_factory, seeded["id"])
    assert status == (AnalysisStatus.RUNNING, T2, None, None, 2)
    assert ("detected", "zq-owner/old", "old") in rows  # untouched

    assert (
        await save_analysis_result(
            committed_session_factory,
            seeded["id"],
            T2,
            _completed(),
            SAVE_NOW,
        )
        is True
    )
    status, rows = await _state(committed_session_factory, seeded["id"])
    assert status == (AnalysisStatus.COMPLETED, T2, SAVE_NOW, None, 2)
    assert ("detected", REPO, PATH) in rows


async def test_save_for_a_missing_application_returns_false_and_logs_no_data(
    committed_session_factory, seeded, caplog
):
    # defensive: the row may be gone (the opening deleted); nothing to save
    caplog.set_level(logging.DEBUG)
    missing = uuid.uuid4()
    saved = await save_analysis_result(
        committed_session_factory,
        missing,
        T1,
        _completed(),
        SAVE_NOW,
    )
    assert saved is False
    for secret in CANDIDATE_DATA:
        assert secret not in logged(caplog)


async def test_successful_save_logs_no_candidate_data(
    committed_session_factory, seeded, caplog
):
    # spec 003 §14 (also the savepoint-free production path)
    caplog.set_level(logging.DEBUG)
    await save_analysis_result(
        committed_session_factory,
        seeded["id"],
        T1,
        _completed(),
        SAVE_NOW,
    )
    text = logged(caplog)
    for secret in CANDIDATE_DATA:
        assert secret not in text, secret


async def test_saved_rows_have_application_id_source_and_provider(
    committed_session_factory, seeded
):
    # service builds the rows: fixed application_id, source and provider
    await save_analysis_result(
        committed_session_factory, seeded["id"], T1, _completed(), SAVE_NOW
    )
    async with committed_session_factory() as session:
        rows = (
            await session.scalars(
                select(SkillEvidence).where(SkillEvidence.source == "detected")
            )
        ).all()
    assert {r.skill_id for r in rows} == {
        seeded["skills"]["python"],
        seeded["skills"]["docker"],
    }
    for row in rows:
        assert row.application_id == seeded["id"]
        assert row.source.value == "detected"
        assert row.provider.value == "github"
        assert row.last_activity_at == T1


async def test_unknown_skill_slug_is_skipped_and_logged_without_data(
    committed_session_factory, seeded, caplog
):
    # spec 003 §7.4: only catalog skills are stored
    caplog.set_level(logging.DEBUG)
    outcome = AnalysisOutcome(
        status=AnalysisStatus.COMPLETED,
        evidence=[found("python"), found("zq-not-in-catalog", path="other")],
    )
    assert await save_analysis_result(
        committed_session_factory, seeded["id"], T1, outcome, SAVE_NOW
    )
    _, rows = await _state(committed_session_factory, seeded["id"])
    assert rows == sorted([DECLARED, ("detected", REPO, PATH)])
    assert str(seeded["id"]) in logged(caplog)
    for secret in CANDIDATE_DATA:
        assert secret not in logged(caplog), secret
