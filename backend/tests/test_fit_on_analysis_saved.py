"""The fit cache is recomputed when an analysis is saved (T-BE-02.03):
spec 004 §7.2 (table of callers), §9, §13.2; CA-F3-01-11, CA-F3-01-12; spec 003
§4, §6.1, §14, CA-F1-01-02, CA-F1-01-20.

The real hook ``applications.on_analysis_saved`` is used (spec 003 already calls
it); the only double is ``fit_scores.recompute_fit``, patched through its
module where a test needs it to fail or to be observed. State is always read
back with a fresh session of ``committed_session_factory``, so a missing commit
or a write that only lives in the save session shows up.

Demo opening: FastAPI and PostgreSQL required, Docker preferred (max 7); the
application declares FastAPI only. Settings: 2 repositories, 12 months.
"""

import logging
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select, update
from sqlalchemy.exc import SQLAlchemyError

from app.models import Application, Skill, SkillEvidence
from app.models.enums import AnalysisError, AnalysisStatus
from app.services import fit_scores
from app.services.analysis import AnalysisOutcome, save_analysis_result
from app.services.skill_detection import DetectedEvidence
from tests.helpers import (
    USERNAME,
    HookedReader,
    api_reader,
    detected,
    logged,
    reclaim,
    run,
)

T0 = datetime(2030, 6, 1, 12, 0, 0, 123456, tzinfo=UTC)
SAVE_NOW = T0 + timedelta(minutes=10, microseconds=654321)
LATER_NOW = SAVE_NOW + timedelta(hours=1, microseconds=7)
DECLARED_ONLY = Decimal("10.71")  # FastAPI declared: 0.75 / 7
OLD_CACHE = (Decimal("12.34"), True, T0 - timedelta(days=1))

pytestmark = pytest.mark.usefixtures("clean_analysis_settings")

SECRETS = (
    USERNAME,
    "zq-owner",
    "zq-secret-repo",
    "requirements.txt",
    "github.com",
    "example.com",
    "lucía",
    "lucia@",
)


@pytest.fixture(autouse=True)
def thresholds_env(monkeypatch, clean_analysis_settings):
    monkeypatch.setenv("EVIDENCE_STRONG_MIN_REPOSITORIES", "2")
    monkeypatch.setenv("EVIDENCE_RECENT_ACTIVITY_MONTHS", "12")


def found(slug, repo, path="requirements.txt"):
    return DetectedEvidence(
        skill_slug=slug,
        repository_full_name=repo,
        repository_url=f"https://github.com/{repo}",
        file_path=path,
        evidence_url=f"https://github.com/{repo}/blob/main/{path}",
        last_activity_at=T0,
    )


def completed(*evidence):
    return AnalysisOutcome(status=AnalysisStatus.COMPLETED, evidence=list(evidence))


FAILED = AnalysisOutcome(
    status=AnalysisStatus.FAILED, error=AnalysisError.NETWORK_ERROR
)
# FastAPI strong (2 repositories, recent) and Docker weak (1): (3 + 0.5) / 7
STRONG_FASTAPI_WEAK_DOCKER = completed(
    found("fastapi", "zq-owner/zq-secret-repo"),
    found("fastapi", "zq-owner/zq-other-repo"),
    found("docker", "zq-owner/zq-secret-repo", path="Dockerfile"),
)


async def snapshot(application):
    """Everything the save may change, read from a fresh session."""
    async with application["factory"]() as session:
        row = (
            await session.execute(
                select(
                    Application.analysis_status,
                    Application.analysis_error,
                    Application.analysis_finished_at,
                    Application.fit_score,
                    Application.covers_all_required_skills,
                    Application.fit_computed_at,
                )
                .where(Application.id == application["id"])
                .execution_options(populate_existing=True)
            )
        ).one()
        evidence = sorted(
            (
                await session.execute(
                    select(
                        Skill.slug,
                        SkillEvidence.source,
                        SkillEvidence.repository_full_name,
                        SkillEvidence.file_path,
                    )
                    .join(Skill, Skill.id == SkillEvidence.skill_id)
                    .where(SkillEvidence.application_id == application["id"])
                )
            ).all(),
            key=lambda r: (r[0], r[1].value, r[2] or "", r[3] or ""),
        )
    return tuple(row), [tuple(r) for r in evidence]


