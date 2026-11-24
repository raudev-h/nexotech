"""Command ``app.scripts.recompute_fit_scores`` (spec 004 §7.3, §7.4, §9, §11;
plan 004 P-08, P-10, §8; T-BE-05.02).

Assumptions (not in the spec text):
- ``async recompute_all(session_factory) -> RecomputeSummary`` with the attributes
  ``recomputed_applications: int``, ``recomputed_openings: int`` and
  ``failed_openings: list[uuid.UUID]`` (ids of the openings that failed).
- ``main(argv=None, *, session_factory=None) -> int``: 0 when no opening failed,
  1 when any failed.
- The command calls ``app.services.fit_scores.recompute_job_opening`` through the
  module attribute (``from app.services import fit_scores``), so monkeypatching
  that attribute reaches it, and passes ``now=`` as a keyword (the DB ``now()``).
- The command logs through ``logging`` (the final line carries the recomputed and
  failed opening counts as plain integers).
- ``main`` runs ``asyncio.run``, so those tests call it from a worker thread with a
  factory over a fresh ``NullPool`` engine (the fixture's pool belongs to the test
  loop).
- To make an evidence cross the recent-activity limit between two runs the DB clock
  cannot be moved, so ``EVIDENCE_RECENT_ACTIVITY_MONTHS`` is changed between runs
  (the evidence is 400 days old: recent with 24 months, not with 12). The getters
  read the env on every call (spec §7.3), which is the same effect as time passing.
"""

import asyncio
import re
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker
from sqlalchemy.pool import NullPool

from app.db.session import build_engine
from app.models import Application, JobOpening, Recruiter, Skill
from app.models.enums import ApplicationStage
from app.scripts import recompute_fit_scores as command
from app.seed.loader import load_catalog, seed_catalog
from app.services import fit_scores
from app.services import recruiters as recruiters_service
from tests.helpers import add_application, detected, logged, published_opening

STRONG = Decimal("85.71")  # (3 + 3) / 7: two recent repos per required skill
DECLARED_ONLY = Decimal("25.00")
NOTHING = Decimal("0.00")
LEAK = "leak.zq@example.com"
UUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


@pytest.fixture(autouse=True)
def thresholds_env(monkeypatch):
    monkeypatch.setenv("EVIDENCE_STRONG_MIN_REPOSITORIES", "2")
    monkeypatch.setenv("EVIDENCE_RECENT_ACTIVITY_MONTHS", "12")


def recent(days=30):
    return datetime.now(UTC) - timedelta(days=days)


def evidence(application_id, skill_id, repo, when):
    row = detected(application_id, skill_id, repo=repo)
    row.last_activity_at = when
    return row


async def seed_openings(factory, count=3, *, evidence_age_days=30, with_account=False):
    """Committed openings, each with a strong, a declared-only and an empty
    application, all with ``fit_score`` NULL. Returns [(opening_id, {name: id})]."""
    result = []
    async with factory() as session:
        recruiter = await recruiters_service.create_or_update(
            session, email="ana@example.com", full_name="Ana", password="pw-123456789"
        )
        await seed_catalog(session, load_catalog())
        skills = {s.slug: s.id for s in (await session.scalars(select(Skill))).all()}
        fa, pg, dk = skills["fastapi"], skills["postgresql"], skills["docker"]
        for index in range(count):
            opening = await published_opening(session, recruiter, skills)
            when = recent(evidence_age_days)
            kwargs = {"github_username": "zq-lucia-dev"} if with_account else {}
            strong = await add_application(
                session, opening.id, f"strong{index}@example.com", **kwargs
            )
            declared = await add_application(
                session, opening.id, f"declared{index}@example.com",
                declared_skill_ids=[fa, pg, dk],
            )  # fmt: skip
            nothing = await add_application(
                session, opening.id, f"nothing{index}@example.com"
            )
            session.add_all(
                [
                    evidence(strong.id, fa, "zq-owner/zq-a", when),
                    evidence(strong.id, fa, "zq-owner/zq-b", when),
                    evidence(strong.id, pg, "zq-owner/zq-a", when),
                    evidence(strong.id, pg, "zq-owner/zq-b", when),
                ]
            )
            result.append(
                (
                    opening.id,
                    {
                        "strong": strong.id,
                        "declared": declared.id,
                        "nothing": nothing.id,
                    },
                )
            )
        await session.commit()
    return result


