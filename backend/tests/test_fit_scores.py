"""Fit score cache service (spec 004 §7.2, §7.3, §7.4; plan 004 P-07, P-08, P-10).

Assumptions (not in the spec text):
- ``recompute_job_opening(session, job_opening_id, *, now) -> int`` returns how many
  applications it recomputed (0 for an opening without applications).
- The locking SELECT (``FOR UPDATE`` on applications) and the two loads (requirements
  and evidence) are SELECTs; the number of SELECTs must not grow with the number of
  applications. UPDATE statements are excluded on purpose: SQLAlchemy sends one UPDATE
  per application (eager_defaults + onupdate -> RETURNING, not batched on asyncpg).
"""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.models import Application, JobOpeningRequirement, SkillEvidence
from app.models.enums import (
    ApplicationStage,
    EvidenceSource,
    RequirementType,
    SkillCategory,
)
from app.services import fit_scores
from app.services.analysis_settings import (
    get_evidence_recent_activity_months,
    get_evidence_strong_min_repositories,
)
from app.services.fit import EvidenceThresholds, FitRequirementInput, calculate_fit
from app.services.verified_profile import ProfileEvidence, ProfileSkill
from tests.helpers import add_application, count_statements, detected, published_opening

NOW = datetime(2030, 6, 1, 12, 0, tzinfo=UTC)
RECENT = NOW - timedelta(days=30)
OLD = NOW - timedelta(days=900)


@pytest.fixture(autouse=True)
def thresholds_env(monkeypatch):
    monkeypatch.setenv("EVIDENCE_STRONG_MIN_REPOSITORIES", "2")
    monkeypatch.setenv("EVIDENCE_RECENT_ACTIVITY_MONTHS", "12")


# --- thresholds() (spec 004 §7.3, plan P-07) --------------------------------------


def test_thresholds_reads_the_analysis_settings():
    # spec 004 §7.3
    assert fit_scores.thresholds() == EvidenceThresholds(
        min_repositories=get_evidence_strong_min_repositories(),
        recent_months=get_evidence_recent_activity_months(),
    )


def test_thresholds_reflects_env_changes_on_each_call(monkeypatch):
    # spec 004 §7.3, CA-F3-02-06: getters read the env on every call
    assert fit_scores.thresholds() == EvidenceThresholds(2, 12)
    monkeypatch.setenv("EVIDENCE_STRONG_MIN_REPOSITORIES", "3")
    monkeypatch.setenv("EVIDENCE_RECENT_ACTIVITY_MONTHS", "6")
    assert fit_scores.thresholds() == EvidenceThresholds(3, 6)


def test_thresholds_trims_padded_env_values(monkeypatch):
    # edge case: whitespace-padded env values (same reading as the settings getters)
    monkeypatch.setenv("EVIDENCE_STRONG_MIN_REPOSITORIES", " 3 ")
    monkeypatch.setenv("EVIDENCE_RECENT_ACTIVITY_MONTHS", "\t6\n")
    assert fit_scores.thresholds() == EvidenceThresholds(
        min_repositories=3, recent_months=6
    )


# --- helpers ----------------------------------------------------------------------


def det(application_id, skill_id, repo, when=RECENT, path="req.txt"):
    row = detected(application_id, skill_id, repo=repo, path=path)
    row.last_activity_at = when
    return row


def declared(application_id, skill_id):
    return SkillEvidence(
        application_id=application_id,
        skill_id=skill_id,
        source=EvidenceSource.DECLARED,
    )


