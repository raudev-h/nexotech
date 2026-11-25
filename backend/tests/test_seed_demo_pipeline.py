"""``--with-demo-pipeline``: synthetic applications in every stage of the demo
opening, with staggered dates and the fit cache computed (spec 004 §7.2;
RNF-BE-31: nothing of third parties)."""

import logging
import re
from datetime import timedelta
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from app.core.security import hash_session_token
from app.models import Application, SkillEvidence
from app.models.enums import AnalysisStatus, ApplicationStage, EvidenceSource
from app.seed.loader import (
    DEMO_PIPELINE_CANDIDATES,
    seed_demo_job_opening,
    seed_demo_pipeline,
)
from tests.helpers import logged

FRONTEND = "https://front.example.test"
LINK = re.compile(r"^(?P<base>\S+)/tracking#(?P<token>\S+)$", re.MULTILINE)

# Declared only: required 3 x 0.25, preferred 1 x 0.25, out of 7 (spec 004 §7.1).
EXPECTED_SCORES = {
    "lucia.fernandez@example.com": Decimal("25.00"),
    "mateo.rodriguez@example.org": Decimal("21.43"),
    "tomas.ibarra@example.com": Decimal("14.29"),
    "kwame.mensah@example.net": Decimal("10.71"),
    "fatima.elidrissi@example.org": Decimal("3.57"),
    "diego.alonso@example.net": Decimal("0.00"),
}


@pytest.fixture
async def demo_opening(db_session, recruiter, skills):
    assert await seed_demo_job_opening(db_session, recruiter) is True


async def applications(db_session) -> list[Application]:
    return list(await db_session.scalars(select(Application)))


async def test_creates_one_application_per_candidate(db_session, demo_opening, capsys):
    created = await seed_demo_pipeline(db_session, {"SEED_FRONTEND_URL": FRONTEND})

    rows = await applications(db_session)
    assert created == len(DEMO_PIPELINE_CANDIDATES) == len(rows) >= 12
    assert len({a.candidate_name for a in rows}) == len(rows)


async def test_covers_every_stage(db_session, demo_opening, capsys):
    await seed_demo_pipeline(db_session, {})

    assert {a.stage for a in await applications(db_session)} == set(ApplicationStage)


async def test_only_rejected_applications_have_reasons(
    db_session, demo_opening, capsys
):
    await seed_demo_pipeline(db_session, {})

    for application in await applications(db_session):
        rejected = application.stage == ApplicationStage.REJECTED
        assert bool(application.rejection_reasons) is rejected
        if not rejected:
            assert application.rejection_internal_note is None


async def test_synthetic_data_only(db_session, demo_opening, capsys):
    # RNF-BE-31: no GitHub account, reserved domains, nothing to analyse
    await seed_demo_pipeline(db_session, {})

    rows = await applications(db_session)
    assert all(a.github_username is None for a in rows)
    assert all(a.repo_analysis_consent is False for a in rows)
    assert all(a.analysis_status == AnalysisStatus.NOT_APPLICABLE for a in rows)
    assert all(a.candidate_email == a.candidate_email.lower() for a in rows)
    assert all(
        a.candidate_email.endswith(("@example.com", "@example.org", "@example.net"))
        for a in rows
    )
    evidence = await db_session.scalars(select(SkillEvidence.source))
    assert set(evidence) == {EvidenceSource.DECLARED}


async def test_computes_the_fit_cache(db_session, demo_opening, capsys):
    # spec 004 §7.2: an application without account has its definitive score
    await seed_demo_pipeline(db_session, {})

    rows = {a.candidate_email: a for a in await applications(db_session)}
    assert all(a.fit_score is not None for a in rows.values())
    assert all(a.fit_computed_at is not None for a in rows.values())
    assert {email: rows[email].fit_score for email in EXPECTED_SCORES} == (
        EXPECTED_SCORES
    )
    # Declared only never covers a required skill.
    assert all(a.covers_all_required_skills is False for a in rows.values())
    assert len({a.fit_score for a in rows.values()}) >= 5


async def test_dates_are_staggered_in_the_past(db_session, demo_opening, capsys):
    await seed_demo_pipeline(db_session, {})

    now = await db_session.scalar(select(func.now()))
    rows = {a.candidate_email: a for a in await applications(db_session)}
    for candidate in DEMO_PIPELINE_CANDIDATES:
        application = rows[candidate.email]
        assert application.created_at == now - timedelta(
            days=candidate.applied_days_ago
        )
        # The fit cache write must not move updated_at to now.
        assert application.updated_at == now - timedelta(
            days=candidate.updated_days_ago
        )
        assert application.updated_at >= application.created_at
    assert len({a.created_at for a in rows.values()}) >= 12


async def test_prints_one_tracking_link_per_application(
    db_session, demo_opening, capsys
):
    await seed_demo_pipeline(db_session, {"SEED_FRONTEND_URL": FRONTEND + "/"})

    found = list(LINK.finditer(capsys.readouterr().out))
    hashes = {a.tracking_token_hash for a in await applications(db_session)}
    assert len(found) == len(DEMO_PIPELINE_CANDIDATES)
    assert {m["base"] for m in found} == {FRONTEND}
    assert {hash_session_token(m["token"]) for m in found} == hashes


async def test_is_idempotent(db_session, demo_opening, capsys, caplog):
    await seed_demo_pipeline(db_session, {})
    capsys.readouterr()

    with caplog.at_level(logging.WARNING, logger="app.seed"):
        assert await seed_demo_pipeline(db_session, {}) == 0

    assert len(await applications(db_session)) == len(DEMO_PIPELINE_CANDIDATES)
    assert capsys.readouterr().out == ""
    assert "already existed" in logged(caplog)


async def test_without_the_demo_opening_creates_nothing(
    db_session, skills, capsys, caplog
):
    with caplog.at_level(logging.WARNING, logger="app.seed"):
        assert await seed_demo_pipeline(db_session, {}) == 0

    assert await applications(db_session) == []
    assert "no demo job opening" in logged(caplog)