async def read(factory, application_ids):
    """Fresh session: only what was really committed is visible."""
    async with factory() as session:
        rows = (
            await session.scalars(
                select(Application).where(Application.id.in_(application_ids))
            )
        ).all()
        session.expunge_all()
    return {row.id: row for row in rows}


def all_ids(seeded):
    return [app_id for _, apps in seeded for app_id in apps.values()]


async def db_clock(factory):
    async with factory() as session:
        return (await session.execute(text("SELECT clock_timestamp()"))).scalar_one()


# --- fills the cache --------------------------------------------------------------


async def test_command_fills_null_scores_of_every_opening(committed_session_factory):
    # spec 004 §7.4, CA-F3-01-07
    seeded = await seed_openings(committed_session_factory, 3)
    rows = await read(committed_session_factory, all_ids(seeded))
    assert all(row.fit_score is None for row in rows.values())

    summary = await command.recompute_all(committed_session_factory)

    rows = await read(committed_session_factory, all_ids(seeded))
    for _, apps in seeded:
        assert rows[apps["strong"]].fit_score == STRONG
        assert rows[apps["strong"]].covers_all_required_skills is True
        assert rows[apps["declared"]].fit_score == DECLARED_ONLY
        assert rows[apps["declared"]].covers_all_required_skills is False
        assert rows[apps["nothing"]].fit_score == NOTHING
    assert summary.recomputed_openings == 3
    assert summary.recomputed_applications == 9
    assert list(summary.failed_openings) == []


async def test_command_uses_one_db_now_per_opening_for_all_its_applications(
    committed_session_factory, monkeypatch
):
    # plan 004 P-08: command's now = SELECT now() per transaction
    seeded = await seed_openings(committed_session_factory, 2)
    seen: dict[uuid.UUID, datetime] = {}
    real = fit_scores.recompute_job_opening

    async def spy(session, job_opening_id, *, now):
        own_now = (await session.execute(select(func.now()))).scalar_one()
        assert own_now == now  # now comes from this opening's own transaction
        seen[job_opening_id] = now
        return await real(session, job_opening_id, now=now)

    monkeypatch.setattr(fit_scores, "recompute_job_opening", spy)
    before = await db_clock(committed_session_factory)
    await command.recompute_all(committed_session_factory)
    after = await db_clock(committed_session_factory)

    rows = await read(committed_session_factory, all_ids(seeded))
    assert set(seen) == {opening_id for opening_id, _ in seeded}
    for opening_id, apps in seeded:
        now = seen[opening_id]
        assert now.tzinfo is not None
        assert before <= now <= after
        assert {rows[app_id].fit_computed_at for app_id in apps.values()} == {now}


async def test_command_skips_openings_without_applications(committed_session_factory):
    # plan 004 P-10: openings = those with at least one application
    await seed_openings(committed_session_factory, 1)
    async with committed_session_factory() as session:
        recruiter = (await session.scalars(select(Recruiter))).one()
        skills = {s.slug: s.id for s in (await session.scalars(select(Skill))).all()}
        await published_opening(session, recruiter, skills)  # no applications
        await session.commit()

    summary = await command.recompute_all(committed_session_factory)

    assert summary.recomputed_openings == 1
    assert summary.recomputed_applications == 3


async def test_command_leaves_decision_columns_untouched(committed_session_factory):
    # spec 004 CA-F3-04-01
    seeded = await seed_openings(committed_session_factory, 1)
    rejected_id = seeded[0][1]["nothing"]
    async with committed_session_factory() as session:
        row = await session.get(Application, rejected_id)
        row.stage = ApplicationStage.REJECTED
        row.rejection_reasons = ["other"]
        row.rejection_internal_note = "internal note zq"
        row.feedback_text = "feedback zq"
        row.feedback_published_at = recent(1)
        await session.commit()
    ids = all_ids(seeded)
    columns = (
        "stage",
        "rejection_reasons",
        "rejection_internal_note",
        "feedback_text",
        "feedback_published_at",
        "analysis_status",
        "created_at",
        "candidate_name",
        "candidate_email",
    )
    before = {
        i: {c: getattr(r, c) for c in columns}
        for i, r in (await read(committed_session_factory, ids)).items()
    }

    await command.recompute_all(committed_session_factory)

    after = {
        i: {c: getattr(r, c) for c in columns}
        for i, r in (await read(committed_session_factory, ids)).items()
    }
    assert after == before


