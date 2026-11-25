"""``fit_scores.recompute_fit(session, application_id, *, now)`` (T-BE-02.01):
spec 004 §7.1 (demo example), §7.2, §9; CA-F3-01-06, CA-F3-04-01.

Assumptions (not in the spec text):
- The application is already in the session (callers have it): ``recompute_fit``
  reads it with ``session.get``, so it adds no SELECT for it. Then at most 2
  SELECTs are sent: the opening's requirements and the application's evidence.
- The return value is not specified and is not asserted.
- ``updated_at`` (CA-F3-04-02) is not tested here: ``now()`` is constant inside
  one transaction, so ``onupdate`` cannot be observed (the command's tests with
  ``committed_session_factory`` cover it).
"""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import delete, select

from app.models import Application, SkillEvidence
from app.models.enums import (
    ApplicationStage,
    EvidenceSource,
    RequirementType,
    SkillCategory,
)
from app.services import fit_scores
from app.services.fit import EvidenceThresholds, FitRequirementInput, calculate_fit
from app.services.verified_profile import ProfileEvidence, ProfileSkill
from tests.helpers import (
    add_application,
    count_statements,
    detected,
    logged,
    published_opening,
)

NOW = datetime(2030, 6, 1, 12, 0, 0, 123456, tzinfo=UTC)
RECENT = NOW - timedelta(days=30)


@pytest.fixture(autouse=True)
def thresholds_env(monkeypatch):
    monkeypatch.setenv("EVIDENCE_STRONG_MIN_REPOSITORIES", "2")
    monkeypatch.setenv("EVIDENCE_RECENT_ACTIVITY_MONTHS", "12")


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


async def stored(session, application_id):
    return (
        await session.execute(
            select(
                Application.fit_score,
                Application.covers_all_required_skills,
                Application.fit_computed_at,
            ).where(Application.id == application_id)
        )
    ).one()


async def setup(db_session, recruiter, skills, declared_slugs=()):
    opening = await published_opening(db_session, recruiter, skills)
    application = await add_application(
        db_session,
        opening.id,
        "zq-candidate@example.com",
        declared_skill_ids=[skills[slug] for slug in declared_slugs],
    )
    return opening, application


# --- the values (spec 004 §7.1 example, §7.2) --------------------------------


async def test_recompute_fit_declared_only_application_scores_25(
    db_session, recruiter, skills
):
    # spec 004 §7.1 candidate B, §7.2
    _, application = await setup(
        db_session, recruiter, skills, ["fastapi", "postgresql", "docker"]
    )
    await fit_scores.recompute_fit(db_session, application.id, now=NOW)
    assert await stored(db_session, application.id) == (Decimal("25.00"), False, NOW)


async def test_recompute_fit_without_evidence_scores_zero_not_null(
    db_session, recruiter, skills
):
    # spec 004 §7.1 candidate D; falsy values (0.00 / False) must be written
    _, application = await setup(db_session, recruiter, skills)
    await fit_scores.recompute_fit(db_session, application.id, now=NOW)
    score, covers, computed_at = await stored(db_session, application.id)
    assert score is not None
    assert score == Decimal("0.00")
    assert covers is False
    assert computed_at == NOW


async def test_recompute_fit_with_detected_evidence_matches_calculate_fit(
    db_session, recruiter, skills
):
    # spec 004 §7.2: calculate_fit over its requirements and evidence, thresholds()
    _, application = await setup(db_session, recruiter, skills, ["docker"])
    db_session.add_all(
        [
            det(application.id, skills["fastapi"], "zq/a"),
            det(application.id, skills["fastapi"], "zq/b"),
            det(application.id, skills["postgresql"], "zq/a"),
        ]
    )
    await db_session.flush()
    await fit_scores.recompute_fit(db_session, application.id, now=NOW)

    fa = ProfileSkill("fastapi", "FastAPI", SkillCategory.FRAMEWORK)
    pg = ProfileSkill("postgresql", "PostgreSQL", SkillCategory.DATABASE)
    dk = ProfileSkill("docker", "Docker", SkillCategory.TOOL)

    def ev(skill, repo):
        return ProfileEvidence(
            skill=skill,
            source=EvidenceSource.DETECTED,
            repository_full_name=repo,
            repository_url=f"https://github.com/{repo}",
            file_path="req.txt",
            evidence_url=f"https://github.com/{repo}/blob/main/req.txt",
            last_activity_at=RECENT,
        )

    expected = calculate_fit(
        [
            FitRequirementInput(fa, RequirementType.REQUIRED),
            FitRequirementInput(pg, RequirementType.REQUIRED),
            FitRequirementInput(dk, RequirementType.PREFERRED),
        ],
        [
            ev(fa, "zq/a"),
            ev(fa, "zq/b"),
            ev(pg, "zq/a"),
            ProfileEvidence(dk, EvidenceSource.DECLARED, None, None, None, None, None),
        ],
        reference_time=NOW,
        thresholds=EvidenceThresholds(2, 12),
    )
    # (3 + 1.5 + 0.25) / 7
    assert expected.score == Decimal("67.86")
    assert await stored(db_session, application.id) == (
        expected.score,
        expected.covers_all_required_skills,
        NOW,
    )