async def opening_with_apps(db_session, recruiter, skills, extra=0):
    """Published opening (FastAPI + PostgreSQL required, Docker preferred) with
    strong / declared-only / nothing / weak applications, plus ``extra`` empty ones."""
    opening = await published_opening(db_session, recruiter, skills)
    fa, pg, dk = skills["fastapi"], skills["postgresql"], skills["docker"]
    strong = await add_application(db_session, opening.id, "strong@example.com")
    only_declared = await add_application(
        db_session, opening.id, "declared@example.com", declared_skill_ids=[fa, pg, dk]
    )
    nothing = await add_application(db_session, opening.id, "nothing@example.com")
    weak = await add_application(db_session, opening.id, "weak@example.com")
    db_session.add_all(
        [
            # strong: two recent repos for each required skill; Docker declared
            det(strong.id, fa, "zq/a"),
            det(strong.id, fa, "zq/b"),
            det(strong.id, pg, "zq/a"),
            det(strong.id, pg, "zq/b"),
            declared(strong.id, dk),
            # weak: one repo (FastAPI) and a NULL activity date (PostgreSQL)
            det(weak.id, fa, "zq/a"),
            det(weak.id, pg, "zq/a", when=None),
        ]
    )
    for index in range(extra):
        await add_application(db_session, opening.id, f"extra{index}@example.com")
    await db_session.flush()
    return opening, {
        "strong": strong,
        "declared": only_declared,
        "nothing": nothing,
        "weak": weak,
    }


async def stored(db_session, application_id):
    row = (
        await db_session.execute(
            select(
                Application.fit_score,
                Application.covers_all_required_skills,
                Application.fit_computed_at,
            ).where(Application.id == application_id)
        )
    ).one()
    return row


def expected_fit(application_id, evidence_rows, skills_by_id):
    """calculate_fit over the same data, written independently of the service."""
    meta = {
        "fastapi": ProfileSkill("fastapi", "FastAPI", SkillCategory.FRAMEWORK),
        "postgresql": ProfileSkill("postgresql", "PostgreSQL", SkillCategory.DATABASE),
        "docker": ProfileSkill("docker", "Docker", SkillCategory.TOOL),
    }
    requirements = [
        FitRequirementInput(meta["fastapi"], RequirementType.REQUIRED),
        FitRequirementInput(meta["postgresql"], RequirementType.REQUIRED),
        FitRequirementInput(meta["docker"], RequirementType.PREFERRED),
    ]
    evidence = [
        ProfileEvidence(
            skill=meta[skills_by_id[row.skill_id]],
            source=row.source,
            repository_full_name=row.repository_full_name,
            repository_url=row.repository_url,
            file_path=row.file_path,
            evidence_url=row.evidence_url,
            last_activity_at=row.last_activity_at,
        )
        for row in evidence_rows
        if row.application_id == application_id
    ]
    return calculate_fit(
        requirements,
        evidence,
        reference_time=NOW,
        thresholds=EvidenceThresholds(2, 12),
    )


# --- recompute_job_opening (spec 004 §7.2) ----------------------------------------


async def test_recompute_job_opening_stores_score_coverage_and_time_per_application(
    db_session, recruiter, skills
):
    # spec 004 §7.2, §7.1, CA-F3-01-07
    opening, apps = await opening_with_apps(db_session, recruiter, skills)
    count = await fit_scores.recompute_job_opening(db_session, opening.id, now=NOW)

    assert count == 4
    # hardcoded from §7.1 (weights 3/3/1, met 1, partial 0.5, declared 0.25)
    hardcoded = {
        "strong": (Decimal("89.29"), True),  # (3 + 3 + 0.25) / 7
        "declared": (Decimal("25.00"), False),  # 1.75 / 7
        "nothing": (Decimal("0.00"), False),
        "weak": (Decimal("42.86"), True),  # (1.5 + 1.5) / 7, partial covers
    }
    for name, application in apps.items():
        score, covers, computed_at = await stored(db_session, application.id)
        assert (score, covers) == hardcoded[name], name
        assert computed_at == NOW, name


