"""``POST /v1/recruiter/applications/{id}/reject`` (T-BE-05.04, HTTP layer).

Spec 002-postulaciones §4, §8, §9.2, §10.1, §10.5, §11, §12; RF-F6-01
CA-F6-01-01/02; CA-API-31, CA-API-32. The service rules are tested in
``test_applications_reject.py``; here the HTTP layer and the hook wiring.
"""

import logging

import pytest
from sqlalchemy import select

from app.main import app
from app.models import Application
from app.models.enums import ApplicationStage as Stage
from app.services import applications as applications_service
from tests.helpers import (
    DETAIL_KEYS,
    MISSING_ID,
    add_application,
    closed_opening,
    published_opening,
)

REJECT_PATH = "/v1/recruiter/applications/{application_id}/reject"
SECRET_NOTE = "nota interna secreta"


def reject_url(application_id) -> str:
    return f"/v1/recruiter/applications/{application_id}/reject"


async def stored(db_session, application_id):
    db_session.expire_all()
    result = await db_session.execute(
        select(
            Application.stage,
            Application.rejection_reasons,
            Application.rejection_internal_note,
            Application.updated_at,
        ).where(Application.id == application_id)
    )
    return result.one()


@pytest.fixture
async def opening(db_session, recruiter, skills):
    return await published_opening(db_session, recruiter, skills)


async def make(db_session, opening, **kwargs):
    row = await add_application(db_session, opening.id, **kwargs)
    await db_session.commit()
    return row.id


# --- 200 ----------------------------------------------------------------------------