async def test_command_changes_updated_at_through_onupdate(committed_session_factory):
    # spec 004 CA-F3-04-02 (only observable across committed transactions)
    seeded = await seed_openings(committed_session_factory, 1)
    ids = all_ids(seeded)
    before = await read(committed_session_factory, ids)

    await command.recompute_all(committed_session_factory)

    after = await read(committed_session_factory, ids)
    for app_id in ids:
        assert after[app_id].updated_at > before[app_id].updated_at


# --- idempotence and thresholds ---------------------------------------------------


async def test_two_consecutive_runs_leave_the_same_scores(committed_session_factory):
    # spec 004 CA-F3-01-07
    seeded = await seed_openings(committed_session_factory, 2)
    ids = all_ids(seeded)
    await command.recompute_all(committed_session_factory)
    first = await read(committed_session_factory, ids)

    second_summary = await command.recompute_all(committed_session_factory)

    second = await read(committed_session_factory, ids)
    for app_id in ids:
        assert second[app_id].fit_score == first[app_id].fit_score
        assert (
            second[app_id].covers_all_required_skills
            == first[app_id].covers_all_required_skills
        )
    assert second_summary.recomputed_applications == 6


async def test_run_recomputes_when_an_evidence_crosses_the_recent_activity_limit(
    committed_session_factory, monkeypatch
):
    # spec 004 CA-F3-01-07, §7.4, CA-F3-02-06: legitimate change between runs
    monkeypatch.setenv("EVIDENCE_RECENT_ACTIVITY_MONTHS", "24")
    seeded = await seed_openings(committed_session_factory, 1, evidence_age_days=400)
    strong_id = seeded[0][1]["strong"]
    await command.recompute_all(committed_session_factory)
    first = (await read(committed_session_factory, [strong_id]))[strong_id]
    assert first.fit_score == STRONG

    monkeypatch.setenv("EVIDENCE_RECENT_ACTIVITY_MONTHS", "12")
    await command.recompute_all(committed_session_factory)

    second = (await read(committed_session_factory, [strong_id]))[strong_id]
    assert second.fit_score < STRONG
    assert second.fit_computed_at > first.fit_computed_at


# --- a failing opening ------------------------------------------------------------


def _value_error():
    return ValueError(f"boom for {LEAK}")


def _integrity_error():
    return IntegrityError(
        "INSERT INTO t VALUES (:email)",
        {"email": LEAK},
        Exception(f"DETAIL: Key (email)=({LEAK}) already exists."),
    )


async def _real_db_error(session):
    # a real driver error whose message names the leaking value
    await session.execute(text(f'SELECT 1/0 AS "{LEAK}"'))


@pytest.mark.parametrize("kind", ["generic", "sqlalchemy", "database"])
async def test_failing_opening_does_not_stop_the_others_and_is_rolled_back(
    committed_session_factory, monkeypatch, caplog, kind
):
    # spec 004 CA-F3-01-10, CA-API-46, §7.4; plan 004 §8, P-10
    caplog.set_level("DEBUG")
    seeded = await seed_openings(committed_session_factory, 3)
    bad_id, _ = seeded[1]
    raised: list[BaseException] = []
    real = fit_scores.recompute_job_opening

    async def flaky(session, job_opening_id, *, now):
        count = await real(session, job_opening_id, now=now)
        if job_opening_id != bad_id:
            return count
        # the writes of the failing opening are pending when it fails
        try:
            if kind == "database":
                await _real_db_error(session)
            raise (_value_error() if kind == "generic" else _integrity_error())
        except BaseException as error:
            raised.append(error)
            raise

    monkeypatch.setattr(fit_scores, "recompute_job_opening", flaky)

    summary = await command.recompute_all(committed_session_factory)

    rows = await read(committed_session_factory, all_ids(seeded))
    for opening_id, apps in seeded:
        for app_id in apps.values():
            if opening_id == bad_id:
                assert rows[app_id].fit_score is None
                assert rows[app_id].fit_computed_at is None
            else:
                assert rows[app_id].fit_score is not None
                assert rows[app_id].fit_computed_at is not None
    assert summary.recomputed_openings == 2
    assert summary.recomputed_applications == 6
    assert list(summary.failed_openings) == [bad_id]

    text_logged = logged(caplog)
    error_type = type(raised[0]).__name__
    assert str(bad_id) in text_logged
    assert error_type.lower() in text_logged
    assert LEAK not in text_logged
    assert "already exists" not in text_logged
    assert "division by zero" not in text_logged
    assert "boom for" not in text_logged
    # final summary: recomputed and failed counts as integers (ids removed first)
    final = UUID_RE.sub("", caplog.records[-1].getMessage())
    numbers = {int(n) for n in re.findall(r"(?<![\w.])\d+(?![\w.])", final)}
    assert {2, 1} <= numbers, final


