"""ORM relationships added without migration (T-BE-00.08, plan 002 §7.1)."""

import pytest
from sqlalchemy import select
from sqlalchemy.exc import InvalidRequestError
from sqlalchemy.orm import joinedload, selectinload

from app.models import Application, SkillEvidence
from app.models.enums import (
    AnalysisStatus,
    EvidenceSource,
    PreferredLanguage,
)
from tests.helpers import create


async def _seed(db_session, recruiter, skills):
    opening = await create(db_session, recruiter, skills)
    application = Application(
        job_opening_id=opening.id,
        candidate_name="Carla Gómez",
        candidate_email="carla@example.com",
        preferred_language=PreferredLanguage.ES,
        tracking_token_hash="a" * 64,
        analysis_status=AnalysisStatus.NOT_APPLICABLE,
    )
    db_session.add(application)
    await db_session.flush()
    db_session.add(
        SkillEvidence(
            application_id=application.id,
            skill_id=skills["fastapi"],
            source=EvidenceSource.DECLARED,
        )
    )
    await db_session.flush()
    return opening, application


async def test_application_and_evidence_relationships_load_with_options(
    db_session, recruiter, skills
):
    """T-BE-00.08, plan 002 §7.1: many-to-one to JobOpening and Skill."""
    opening, application = await _seed(db_session, recruiter, skills)

    loaded = (
        await db_session.execute(
            select(Application)
            .where(Application.id == application.id)
            .options(
                joinedload(Application.job_opening),
                selectinload(Application.skill_evidence).selectinload(
                    SkillEvidence.skill
                ),
            )
            .execution_options(populate_existing=True)
        )
    ).scalar_one()

    assert loaded.job_opening.id == opening.id
    assert [e.skill.slug for e in loaded.skill_evidence] == ["fastapi"]


async def test_application_job_opening_is_lazy_raise(db_session, recruiter, skills):
    """T-BE-00.08, plan 002 §7.1: no implicit lazy load (lazy="raise")."""
    _, application = await _seed(db_session, recruiter, skills)

    loaded = (
        await db_session.execute(
            select(Application)
            .where(Application.id == application.id)
            .execution_options(populate_existing=True)
        )
    ).scalar_one()

    with pytest.raises(InvalidRequestError):
        loaded.job_opening  # noqa: B018


async def test_skill_evidence_skill_is_lazy_raise(db_session, recruiter, skills):
    """T-BE-00.08, plan 002 §7.1: SkillEvidence.skill is lazy="raise" too."""
    _, application = await _seed(db_session, recruiter, skills)

    evidence = (
        await db_session.execute(
            select(SkillEvidence)
            .where(SkillEvidence.application_id == application.id)
            .execution_options(populate_existing=True)
        )
    ).scalar_one()

    with pytest.raises(InvalidRequestError):
        evidence.skill  # noqa: B018