async def test_reject_returns_the_detail_with_reasons_and_note(
    client, auth_headers, db_session, opening
):
    # spec 002 §9.2 · CA-F6-01-01 · CA-API-31 · CA-API-32
    row_id = await make(db_session, opening)
    response = await client.post(
        reject_url(row_id),
        json={
            "reasons": ["missing_required_skills", "other"],
            "internal_note": "Falta Git",
        },
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert set(data) == DETAIL_KEYS
    assert data["id"] == str(row_id)
    assert data["stage"] == "rejected"
    assert data["rejection_reasons"] == ["missing_required_skills", "other"]
    assert data["rejection_internal_note"] == "Falta Git"
    assert data["job_opening"]["id"] == str(opening.id)
    assert response.headers.get_list("Cache-Control") == ["no-store"]


@pytest.mark.parametrize(
    "stage", [Stage.RECEIVED, Stage.IN_REVIEW, Stage.INTERVIEW, Stage.OFFER]
)
async def test_reject_works_from_every_active_stage(
    client, auth_headers, db_session, opening, stage
):
    # spec 002 §8
    row_id = await make(db_session, opening, stage=stage)
    response = await client.post(
        reject_url(row_id), json={"reasons": ["other"]}, headers=auth_headers
    )
    assert response.status_code == 200, response.text
    assert response.json()["stage"] == "rejected"


async def test_reject_without_a_note_returns_null_note(
    client, auth_headers, db_session, opening
):
    # spec 002 §10.1: internal_note is optional
    row_id = await make(db_session, opening)
    response = await client.post(
        reject_url(row_id), json={"reasons": ["other"]}, headers=auth_headers
    )
    assert response.status_code == 200, response.text
    assert response.json()["rejection_internal_note"] is None


@pytest.mark.parametrize("blank", ["", " ", " \t\n  "])
async def test_reject_with_a_blank_note_saves_null(
    client, auth_headers, db_session, opening, blank
):
    # spec 002 §10.1: blank -> NULL
    row_id = await make(db_session, opening)
    response = await client.post(
        reject_url(row_id),
        json={"reasons": ["other"], "internal_note": blank},
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["rejection_internal_note"] is None
    assert (await stored(db_session, row_id)).rejection_internal_note is None


async def test_reject_trims_the_note(client, auth_headers, db_session, opening):
    # spec 002 §10.1
    row_id = await make(db_session, opening)
    response = await client.post(
        reject_url(row_id),
        json={"reasons": ["other"], "internal_note": " \t nota \n"},
        headers=auth_headers,
    )
    assert response.json()["rejection_internal_note"] == "nota"


async def test_reject_accepts_a_note_of_2000_characters(
    client, auth_headers, db_session, opening
):
    # spec 002 §10.1: <= 2000
    row_id = await make(db_session, opening)
    response = await client.post(
        reject_url(row_id),
        json={"reasons": ["other"], "internal_note": "x" * 2000},
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text


async def test_reject_works_on_an_application_of_a_closed_opening(
    client, auth_headers, db_session, recruiter, skills
):
    # spec 002 §8, §9.2: no rule by opening status
    closed = await closed_opening(db_session, recruiter, skills)
    row_id = await make(db_session, closed)
    response = await client.post(
        reject_url(row_id), json={"reasons": ["other"]}, headers=auth_headers
    )
    assert response.status_code == 200, response.text
    assert response.json()["job_opening"]["status"] == "closed"


async def test_reject_is_persisted_with_a_commit(
    client, auth_headers, db_session, opening
):
    # spec 002 §10.5: a rollback after the request cannot undo it
    row_id = await make(db_session, opening)
    response = await client.post(
        reject_url(row_id),
        json={"reasons": ["position_filled"], "internal_note": "nota"},
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    await db_session.rollback()
    row = await stored(db_session, row_id)
    assert row.stage == Stage.REJECTED
    assert row.rejection_reasons == ["position_filled"]
    assert row.rejection_internal_note == "nota"


# --- 422 ----------------------------------------------------------------------------


async def test_empty_reasons_is_422_rejection_reason_required(
    client, auth_headers, db_session, opening
):
    # spec 002 §10.1, §11 · CA-F6-01-02 · CA-API-31
    row_id = await make(db_session, opening)
    before = await stored(db_session, row_id)
    response = await client.post(
        reject_url(row_id), json={"reasons": []}, headers=auth_headers
    )
    assert response.status_code == 422
    assert response.json()["code"] == "rejection_reason_required"
    assert await stored(db_session, row_id) == before


@pytest.mark.parametrize("application_id", [MISSING_ID, "not-a-uuid"])
async def test_empty_reasons_are_checked_before_the_application(
    client, auth_headers, application_id
):
    # spec 002 §10.5: body first, so 422 and not 404
    response = await client.post(
        reject_url(application_id), json={"reasons": []}, headers=auth_headers
    )
    assert response.status_code == 422
    assert response.json()["code"] == "rejection_reason_required"


async def test_empty_reasons_on_a_rejected_application_is_422_not_409(
    client, auth_headers, db_session, opening
):
    # spec 002 §10.5
    row_id = await make(db_session, opening, stage=Stage.REJECTED)
    response = await client.post(
        reject_url(row_id), json={"reasons": []}, headers=auth_headers
    )
    assert response.status_code == 422
    assert response.json()["code"] == "rejection_reason_required"


@pytest.mark.parametrize(
    "body",
    [
        {"reasons": ["unknown"]},
        {"reasons": ["OTHER"]},
        {"reasons": [" other"]},
        {"reasons": [""]},
        {"reasons": [None]},
        {"reasons": [0]},
        {"reasons": [False]},
        {"reasons": [[]]},
        {"reasons": ["other", "other"]},
        {"reasons": ["other", "position_filled", "other"]},
        {"reasons": "other"},
        {"reasons": 0},
        {"reasons": False},
        {"reasons": {}},
        {"reasons": None},
        {},
        {"internal_note": "x"},
        {"reasons": ["other"], "internal_note": "x" * 2001},
        {"reasons": ["other"], "internal_note": 0},
        {"reasons": ["other"], "internal_note": False},
        {"reasons": ["other"], "internal_note": []},
        {"reasons": ["other"], "internal_note": {}},
        {"reasons": ["other"], "internal_note": "a\u0000b"},
        {"reasons": ["other"], "stage": "rejected"},
        {"reasons": ["other"], "extra": 1},
    ],
    ids=repr,
)
async def test_reject_with_an_invalid_body_is_422_and_changes_nothing(
    client, auth_headers, db_session, opening, body
):
    # spec 002 §10.1 (extra="forbid"), §12 · CA-API-31
    row_id = await make(db_session, opening)
    before = await stored(db_session, row_id)
    response = await client.post(reject_url(row_id), json=body, headers=auth_headers)
    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"
    assert await stored(db_session, row_id) == before


async def test_repeated_reasons_report_duplicate_value_on_reasons(
    client, auth_headers, db_session, opening
):
    # spec 002 §10.1 · plan P-07 · CA-API-31
    row_id = await make(db_session, opening)
    response = await client.post(
        reject_url(row_id),
        json={"reasons": ["other", "other"]},
        headers=auth_headers,
    )
    assert response.status_code == 422
    data = response.json()
    assert data["code"] == "validation_error"
    assert data["fields"]["reasons"] == ["duplicate_value"]


@pytest.mark.parametrize(
    "note",
    ["<script>alert(1)</script>", "hola <b>negrita</b>", "   <p>texto", "<!-- x -->"],
)
async def test_a_note_with_html_is_422_html_not_allowed_and_not_echoed(
    client, auth_headers, db_session, opening, note
):
    # spec 002 §10.1, §11, §12
    row_id = await make(db_session, opening)
    before = await stored(db_session, row_id)
    response = await client.post(
        reject_url(row_id),
        json={"reasons": ["other"], "internal_note": note},
        headers=auth_headers,
    )
    assert response.status_code == 422
    data = response.json()
    assert data["code"] == "html_not_allowed"
    assert data["fields"] == {"internal_note": ["html_not_allowed"]}
    assert note.strip() not in response.text
    assert await stored(db_session, row_id) == before


@pytest.mark.parametrize(
    "body",
    [
        {"reasons": ["SENT-VALUE-9f2c"]},
        {"reasons": ["other"], "internal_note": "x" * 2001},
        {"reasons": ["other"], "internal_note": "<b>SENT-VALUE-9f2c</b>"},
        {"reasons": ["other"], "extra": "SENT-VALUE-9f2c"},
        {"reasons": ["other", "other"], "internal_note": "SENT-VALUE-9f2c" + "\u0000"},
    ],
    ids=repr,
)
async def test_reject_422_does_not_echo_the_sent_values(
    client, auth_headers, db_session, opening, caplog, body
):
    # spec 002 §12: neither the response nor the logs carry what was sent
    row_id = await make(db_session, opening)
    caplog.set_level(logging.DEBUG)
    response = await client.post(reject_url(row_id), json=body, headers=auth_headers)
    assert response.status_code == 422
    assert "SENT-VALUE-9f2c" not in response.text
    assert "SENT-VALUE-9f2c" not in caplog.text
    assert "x" * 50 not in response.text


@pytest.mark.parametrize(
    "content", [b"", b"not json", b'["other"]', b'"other"', b"null"], ids=repr
)
async def test_reject_with_a_non_object_body_is_422(
    client, auth_headers, db_session, opening, content
):
    # spec 002 §10.1, §11
    row_id = await make(db_session, opening)
    response = await client.post(
        reject_url(row_id),
        content=content,
        headers=auth_headers | {"Content-Type": "application/json"},
    )
    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"


# --- 409 / 404 / order --------------------------------------------------------------


async def test_rejecting_twice_is_409_and_keeps_the_first_rejection(
    client, auth_headers, db_session, opening
):
    # spec 002 §8 (rejected is final) · CA-API-31
    row_id = await make(db_session, opening)
    first = await client.post(
        reject_url(row_id),
        json={"reasons": ["position_filled"], "internal_note": "primera"},
        headers=auth_headers,
    )
    assert first.status_code == 200, first.text
    second = await client.post(
        reject_url(row_id),
        json={"reasons": ["other"], "internal_note": "segunda"},
        headers=auth_headers,
    )
    assert second.status_code == 409
    assert second.json()["code"] == "invalid_stage_transition"
    row = await stored(db_session, row_id)
    assert row.rejection_reasons == ["position_filled"]
    assert row.rejection_internal_note == "primera"


@pytest.mark.parametrize("application_id", [MISSING_ID, "not-a-uuid", "123"])
async def test_reject_of_a_missing_application_is_404(
    client, auth_headers, application_id
):
    # spec 002 §10.5 · CA-API-32
    response = await client.post(
        reject_url(application_id), json={"reasons": ["other"]}, headers=auth_headers
    )
    assert response.status_code == 404
    assert response.json()["code"] == "application_not_found"


@pytest.mark.parametrize("application_id", [MISSING_ID, "not-a-uuid"])
async def test_an_invalid_body_is_checked_before_the_application_exists(
    client, auth_headers, application_id
):
    # spec 002 §10.5: body first, then the application
    response = await client.post(
        reject_url(application_id), json={"reasons": ["nope"]}, headers=auth_headers
    )
    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"


async def test_an_invalid_body_on_a_rejected_application_is_422_not_409(
    client, auth_headers, db_session, opening
):
    # spec 002 §10.5
    row_id = await make(db_session, opening, stage=Stage.REJECTED)
    response = await client.post(
        reject_url(row_id), json={"reasons": ["nope"]}, headers=auth_headers
    )
    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"


# --- 401 ----------------------------------------------------------------------------
# Without a session the parametrized test in test_job_openings.py covers the route.


async def test_reject_with_an_invalid_token_is_401_and_changes_nothing(
    client, db_session, opening
):
    # spec 002 §9.2
    row_id = await make(db_session, opening)
    response = await client.post(
        reject_url(row_id),
        json={"reasons": ["other"]},
        headers={"Authorization": "Bearer not-a-real-token"},
    )
    assert response.status_code == 401
    assert response.json()["code"] == "authentication_required"
    assert (await stored(db_session, row_id)).stage == Stage.RECEIVED


async def test_reject_without_a_session_does_not_call_the_hook(
    client, db_session, opening, monkeypatch
):
    # spec 002 §4
    calls = []

    async def spy(session, application_id, provider):
        calls.append(application_id)

    monkeypatch.setattr(applications_service, "on_application_rejected", spy)
    row_id = await make(db_session, opening)
    response = await client.post(reject_url(row_id), json={"reasons": ["other"]})
    assert response.status_code == 401
    assert calls == []


# --- on_application_rejected through the route ---------------------------------------


async def test_reject_calls_on_application_rejected_once_with_the_id_after_the_commit(
    client, auth_headers, db_session, opening, monkeypatch
):
    # spec 002 §4 · plan §7.4
    row_id = await make(db_session, opening)
    calls = []

    async def spy(session, application_id, provider):
        calls.append((application_id, db_session.in_transaction()))

    monkeypatch.setattr(applications_service, "on_application_rejected", spy)
    response = await client.post(
        reject_url(row_id), json={"reasons": ["other"]}, headers=auth_headers
    )
    assert response.status_code == 200, response.text
    assert calls == [(row_id, False)]


@pytest.mark.parametrize(
    ("current", "body", "status"),
    [
        (Stage.REJECTED, {"reasons": ["other"]}, 409),
        (Stage.RECEIVED, {"reasons": []}, 422),
        (Stage.RECEIVED, {"reasons": ["nope"]}, 422),
    ],
    ids=["409", "422-empty", "422-invalid"],
)
async def test_reject_errors_do_not_call_the_hook(
    client, auth_headers, db_session, opening, monkeypatch, current, body, status
):
    # spec 002 §4
    row_id = await make(db_session, opening, stage=current)
    calls = []

    async def spy(session, application_id, provider):
        calls.append(application_id)

    monkeypatch.setattr(applications_service, "on_application_rejected", spy)
    response = await client.post(reject_url(row_id), json=body, headers=auth_headers)
    assert response.status_code == status
    assert calls == []


async def test_reject_404_does_not_call_the_hook(client, auth_headers, monkeypatch):
    calls = []

    async def spy(session, application_id, provider):
        calls.append(application_id)

    monkeypatch.setattr(applications_service, "on_application_rejected", spy)
    response = await client.post(
        reject_url(MISSING_ID), json={"reasons": ["other"]}, headers=auth_headers
    )
    assert response.status_code == 404
    assert calls == []


async def test_reject_returns_200_and_logs_no_data_when_the_hook_fails(
    client, auth_headers, db_session, opening, monkeypatch, caplog
):
    # spec 002 §4, §12 · CA-B-07-12 precedent
    row_id = await make(db_session, opening, github_username="lucia-gh")

    async def failing(session, application_id, provider):
        raise RuntimeError("zq-hook-failure")

    monkeypatch.setattr(applications_service, "on_application_rejected", failing)
    caplog.set_level(logging.DEBUG)
    response = await client.post(
        reject_url(row_id),
        json={"reasons": ["other"], "internal_note": SECRET_NOTE},
        headers=auth_headers,
    )

    assert response.status_code == 200, response.text
    data = response.json()
    assert data["stage"] == "rejected"
    assert data["rejection_internal_note"] == SECRET_NOTE
    await db_session.rollback()
    assert (await stored(db_session, row_id)).stage == Stage.REJECTED
    errors = [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert errors
    assert str(row_id) in caplog.text
    for secret in ("lucia@example.com", "Lucía", "Gómez", "lucia-gh", SECRET_NOTE):
        assert secret not in caplog.text


@pytest.mark.parametrize("outcome", ["200", "409", "422", "404"])
async def test_reject_logs_no_candidate_data_nor_the_note(
    client, auth_headers, db_session, opening, caplog, outcome
):
    # spec 002 §12
    stage = Stage.REJECTED if outcome == "409" else Stage.RECEIVED
    row_id = await make(db_session, opening, stage=stage, github_username="lucia-gh")
    target = MISSING_ID if outcome == "404" else row_id
    reasons = ["nope"] if outcome == "422" else ["other"]
    caplog.set_level(logging.DEBUG)
    await client.post(
        reject_url(target),
        json={"reasons": reasons, "internal_note": SECRET_NOTE},
        headers=auth_headers,
    )
    for secret in ("lucia@example.com", "Lucía", "Gómez", "lucia-gh", SECRET_NOTE):
        assert secret not in caplog.text


# --- OpenAPI ------------------------------------------------------------------------


def test_openapi_documents_the_reject_route_and_its_responses():
    # plan §6.2
    operation = app.openapi()["paths"][REJECT_PATH]["post"]
    responses = operation["responses"]
    ok = responses["200"]["content"]["application/json"]["schema"]
    assert ok == {"$ref": "#/components/schemas/ApplicationDetail"}
    for code in ("401", "404", "409", "422"):
        error = responses[code]["content"]["application/json"]["schema"]
        assert error == {"$ref": "#/components/schemas/ErrorResponse"}, code
    body = operation["requestBody"]["content"]["application/json"]["schema"]
    assert body == {"$ref": "#/components/schemas/RejectRequest"}
    assert operation["security"] == [{"HTTPBearer": []}]
    assert [p["name"] for p in operation["parameters"]] == ["application_id"]


def test_openapi_reject_request_schema():
    # plan §6.3, spec 002 §10.1: reasons required, note optional, no extra fields
    schemas = app.openapi()["components"]["schemas"]
    schema = schemas["RejectRequest"]
    assert set(schema["properties"]) == {"reasons", "internal_note"}
    assert schema["required"] == ["reasons"]
    assert schema["additionalProperties"] is False
    reasons = schema["properties"]["reasons"]
    assert reasons["type"] == "array"
    assert reasons["items"] == {"$ref": "#/components/schemas/RejectionReason"}
    assert schemas["RejectionReason"]["enum"] == [
        "missing_required_skills",
        "seniority_mismatch",
        "position_filled",
        "other",
    ]
    note = schema["properties"]["internal_note"]
    assert {"type": "string", "maxLength": 2000} in note["anyOf"]
    assert {"type": "null"} in note["anyOf"]
