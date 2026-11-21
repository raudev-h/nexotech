"""Applications repository: ``email_exists`` (T-BE-02.03, plan §7.2)."""

import uuid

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