async def test_failing_opening_is_logged_with_its_id_only_once_per_failure(
    committed_session_factory, monkeypatch, caplog
):
    # CA-F3-01-10: the failure is reported at warning level or above
    caplog.set_level("INFO")
    seeded = await seed_openings(committed_session_factory, 2)
    bad_id = seeded[0][0]
    real = fit_scores.recompute_job_opening

    async def flaky(session, job_opening_id, *, now):
        if job_opening_id == bad_id:
            raise RuntimeError("x")
        return await real(session, job_opening_id, now=now)

    monkeypatch.setattr(fit_scores, "recompute_job_opening", flaky)
    await command.recompute_all(committed_session_factory)

    failures = [
        r for r in caplog.records if str(bad_id) in r.getMessage() and r.levelno >= 30
    ]
    assert len(failures) == 1


# --- logs without personal data ---------------------------------------------------


async def test_normal_run_logs_no_candidate_data_at_debug(
    debug_logging, caplog, committed_session_factory
):
    # spec 004 §9, CA-API-46: only ids and counts (debug_logging goes first so the
    # engine of the factory is built after the SQLAlchemy loggers were lifted)
    await seed_openings(committed_session_factory, 2, with_account=True)
    caplog.clear()

    await command.recompute_all(committed_session_factory)

    output = logged(caplog)
    assert output.strip()
    for forbidden in (
        "lucía gómez",
        "lucia gomez",
        "strong0@example.com",
        "declared1@example.com",
        "@example.com",
        "zq-lucia-dev",
        "zq-owner",
        "github.com",
        "req.txt",
    ):
        assert forbidden not in output, forbidden


# --- main -------------------------------------------------------------------------


def final_numbers(caplog):
    final = UUID_RE.sub("", caplog.records[-1].getMessage())
    return {int(n) for n in re.findall(r"(?<![\w.])\d+(?![\w.])", final)}


def threaded_factory():
    """Factory over a fresh engine, for ``asyncio.run`` inside ``main``."""
    return async_sessionmaker(build_engine(poolclass=NullPool), expire_on_commit=False)


async def run_main(argv=None):
    return await asyncio.to_thread(
        command.main, argv or [], session_factory=threaded_factory()
    )


async def test_main_returns_0_and_logs_counts_on_success(
    committed_session_factory, caplog
):
    # spec 004 §7.4
    caplog.set_level("INFO")
    seeded = await seed_openings(committed_session_factory, 2)

    assert await run_main() == 0

    rows = await read(committed_session_factory, all_ids(seeded))
    assert all(row.fit_score is not None for row in rows.values())
    assert final_numbers(caplog) == {2, 6, 0}


async def test_main_returns_1_when_an_opening_fails(
    committed_session_factory, monkeypatch
):
    # spec 004 CA-F3-01-10
    seeded = await seed_openings(committed_session_factory, 2)
    bad_id = seeded[0][0]
    real = fit_scores.recompute_job_opening

    async def flaky(session, job_opening_id, *, now):
        if job_opening_id == bad_id:
            raise RuntimeError("x")
        return await real(session, job_opening_id, now=now)

    monkeypatch.setattr(fit_scores, "recompute_job_opening", flaky)

    assert await run_main() == 1

    rows = await read(committed_session_factory, all_ids(seeded))
    other = seeded[1][1]
    assert rows[other["strong"]].fit_score == STRONG
    assert rows[seeded[0][1]["strong"]].fit_score is None


async def test_main_without_openings_returns_0_and_logs_zero(
    committed_session_factory, caplog
):
    # spec 004 §7.4: nothing to do is not a failure
    caplog.set_level("INFO")
    async with committed_session_factory() as session:
        assert (await session.scalars(select(JobOpening))).first() is None

    assert await run_main() == 0

    assert final_numbers(caplog) == {0}


@pytest.mark.parametrize(("argv", "code"), [(["--help"], 0), (["--nope"], 2)])
def test_main_parses_argv_before_recomputing(monkeypatch, capsys, argv, code):
    async def must_not_run(*args, **kwargs):
        raise AssertionError("recompute must not run")

    monkeypatch.setattr(command, "_run", must_not_run)
    monkeypatch.setattr(command, "recompute_all", must_not_run)

    with pytest.raises(SystemExit) as exit_info:
        command.main(argv)

    assert exit_info.value.code == code
