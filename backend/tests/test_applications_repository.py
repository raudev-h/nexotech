"""Applications repository: ``email_exists`` (T-BE-02.03) and
``get_by_tracking_token_hash`` (T-BE-03.02), plan §7.2."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.security import hash_session_token
from app.models import Application, SkillEvidence
from app.models.enums import CodeHostingProvider, EvidenceSource
from app.repositories import applications as applications_repository
from tests.helpers import add_application, create


async def test_email_exists_is_true_for_the_same_email_in_the_same_job_opening(
    db_session, recruiter, skills
):
    # spec 002 §10.2 step 5
    opening = await create(db_session, recruiter, skills)
    await add_application(db_session, opening.id, "lucia@example.com")
    assert await applications_repository.email_exists(
        db_session, opening.id, "lucia@example.com"
    )


async def test_email_exists_is_false_for_another_email(db_session, recruiter, skills):
    opening = await create(db_session, recruiter, skills)
    await add_application(db_session, opening.id, "otra@example.com")
    assert not await applications_repository.email_exists(
        db_session, opening.id, "lucia@example.com"
    )


async def test_email_exists_is_false_for_the_same_email_in_another_job_opening(
    db_session, recruiter, skills
):
    # CA-API-22
    first = await create(db_session, recruiter, skills)
    second = await create(db_session, recruiter, skills)
    await add_application(db_session, first.id, "lucia@example.com")
    assert not await applications_repository.email_exists(
        db_session, second.id, "lucia@example.com"
    )


async def test_email_exists_is_false_without_applications(
    db_session, recruiter, skills
):
    opening = await create(db_session, recruiter, skills)
    assert not await applications_repository.email_exists(
        db_session, opening.id, "lucia@example.com"
    )
    assert not await applications_repository.email_exists(
        db_session, uuid.uuid4(), "lucia@example.com"
    )


def declared(application, skill_id) -> SkillEvidence:
    return SkillEvidence(
        application_id=application.id,
        skill_id=skill_id,
        source=EvidenceSource.DECLARED,
    )


def detected(application, skill_id) -> SkillEvidence:
    # CHECK detected_has_repository_data: provider and repo/evidence urls are required.
    return SkillEvidence(
        application_id=application.id,
        skill_id=skill_id,
        source=EvidenceSource.DETECTED,
        provider=CodeHostingProvider.GITHUB,
        repository_full_name="octocat/hello",
        repository_url="https://github.com/octocat/hello",
        evidence_url="https://github.com/octocat/hello",
    )


# --- get_by_tracking_token_hash (T-BE-03.02, plan §7.2) -----------------------------


async def test_repository_finds_the_application_by_token_hash_with_relations_loaded(
    db_session, recruiter, skills
):
    # spec 002 §7, plan §7.2: lazy="raise" relations must be usable after the call
    opening = await create(db_session, recruiter, skills)
    application = await add_application(db_session, opening.id)
    db_session.add(declared(application, skills["fastapi"]))
    await db_session.flush()

    found = await applications_repository.get_by_tracking_token_hash(
        db_session, application.tracking_token_hash
    )

    assert found is not None
    assert found.id == application.id
    assert found.job_opening.id == opening.id
    assert [e.skill_id for e in found.skill_evidence] == [skills["fastapi"]]
    assert found.skill_evidence[0].skill.id == skills["fastapi"]
    assert found.skill_evidence[0].skill.name


async def test_repository_loads_only_declared_evidence_not_detected(
    db_session, recruiter, skills
):
    # plan §7.2: selectinload(skill_evidence.and_(source == declared))
    opening = await create(db_session, recruiter, skills)
    application = await add_application(db_session, opening.id)
    db_session.add_all(
        [
            declared(application, skills["fastapi"]),
            detected(application, skills["docker"]),
            detected(application, skills["fastapi"]),
        ]
    )
    await db_session.flush()

    found = await applications_repository.get_by_tracking_token_hash(
        db_session, application.tracking_token_hash
    )

    assert found is not None
    assert [e.source for e in found.skill_evidence] == [EvidenceSource.DECLARED]
    assert [e.skill_id for e in found.skill_evidence] == [skills["fastapi"]]


async def test_repository_returns_an_empty_evidence_list_without_declared_skills(
    db_session, recruiter, skills
):
    opening = await create(db_session, recruiter, skills)
    application = await add_application(db_session, opening.id)
    db_session.add(detected(application, skills["docker"]))
    await db_session.flush()

    found = await applications_repository.get_by_tracking_token_hash(
        db_session, application.tracking_token_hash
    )

    assert found is not None
    assert found.skill_evidence == []


async def test_repository_returns_none_for_an_unknown_hash(
    db_session, recruiter, skills
):
    opening = await create(db_session, recruiter, skills)
    await add_application(db_session, opening.id)
    assert (
        await applications_repository.get_by_tracking_token_hash(
            db_session, hash_session_token("nobody-has-this-token")
        )
        is None
    )


async def test_repository_returns_only_declared_evidence_even_if_detected_is_already_loaded(
    db_session, recruiter, skills
):
    # plan §7.2: populate_existing must overwrite a collection already in the session
    opening = await create(db_session, recruiter, skills)
    application = await add_application(db_session, opening.id)
    db_session.add_all(
        [
            declared(application, skills["fastapi"]),
            detected(application, skills["docker"]),
            detected(application, skills["fastapi"]),
        ]
    )
    await db_session.flush()
    loaded = (
        await db_session.scalars(
            select(Application).options(selectinload(Application.skill_evidence))
        )
    ).all()
    assert len(loaded[0].skill_evidence) == 3

    found = await applications_repository.get_by_tracking_token_hash(
        db_session, application.tracking_token_hash
    )

    assert found is not None
    assert [e.source for e in found.skill_evidence] == [EvidenceSource.DECLARED]