async def test_recompute_job_opening_matches_calculate_fit(
    db_session, recruiter, skills
):
    # spec 004 §7.2: the cache is calculate_fit(reference_time=now, thresholds())
    opening, apps = await opening_with_apps(db_session, recruiter, skills)
    await fit_scores.recompute_job_opening(db_session, opening.id, now=NOW)
    rows = (await db_session.scalars(select(SkillEvidence))).all()
    slugs = {skill_id: slug for slug, skill_id in skills.items()}
    for name, application in apps.items():
        result = expected_fit(application.id, rows, slugs)
        score, covers, _ = await stored(db_session, application.id)
        assert score == result.score, name
        assert covers is result.covers_all_required_skills, name


async def test_recompute_job_opening_uses_the_current_thresholds(
    db_session, recruiter, skills, monkeypatch
):
    # spec 004 §7.3 / CA-F3-02-06: raising the minimum to 3 repos turns the strong
    # application into partial (1.5 + 1.5 + 0.25) / 7 = 46.43
    opening, apps = await opening_with_apps(db_session, recruiter, skills)
    monkeypatch.setenv("EVIDENCE_STRONG_MIN_REPOSITORIES", "3")
    await fit_scores.recompute_job_opening(db_session, opening.id, now=NOW)
    score, covers, _ = await stored(db_session, apps["strong"].id)
    assert (score, covers) == (Decimal("46.43"), True)


async def test_recompute_job_opening_overwrites_a_previous_cache(
    db_session, recruiter, skills
):
    # spec 004 §7.2 / CA-F3-01-07: a second run with a later now recomputes
    opening, apps = await opening_with_apps(db_session, recruiter, skills)
    await fit_scores.recompute_job_opening(db_session, opening.id, now=NOW)
    later = NOW + timedelta(days=800)  # the 30-day-old repos are no longer recent
    await fit_scores.recompute_job_opening(db_session, opening.id, now=later)
    score, covers, computed_at = await stored(db_session, apps["strong"].id)
    assert (score, covers, computed_at) == (Decimal("46.43"), True, later)


async def test_recompute_job_opening_leaves_other_openings_untouched(
    db_session, recruiter, skills
):
    # spec 004 §7.4: one opening at a time
    opening, _ = await opening_with_apps(db_session, recruiter, skills)
    other = await published_opening(db_session, recruiter, skills)
    foreign = await add_application(
        db_session,
        other.id,
        "foreign@example.com",
        declared_skill_ids=[skills["fastapi"]],
    )
    await fit_scores.recompute_job_opening(db_session, opening.id, now=NOW)
    assert await stored(db_session, foreign.id) == (None, None, None)


async def test_recompute_job_opening_without_applications_returns_zero(
    db_session, recruiter, skills
):
    opening = await published_opening(db_session, recruiter, skills)
    with count_statements(db_session) as statements:
        count = await fit_scores.recompute_job_opening(db_session, opening.id, now=NOW)
    assert count == 0
    assert not [s for s in statements if s.lstrip().upper().startswith("UPDATE")]


async def test_recompute_job_opening_with_unknown_opening_returns_zero(db_session):
    # edge case: nothing to lock, nothing to write
    count = await fit_scores.recompute_job_opening(db_session, uuid.uuid4(), now=NOW)
    assert count == 0


async def test_recompute_job_opening_without_requirements_scores_zero(
    db_session, recruiter, skills
):
    # spec 004 §7.1: empty requirements give 0.00 and not covering; the cache is still set
    opening = await published_opening(db_session, recruiter, skills)
    application = await add_application(
        db_session, opening.id, "a@example.com", declared_skill_ids=[skills["fastapi"]]
    )
    await db_session.execute(
        JobOpeningRequirement.__table__.delete().where(
            JobOpeningRequirement.job_opening_id == opening.id
        )
    )
    count = await fit_scores.recompute_job_opening(db_session, opening.id, now=NOW)
    assert count == 1
    assert await stored(db_session, application.id) == (Decimal("0.00"), False, NOW)