async def test_recompute_fit_uses_now_as_the_reference_time(
    db_session, recruiter, skills
):
    # spec 004 §7.2: reference_time = now; evidence recent at NOW is old a year later
    _, application = await setup(db_session, recruiter, skills)
    db_session.add_all(
        [
            det(application.id, skills["fastapi"], "zq/a"),
            det(application.id, skills["fastapi"], "zq/b"),
        ]
    )
    await db_session.flush()
    await fit_scores.recompute_fit(db_session, application.id, now=NOW)
    assert (await stored(db_session, application.id))[0] == Decimal("42.86")  # strong
    later = NOW + timedelta(days=800)
    await fit_scores.recompute_fit(db_session, application.id, now=later)
    assert await stored(db_session, application.id) == (
        Decimal("21.43"),  # partial: 1.5 / 7
        False,
        later,
    )


async def test_recompute_fit_uses_the_current_thresholds(
    db_session, recruiter, skills, monkeypatch
):
    # spec 004 §7.3: thresholds() is read on every call
    _, application = await setup(db_session, recruiter, skills)
    db_session.add_all(
        [
            det(application.id, skills["fastapi"], "zq/a"),
            det(application.id, skills["fastapi"], "zq/b"),
        ]
    )
    await db_session.flush()
    monkeypatch.setenv("EVIDENCE_STRONG_MIN_REPOSITORIES", "3")
    await fit_scores.recompute_fit(db_session, application.id, now=NOW)
    assert (await stored(db_session, application.id))[0] == Decimal("21.43")


async def test_recompute_fit_overwrites_a_previous_cache(db_session, recruiter, skills):
    # spec 004 §7.2
    _, application = await setup(db_session, recruiter, skills, ["fastapi"])
    application.fit_score = Decimal("99.99")
    application.covers_all_required_skills = True
    application.fit_computed_at = NOW - timedelta(days=1)
    await db_session.flush()
    await fit_scores.recompute_fit(db_session, application.id, now=NOW)
    # declared FastAPI only: 0.75 / 7
    assert await stored(db_session, application.id) == (Decimal("10.71"), False, NOW)


async def test_recompute_fit_touches_only_that_application(
    db_session, recruiter, skills
):
    # spec 004 §7.2 "esa postulación"
    opening, application = await setup(
        db_session, recruiter, skills, ["fastapi", "postgresql", "docker"]
    )
    other = await add_application(
        db_session,
        opening.id,
        "zq-other@example.com",
        declared_skill_ids=[skills["fastapi"]],
    )
    await fit_scores.recompute_fit(db_session, application.id, now=NOW)
    assert (await stored(db_session, application.id))[0] == Decimal("25.00")
    assert await stored(db_session, other.id) == (None, None, None)


# --- same transaction (autoflush) -----------------------------------------------


async def test_recompute_fit_sees_evidence_added_but_not_flushed(
    db_session, recruiter, skills
):
    # plan P-06: the analysis save adds rows and the hook reads them in the same
    # transaction; autoflush must make them visible
    _, application = await setup(db_session, recruiter, skills)
    db_session.add_all(
        [
            det(application.id, skills["fastapi"], "zq/a"),
            det(application.id, skills["fastapi"], "zq/b"),
        ]
    )  # no flush
    await fit_scores.recompute_fit(db_session, application.id, now=NOW)
    assert (await stored(db_session, application.id))[0] == Decimal("42.86")