def cache(snap):
    row = snap[0]
    return row[3], row[4], row[5]


@pytest.fixture
async def application(claimed_application):
    """The claimed application with an old detected row (Python) and a stale
    cache, so that "unchanged" and "recomputed" can be told apart."""
    async with claimed_application["factory"]() as session:
        skills = {s.slug: s.id for s in (await session.scalars(select(Skill))).all()}
        session.add(
            detected(
                claimed_application["id"],
                skills["python"],
                repo="zq-owner/zq-old",
                path="old",
            )
        )
        await session.execute(
            update(Application)
            .where(Application.id == claimed_application["id"])
            .values(
                fit_score=OLD_CACHE[0],
                covers_all_required_skills=OLD_CACHE[1],
                fit_computed_at=OLD_CACHE[2],
            )
        )
        await session.commit()
    return claimed_application


async def save(application, outcome, now=SAVE_NOW, started=None):
    return await save_analysis_result(
        application["factory"],
        application["id"],
        started or application["started"],
        outcome,
        now,
    )


# --- the cache follows the saved result (CA-F3-01-11) -------------------------------


async def test_completed_save_stores_the_score_of_the_detected_evidence(application):
    # spec 004 CA-F3-01-11; the cache is committed with the save
    assert await save(application, STRONG_FASTAPI_WEAK_DOCKER) is True

    snap = await snapshot(application)
    assert snap[0][0] == AnalysisStatus.COMPLETED
    assert cache(snap) == (Decimal("50.00"), False, SAVE_NOW)


async def test_completed_save_sets_fit_computed_at_to_analysis_finished_at(
    application,
):
    # spec 004 CA-F3-01-11, §7.2 "no puede quedar antes o después"
    await save(application, STRONG_FASTAPI_WEAK_DOCKER)

    finished, computed_at = (
        (await snapshot(application))[0][2],
        cache(await snapshot(application))[2],
    )
    assert finished == SAVE_NOW
    assert computed_at == finished


async def test_completed_save_replaces_the_stale_cache_even_with_no_detections(
    application,
):
    # completed with no evidence: the old detected row is deleted, only declared
    # counts; falsy-looking inputs must not skip the recompute
    await save(application, completed())

    snap = await snapshot(application)
    assert snap[0][0] == AnalysisStatus.COMPLETED
    assert cache(snap) == (DECLARED_ONLY, False, SAVE_NOW)


async def test_failed_save_after_a_completed_one_drops_to_the_declared_only_score(
    application,
):
    # spec 004 CA-F3-01-11 "failed tras completed"
    await save(application, STRONG_FASTAPI_WEAK_DOCKER)
    assert cache(await snapshot(application))[0] == Decimal("50.00")

    again = await reclaim(application)
    assert await save(application, FAILED, now=LATER_NOW, started=again["started"])

    snap = await snapshot(application)
    assert snap[0][0] == AnalysisStatus.FAILED
    assert [r[1].value for r in snap[1]] == ["declared"]
    assert cache(snap) == (DECLARED_ONLY, False, LATER_NOW)
    assert snap[0][2] == LATER_NOW


async def test_failed_save_recomputes_the_stale_cache(application):
    # spec 004 §7.2: also with failed (old detected rows are deleted)
    assert await save(application, FAILED) is True

    assert cache(await snapshot(application)) == (DECLARED_ONLY, False, SAVE_NOW)


async def test_recompute_fit_runs_once_in_the_save_transaction_with_the_finish_time(
    application, monkeypatch
):
    # spec 004 §7.2: now = analysis_finished_at; the row is already written
    real = fit_scores.recompute_fit
    calls = []

    async def spy(session, application_id, *, now):
        status = await session.scalar(
            select(Application.analysis_status).where(Application.id == application_id)
        )
        async with application["factory"]() as other:
            outside = await other.scalar(
                select(Application.analysis_status).where(
                    Application.id == application_id
                )
            )
        calls.append((application_id, now, status, outside))
        return await real(session, application_id, now=now)

    monkeypatch.setattr(fit_scores, "recompute_fit", spy)
    await save(application, STRONG_FASTAPI_WEAK_DOCKER)

    assert calls == [
        (
            application["id"],
            SAVE_NOW,
            AnalysisStatus.COMPLETED,  # written and flushed in this transaction
            AnalysisStatus.RUNNING,  # not committed yet for anybody else
        )
    ]


