"""``POST /v1/recruiter/applications/{id}/stage`` (T-BE-05.02, HTTP layer).

Spec 002-postulaciones §8, §9.2, §10.1, §10.5, §12; RF-B-09 CA-B-09-03/04/06;
CA-API-32. The transition rules are tested in ``test_applications_stage.py``;
here only the HTTP layer.
"""

import logging
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, update

from app.main import app
from app.models import Application
from app.models.enums import ApplicationStage as Stage
from tests.helpers import add_application, closed_opening, published_opening
from tests.test_recruiter_applications import DETAIL_KEYS, MISSING_ID

STAGE_PATH = "/v1/recruiter/applications/{application_id}/stage"


def stage_url(application_id) -> str:
    return f"/v1/recruiter/applications/{application_id}/stage"


async def stored(db_session, application_id):
    db_session.expire_all()
    result = await db_session.execute(
        select(Application.stage, Application.updated_at).where(
            Application.id == application_id
        )
    )
    return result.one()


@pytest.fixture
async def opening(db_session, recruiter, skills):
    return await published_opening(db_session, recruiter, skills)


# --- 200 ----------------------------------------------------------------------------


@pytest.mark.parametrize("new", ["in_review", "interview", "offer"])
async def test_stage_change_returns_the_updated_detail(
    client, auth_headers, db_session, opening, new
):
    # spec 002 §9.2 · RF-B-09 · CA-B-09-04 · CA-API-32
    row = await add_application(db_session, opening.id)
    await db_session.commit()
    row_id = str(row.id)

    response = await client.post(
        stage_url(row_id), json={"stage": new}, headers=auth_headers
    )

    assert response.status_code == 200, response.text
    data = response.json()
    assert set(data) == DETAIL_KEYS
    assert data["id"] == row_id
    assert data["stage"] == new
    assert data["job_opening"]["id"] == str(opening.id)
    assert response.headers.get_list("Cache-Control") == ["no-store"]


async def test_stage_change_can_skip_stages(client, auth_headers, db_session, opening):
    # spec 002 §8 · CA-B-09-04: received -> offer
    row = await add_application(db_session, opening.id)
    await db_session.commit()
    response = await client.post(
        stage_url(row.id), json={"stage": "offer"}, headers=auth_headers
    )
    assert response.status_code == 200, response.text
    assert response.json()["stage"] == "offer"


async def test_stage_change_works_on_an_application_of_a_closed_opening(
    client, auth_headers, db_session, recruiter, skills
):
    # spec 002 §8, §9.2: no rule by opening status
    closed = await closed_opening(db_session, recruiter, skills)
    row = await add_application(db_session, closed.id)
    await db_session.commit()
    response = await client.post(
        stage_url(row.id), json={"stage": "in_review"}, headers=auth_headers
    )
    assert response.status_code == 200, response.text
    assert response.json()["stage"] == "in_review"
    assert response.json()["job_opening"]["status"] == "closed"


