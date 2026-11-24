"""``/reject`` sets ``rejected_at`` (T-BE-00.05): spec 005 §4 (change in 002),
§5 (database clock), RF-F6-05.3; plan P-19.
"""

import pytest
from sqlalchemy import select

from app.models import Application
from tests.helpers import add_application, published_opening


def reject_url(application_id) -> str:
    return f"/v1/recruiter/applications/{application_id}/reject"


def stage_url(application_id) -> str:
    return f"/v1/recruiter/applications/{application_id}/stage"


@pytest.fixture
async def opening(db_session, recruiter, skills):
    return await published_opening(db_session, recruiter, skills)


async def stored(db_session, application_id):
    db_session.expire_all()
    result = await db_session.execute(
        select(Application.rejected_at, Application.updated_at).where(
            Application.id == application_id
        )
    )
    return result.one()


async def test_reject_sets_rejected_at_with_the_database_clock(
    client, auth_headers, db_session, opening
):
    """Spec 005 §5: ``rejected_at`` comes from the database clock, in the same
    transaction as the rejection (so it equals that transaction's ``updated_at``)."""
    row_id = (await add_application(db_session, opening.id)).id
    await db_session.commit()
    assert (await stored(db_session, row_id)).rejected_at is None

    response = await client.post(
        reject_url(row_id),
        json={"reasons": ["position_filled"]},
        headers=auth_headers,
    )

    assert response.status_code == 200, response.text
    rejected_at, updated_at = await stored(db_session, row_id)
    assert rejected_at is not None
    assert rejected_at.tzinfo is not None
    assert rejected_at == updated_at


async def test_stage_change_does_not_set_rejected_at(
    client, auth_headers, db_session, opening
):
    """Only the rejection sets it (RF-F6-05.3: no ``rejected_at`` → never overdue)."""
    row_id = (await add_application(db_session, opening.id)).id
    await db_session.commit()

    response = await client.post(
        stage_url(row_id), json={"stage": "in_review"}, headers=auth_headers
    )

    assert response.status_code == 200, response.text
    assert (await stored(db_session, row_id)).rejected_at is None


async def test_second_reject_is_409_and_keeps_rejected_at(
    client, auth_headers, db_session, opening
):
    """A second ``/reject`` must not reset the overdue clock (RF-F6-05)."""
    row_id = (await add_application(db_session, opening.id)).id
    await db_session.commit()
    first = await client.post(
        reject_url(row_id), json={"reasons": ["other"]}, headers=auth_headers
    )
    assert first.status_code == 200, first.text
    before = (await stored(db_session, row_id)).rejected_at

    second = await client.post(
        reject_url(row_id), json={"reasons": ["other"]}, headers=auth_headers
    )

    assert second.status_code == 409, second.text
    assert (await stored(db_session, row_id)).rejected_at == before