async def test_recompute_job_opening_does_not_commit(
    db_session, recruiter, skills, monkeypatch
):
    # spec 004 §7.2 "No hace commit". commit() on the test session only releases a
    # savepoint, so: spy on commit, and check that a rollback undoes the cache.
    opening, apps = await opening_with_apps(db_session, recruiter, skills)
    await db_session.commit()  # persist the setup (releases the savepoint)
    commits: list[bool] = []
    real_commit = db_session.commit

    async def spy():
        commits.append(True)
        await real_commit()

    monkeypatch.setattr(db_session, "commit", spy)
    await fit_scores.recompute_job_opening(db_session, opening.id, now=NOW)
    assert commits == []
    assert db_session.in_transaction()

    ids = [application.id for application in apps.values()]
    await db_session.rollback()
    for application_id in ids:
        assert await stored(db_session, application_id) == (None, None, None)


async def test_recompute_job_opening_does_not_touch_decision_columns(
    db_session, recruiter, skills
):
    # spec 004 CA-F3-04-01
    opening = await published_opening(db_session, recruiter, skills)
    rejected = await add_application(
        db_session,
        opening.id,
        "rejected@example.com",
        stage=ApplicationStage.REJECTED,
        rejection_reasons=["missing_required_skills", "other"],
        rejection_internal_note="  nota interna  ",
        declared_skill_ids=[skills["fastapi"]],
    )
    published_at = datetime(2030, 5, 20, 10, 0, tzinfo=UTC)
    rejected.feedback_text = "Gracias por postular."
    rejected.feedback_published_at = published_at
    other = await add_application(
        db_session,
        opening.id,
        "shortlisted@example.com",
        stage=ApplicationStage.INTERVIEW,
    )
    await db_session.flush()
    before = {
        a.id: (
            a.stage,
            list(a.rejection_reasons),
            a.rejection_internal_note,
            a.feedback_text,
            a.feedback_published_at,
        )
        for a in (rejected, other)
    }
    await fit_scores.recompute_job_opening(db_session, opening.id, now=NOW)
    rows = (
        await db_session.execute(
            select(
                Application.id,
                Application.stage,
                Application.rejection_reasons,
                Application.rejection_internal_note,
                Application.feedback_text,
                Application.feedback_published_at,
            ).where(Application.job_opening_id == opening.id)
        )
    ).all()
    assert {r.id: (r.stage, list(r.rejection_reasons), *r[3:]) for r in rows} == before
    assert (await stored(db_session, rejected.id))[2] == NOW


async def test_recompute_job_opening_locks_the_applications_for_update(
    db_session, recruiter, skills
):
    # spec 004 §13.2 / plan P-08: lock before reading, to serialise with the analysis save
    opening, _ = await opening_with_apps(db_session, recruiter, skills)
    with count_statements(db_session) as statements:
        await fit_scores.recompute_job_opening(db_session, opening.id, now=NOW)
    locking = [s for s in statements if "FOR UPDATE" in s.upper()]
    assert locking
    assert all("FROM applications" in s for s in locking)
    first_select = next(
        s for s in statements if s.lstrip().upper().startswith("SELECT")
    )
    assert "FOR UPDATE" in first_select.upper()  # the lock comes first


async def selects(db_session, opening_id):
    with count_statements(db_session) as statements:
        await fit_scores.recompute_job_opening(db_session, opening_id, now=NOW)
    return [s for s in statements if s.lstrip().upper().startswith("SELECT")]


async def test_recompute_job_opening_select_count_does_not_grow_with_applications(
    db_session, recruiter, skills
):
    # plan P-08: 1 lock + 2 loads whatever the number of applications
    small, _ = await opening_with_apps(db_session, recruiter, skills)
    large, _ = await opening_with_apps(db_session, recruiter, skills, extra=3)
    few = await selects(db_session, small.id)
    many = await selects(db_session, large.id)
    assert len(few) == len(many)
    assert len(many) <= 3