async def test_stage_change_response_updated_at_is_after_created_at(
    client, auth_headers, db_session, opening
):
    # spec 002 §14 CA-B-09-03; created_at and updated_at moved to the past first
    # because the test runs in one transaction (plan §11)
    row = await add_application(db_session, opening.id)
    past = datetime.now(UTC) - timedelta(days=2)
    await db_session.execute(
        update(Application)
        .where(Application.id == row.id)
        .values(created_at=past, updated_at=past)
        .execution_options(synchronize_session=False)
    )
    await db_session.commit()
    response = await client.post(
        stage_url(row.id), json={"stage": "in_review"}, headers=auth_headers
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert datetime.fromisoformat(data["updated_at"]) > datetime.fromisoformat(
        data["created_at"]
    )


async def test_stage_change_is_persisted_with_a_commit(
    client, auth_headers, db_session, opening
):
    # spec 002 §10.5: a rollback after the request cannot undo the change
    row = await add_application(db_session, opening.id)
    await db_session.commit()
    row_id = row.id
    response = await client.post(
        stage_url(row_id), json={"stage": "interview"}, headers=auth_headers
    )
    assert response.status_code == 200, response.text
    await db_session.rollback()
    assert (await stored(db_session, row_id)).stage == Stage.INTERVIEW


# --- 422 ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "body",
    [
        {"stage": "rejected"},
        {"stage": "received"},
        {"stage": "archived"},
        {"stage": "OFFER"},
        {"stage": " offer"},
        {"stage": "offer\n"},
        {"stage": ""},
        {"stage": "   "},
        {"stage": 0},
        {"stage": 1},
        {"stage": False},
        {"stage": True},
        {"stage": []},
        {"stage": {}},
        {"stage": ["offer"]},
        {"stage": None},
        {},
        {"stage": "offer", "extra": 1},
        {"stage": "offer", "reasons": ["other"]},
    ],
    ids=repr,
)
async def test_stage_change_with_an_invalid_body_is_422_and_changes_nothing(
    client, auth_headers, db_session, opening, body
):
    # spec 002 §8, §10.1 (extra="forbid"), §12 · CA-B-09-04
    row = await add_application(db_session, opening.id)
    await db_session.commit()
    row_id = row.id
    before = await stored(db_session, row_id)

    response = await client.post(stage_url(row_id), json=body, headers=auth_headers)

    assert response.status_code == 422
    data = response.json()
    assert data["code"] == "validation_error"
    assert await stored(db_session, row_id) == before


@pytest.mark.parametrize(
    "sent", ["rejected", "received", "SENT-VALUE-9f2c", " offer", "x" * 40]
)
async def test_stage_422_does_not_echo_the_sent_value(
    client, auth_headers, db_session, opening, sent, caplog
):
    # spec 002 §12: the 422 does not include the value sent (response nor logs)
    row = await add_application(db_session, opening.id)
    await db_session.commit()
    caplog.set_level(logging.DEBUG)
    response = await client.post(
        stage_url(row.id), json={"stage": sent}, headers=auth_headers
    )
    assert response.status_code == 422
    assert sent not in response.text
    assert sent not in caplog.text
    assert list(response.json()["fields"]) == ["stage"]


async def test_stage_422_for_an_extra_field_does_not_echo_its_value(
    client, auth_headers, db_session, opening
):
    # spec 002 §10.1, §12
    row = await add_application(db_session, opening.id)
    await db_session.commit()
    response = await client.post(
        stage_url(row.id),
        json={"stage": "offer", "note": "SECRET-NOTE-31"},
        headers=auth_headers,
    )
    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"
    assert "SECRET-NOTE-31" not in response.text


@pytest.mark.parametrize(
    "content", [b"", b"not json", b'["offer"]', b'"offer"', b"null"], ids=repr
)
async def test_stage_change_with_a_non_object_body_is_422(
    client, auth_headers, db_session, opening, content
):
    # spec 002 §10.1, §11
    row = await add_application(db_session, opening.id)
    await db_session.commit()
    response = await client.post(
        stage_url(row.id),
        content=content,
        headers=auth_headers | {"Content-Type": "application/json"},
    )
    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"


# --- 409 ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("current", "new"),
    [
        (Stage.INTERVIEW, "in_review"),
        (Stage.INTERVIEW, "interview"),
        (Stage.REJECTED, "offer"),
    ],
    ids=["backwards", "repeat", "from-rejected"],
)
async def test_stage_change_that_does_not_move_forward_is_409_and_changes_nothing(
    client, auth_headers, db_session, opening, current, new
):
    # spec 002 §8 · CA-B-09-04
    row = await add_application(db_session, opening.id, stage=current)
    await db_session.commit()
    row_id = row.id
    before = await stored(db_session, row_id)

    response = await client.post(
        stage_url(row_id), json={"stage": new}, headers=auth_headers
    )

    assert response.status_code == 409
    assert response.json()["code"] == "invalid_stage_transition"
    assert await stored(db_session, row_id) == before


# --- 404 and order of checks (§10.5) ------------------------------------------------