# --- the production path: run_analysis, real hook, real recompute ------------------


async def test_run_analysis_completed_stores_the_cache_with_the_finish_time(
    application,
):
    # spec 003 CA-F1-01-02 + spec 004 CA-F3-01-11 through run_analysis
    await run(application, api_reader())

    snap = await snapshot(application)
    assert snap[0][0] == AnalysisStatus.COMPLETED
    finished = snap[0][2]
    # one repository only: FastAPI weak 1.5 + Docker weak 0.5 = 2 / 7
    assert cache(snap) == (Decimal("28.57"), False, finished)


async def test_run_analysis_failed_stores_the_declared_only_score(application):
    reader = HookedReader(responses={("list_repositories", USERNAME): []})
    await run(application, reader)

    snap = await snapshot(application)
    assert snap[0][0] == AnalysisStatus.FAILED
    assert cache(snap) == (DECLARED_ONLY, False, snap[0][2])


# --- the recompute fails: everything rolls back (CA-F3-01-12) ----------------------


def failing_recompute(monkeypatch, exception):
    calls = []

    async def failing(session, application_id, *, now):
        calls.append(application_id)
        raise exception("recompute exploded")

    monkeypatch.setattr(fit_scores, "recompute_fit", failing)
    return calls


@pytest.mark.parametrize("exception", [RuntimeError, ValueError, SQLAlchemyError])
@pytest.mark.parametrize("scenario", ["completed", "failed"])
async def test_recompute_failure_rolls_back_evidence_status_finish_time_and_cache(
    application, monkeypatch, exception, scenario
):
    # spec 004 CA-F3-01-12, §7.2: the analysis stays running for the sweep
    before = await snapshot(application)
    assert before[0][0] == AnalysisStatus.RUNNING
    calls = failing_recompute(monkeypatch, exception)
    outcome = STRONG_FASTAPI_WEAK_DOCKER if scenario == "completed" else FAILED

    with pytest.raises(exception):
        await save(application, outcome)

    assert calls == [application["id"]]
    assert await snapshot(application) == before
    assert cache(before) == OLD_CACHE


@pytest.mark.parametrize("scenario", ["completed", "failed"])
async def test_run_analysis_recompute_failure_is_logged_without_candidate_data(
    application, monkeypatch, caplog, scenario
):
    # spec 004 CA-F3-01-12, spec 003 CA-F1-01-20, §14: run_analysis does not
    # re-raise, logs one ERROR with the id only, nothing is saved
    caplog.set_level(logging.DEBUG)
    before = await snapshot(application)
    failing_recompute(monkeypatch, RuntimeError)
    reader = (
        api_reader()
        if scenario == "completed"
        else HookedReader(responses={("list_repositories", USERNAME): []})
    )

    await run(application, reader)  # must not raise

    assert await snapshot(application) == before
    errors = [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert len(errors) == 1
    assert str(application["id"]) in errors[0].getMessage()
    text = logged(caplog)
    for secret in SECRETS:
        assert secret not in text, secret


async def test_run_analysis_real_recompute_logs_no_candidate_data(application, caplog):
    # spec 004 §9 with the real recompute on the production path
    caplog.set_level(logging.DEBUG)
    await run(application, api_reader())

    snap = await snapshot(application)
    assert cache(snap)[2] == snap[0][2]  # the real recompute ran
    text = logged(caplog)
    assert str(application["id"]) in text
    for secret in SECRETS:
        assert secret not in text, secret


# --- a discarded save does not touch the cache --------------------------------------


async def test_discarded_save_does_not_recompute_nor_touch_the_cache(
    application, monkeypatch
):
    # spec 004 §7.2 / spec 003 §6.1: lost ownership, nothing changes
    before = await snapshot(application)
    calls = failing_recompute(monkeypatch, RuntimeError)

    saved = await save(
        application,
        STRONG_FASTAPI_WEAK_DOCKER,
        started=application["started"] - timedelta(minutes=1),
    )

    assert saved is False
    assert calls == []
    assert await snapshot(application) == before
    assert cache(before) == OLD_CACHE