async def test_recompute_fit_does_not_count_evidence_deleted_in_the_transaction(
    db_session, recruiter, skills
):
    # spec 004 §7.2 (failed after completed): deleted detected rows no longer count
    _, application = await setup(db_session, recruiter, skills, ["fastapi"])
    db_session.add_all(
        [
            det(application.id, skills["fastapi"], "zq/a"),
            det(application.id, skills["fastapi"], "zq/b"),
        ]
    )
    await db_session.flush()
    await fit_scores.recompute_fit(db_session, application.id, now=NOW)
    assert (await stored(db_session, application.id))[0] == Decimal("42.86")
    await db_session.execute(
        delete(SkillEvidence).where(
            SkillEvidence.application_id == application.id,
            SkillEvidence.source == EvidenceSource.DETECTED,
        )
    )
    await fit_scores.recompute_fit(db_session, application.id, now=NOW)
    assert (await stored(db_session, application.id))[0] == Decimal("10.71")


async def test_recompute_fit_issues_at_most_two_selects_with_the_application_loaded(
    db_session, recruiter, skills
):
    # plan P-06: requirements + evidence; the application comes from the session
    _, application = await setup(
        db_session, recruiter, skills, ["fastapi", "postgresql", "docker"]
    )
    with count_statements(db_session) as statements:
        await fit_scores.recompute_fit(db_session, application.id, now=NOW)
    selects = [s for s in statements if s.lstrip().upper().startswith("SELECT")]
    assert 1 <= len(selects) <= 2, selects


# --- no commit, decision columns (CA-F3-01-06, CA-F3-04-01) ------------------------


async def test_recompute_fit_does_not_commit(
    db_session, recruiter, skills, monkeypatch
):
    # spec 004 §7.2, CA-F3-01-06; commit() on the test session only releases a
    # savepoint, so: spy on commit and check that a rollback undoes the cache
    _, application = await setup(
        db_session, recruiter, skills, ["fastapi", "postgresql", "docker"]
    )
    await db_session.commit()
    application_id = application.id  # rollback expires the object
    commits = []
    real_commit = db_session.commit

    async def spy():
        commits.append(True)
        await real_commit()

    monkeypatch.setattr(db_session, "commit", spy)
    await fit_scores.recompute_fit(db_session, application_id, now=NOW)
    assert commits == []
    assert db_session.in_transaction()
    assert (await stored(db_session, application_id))[0] == Decimal("25.00")

    await db_session.rollback()
    assert await stored(db_session, application_id) == (None, None, None)


async def test_recompute_fit_does_not_touch_decision_columns(
    db_session, recruiter, skills
):
    # spec 004 CA-F3-04-01, whatever the score
    opening = await published_opening(db_session, recruiter, skills)
    rejected = await add_application(
        db_session,
        opening.id,
        "zq-rejected@example.com",
        stage=ApplicationStage.REJECTED,
        rejection_reasons=["missing_required_skills", "other"],
        rejection_internal_note="  nota interna  ",
        declared_skill_ids=[skills["fastapi"]],
    )
    published_at = datetime(2030, 5, 20, 10, 0, tzinfo=UTC)
    rejected.feedback_text = "Gracias por postular."
    rejected.feedback_published_at = published_at
    await db_session.flush()
    before = (
        rejected.stage,
        list(rejected.rejection_reasons),
        rejected.rejection_internal_note,
        rejected.feedback_text,
        rejected.feedback_published_at,
    )
    await fit_scores.recompute_fit(db_session, rejected.id, now=NOW)
    row = (
        await db_session.execute(
            select(
                Application.stage,
                Application.rejection_reasons,
                Application.rejection_internal_note,
                Application.feedback_text,
                Application.feedback_published_at,
            ).where(Application.id == rejected.id)
        )
    ).one()
    assert (row[0], list(row[1]), row[2], row[3], row[4]) == before
    assert (await stored(db_session, rejected.id))[2] == NOW


# --- logs (spec 004 §9) ------------------------------------------------------------


async def test_recompute_fit_logs_no_candidate_data(
    db_session, recruiter, skills, debug_logging, caplog
):
    # spec 004 §9: no names, emails, usernames or URLs (SQL parameters included)
    opening = await published_opening(db_session, recruiter, skills)
    application = await add_application(
        db_session,
        opening.id,
        "zq-candidate@example.com",
        github_username="zq-lucia-dev",
        declared_skill_ids=[skills["fastapi"]],
    )
    db_session.add(det(application.id, skills["fastapi"], "zq-owner/zq-secret-repo"))
    await db_session.flush()
    caplog.clear()
    await fit_scores.recompute_fit(db_session, application.id, now=NOW)
    text = logged(caplog)
    for secret in (
        "zq-lucia-dev",
        "zq-secret-repo",
        "zq-candidate",
        "example.com",
        "lucía",
        "github.com",
        "req.txt",
    ):
        assert secret not in text, secret