@pytest.mark.parametrize("application_id", [MISSING_ID, "not-a-uuid", "123"])
async def test_stage_change_of_a_missing_application_is_404(
    client, auth_headers, application_id
):
    # spec 002 §10.5 · CA-API-32
    response = await client.post(
        stage_url(application_id), json={"stage": "offer"}, headers=auth_headers
    )
    assert response.status_code == 404
    assert response.json()["code"] == "application_not_found"


@pytest.mark.parametrize("application_id", [MISSING_ID, "not-a-uuid"])
@pytest.mark.parametrize(
    "body", [{"stage": "rejected"}, {}, {"stage": "offer", "x": 1}]
)
async def test_invalid_body_is_checked_before_the_application_exists(
    client, auth_headers, application_id, body
):
    # spec 002 §10.5: body first, then the application
    response = await client.post(
        stage_url(application_id), json=body, headers=auth_headers
    )
    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"


async def test_invalid_body_is_checked_before_the_transition(
    client, auth_headers, db_session, opening
):
    # spec 002 §10.5: `rejected` on a rejected application is 422, not 409
    row = await add_application(db_session, opening.id, stage=Stage.REJECTED)
    await db_session.commit()
    response = await client.post(
        stage_url(row.id), json={"stage": "rejected"}, headers=auth_headers
    )
    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"


# --- 401 / logs ---------------------------------------------------------------------
# Without a session the parametrized test in test_job_openings.py covers the route.


async def test_stage_change_with_an_invalid_token_is_401_and_changes_nothing(
    client, db_session, opening
):
    # spec 002 §9.2
    row = await add_application(db_session, opening.id)
    await db_session.commit()
    row_id = row.id
    response = await client.post(
        stage_url(row_id),
        json={"stage": "offer"},
        headers={"Authorization": "Bearer not-a-real-token"},
    )
    assert response.status_code == 401
    assert response.json()["code"] == "authentication_required"
    assert (await stored(db_session, row_id)).stage == Stage.RECEIVED


@pytest.mark.parametrize(
    ("current", "body"),
    [
        (Stage.RECEIVED, {"stage": "offer"}),
        (Stage.OFFER, {"stage": "in_review"}),
        (Stage.RECEIVED, {"stage": "rejected"}),
    ],
    ids=["200", "409", "422"],
)
async def test_stage_change_logs_no_candidate_data(
    client, auth_headers, db_session, opening, caplog, current, body
):
    # spec 002 §12: no email, name, usernames or internal notes in logs
    row = await add_application(
        db_session,
        opening.id,
        stage=current,
        github_username="lucia-gh",
        rejection_internal_note="nota interna secreta",
    )
    await db_session.commit()
    caplog.set_level(logging.DEBUG)
    await client.post(stage_url(row.id), json=body, headers=auth_headers)
    for secret in (
        "lucia@example.com",
        "Lucía",
        "Gómez",
        "lucia-gh",
        "nota interna secreta",
    ):
        assert secret not in caplog.text


# --- OpenAPI ------------------------------------------------------------------------


def test_openapi_documents_the_stage_route_and_its_responses():
    # plan §6.2
    operation = app.openapi()["paths"][STAGE_PATH]["post"]
    responses = operation["responses"]
    ok = responses["200"]["content"]["application/json"]["schema"]
    assert ok == {"$ref": "#/components/schemas/ApplicationDetail"}
    for code in ("401", "404", "409", "422"):
        error = responses[code]["content"]["application/json"]["schema"]
        assert error == {"$ref": "#/components/schemas/ErrorResponse"}, code
    body = operation["requestBody"]["content"]["application/json"]["schema"]
    assert body == {"$ref": "#/components/schemas/StageChangeRequest"}
    assert operation["security"] == [{"HTTPBearer": []}]
    assert [p["name"] for p in operation["parameters"]] == ["application_id"]


def test_openapi_stage_change_request_only_allows_the_three_targets():
    # plan §6.3: Literal["in_review", "interview", "offer"], nothing else
    schema = app.openapi()["components"]["schemas"]["StageChangeRequest"]
    assert set(schema["properties"]) == {"stage"}
    assert schema["properties"]["stage"]["enum"] == [
        "in_review",
        "interview",
        "offer",
    ]
    assert schema["required"] == ["stage"]
    assert schema["additionalProperties"] is False
