"""API of the recruiter panel for applications (T-BE-04.02).

``GET /v1/recruiter/job-openings/{id}/applications``: spec 002-postulaciones
§9.2, §12. The service rules are tested in ``test_applications_service.py``;
here only the HTTP layer.
"""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import update

from app.main import app
from app.models import Application
from app.models.enums import AnalysisStatus, ApplicationStage
from tests.helpers import add_application, create, published_opening

# Fixed, not uuid4(): see tests/test_job_openings.py.
MISSING_ID = "00000000-0000-4000-8000-000000000000"
ITEM_KEYS = {
    "id",
    "candidate_name",
    "created_at",
    "stage",
    "github_username",
    "gitlab_username",
}
BASE = datetime(2026, 11, 1, tzinfo=UTC)


def url(job_opening_id) -> str:
    return f"/v1/recruiter/job-openings/{job_opening_id}/applications"


async def seed(
    db_session, job_opening_id, count, *, stage=None, prefix="cand"
) -> list[Application]:
    """``count`` applications, ``created_at`` one hour apart (oldest first)."""
    rows = []
    for index in range(count):
        row = await add_application(
            db_session, job_opening_id, email=f"{prefix}{index}@example.com"
        )
        values = {"created_at": BASE + timedelta(hours=index)}
        if stage is not None:
            values["stage"] = stage
        await db_session.execute(
            update(Application).where(Application.id == row.id).values(**values)
        )
        rows.append(row)
    return rows


# --- 200 --------------------------------------------------------------------------


async def test_list_returns_a_page_of_summaries_without_email_newest_first(
    client, auth_headers, db_session, recruiter, skills
):
    # spec 002 §9.2 · RF-B-09 · CA-API-29
    opening = await published_opening(db_session, recruiter, skills)
    rows = await seed(db_session, opening.id, 3)
    await db_session.execute(
        update(Application)
        .where(Application.id == rows[0].id)
        .values(
            github_username="octocat",
            repo_analysis_consent=True,
            analysis_status=AnalysisStatus.PENDING,
        )
    )
    expected_ids = [str(row.id) for row in reversed(rows)]
    emails = [row.candidate_email for row in rows]

    response = await client.get(url(opening.id), headers=auth_headers)

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"items", "total", "page", "page_size"}
    assert (body["total"], body["page"], body["page_size"]) == (3, 1, 20)
    assert [item["id"] for item in body["items"]] == expected_ids
    for item in body["items"]:
        assert set(item) == ITEM_KEYS
        assert item["stage"] == "received"
    assert "candidate_email" not in response.text
    assert all(email not in response.text for email in emails)
    oldest = body["items"][-1]
    assert oldest["candidate_name"] == "Lucía Gómez"
    assert oldest["github_username"] == "octocat"
    assert oldest["gitlab_username"] is None


async def test_list_has_no_store_cache_control(
    client, auth_headers, db_session, recruiter, skills
):
    # spec 002 §12 (middleware of /v1)
    opening = await published_opening(db_session, recruiter, skills)
    response = await client.get(url(opening.id), headers=auth_headers)
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"


async def test_list_only_has_the_applications_of_that_opening(
    client, auth_headers, db_session, recruiter, skills
):
    # spec 002 §9.2
    first = await published_opening(db_session, recruiter, skills)
    second = await published_opening(db_session, recruiter, skills)
    await seed(db_session, first.id, 2)
    await seed(db_session, second.id, 1)
    response = await client.get(url(second.id), headers=auth_headers)
    assert response.json()["total"] == 1


async def test_list_of_a_draft_opening_is_empty_not_an_error(
    client, auth_headers, db_session, recruiter, skills
):
    # spec 002 §9.2 · CA-API-29: draft -> 200, items []
    draft = await create(db_session, recruiter, skills)
    response = await client.get(url(draft.id), headers=auth_headers)
    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0, "page": 1, "page_size": 20}


# --- pagination ---------------------------------------------------------------------


async def test_list_is_paginated_like_the_other_lists(
    client, auth_headers, db_session, recruiter, skills
):
    # spec 002 §9.2 · same params as 001
    opening = await published_opening(db_session, recruiter, skills)
    rows = await seed(db_session, opening.id, 3)
    oldest_id = str(rows[0].id)

    response = await client.get(
        f"{url(opening.id)}?page=2&page_size=2", headers=auth_headers
    )
    body = response.json()
    assert (body["total"], body["page"], body["page_size"]) == (3, 2, 2)
    assert [item["id"] for item in body["items"]] == [oldest_id]


@pytest.mark.parametrize("query", ["page_size=51", "page_size=0", "page=0"])
async def test_list_pagination_out_of_range_is_validation_error(
    client, auth_headers, db_session, recruiter, skills, query
):
    # CA-API-14 / RNF-BE-13
    opening = await published_opening(db_session, recruiter, skills)
    response = await client.get(f"{url(opening.id)}?{query}", headers=auth_headers)
    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"


# --- stage filter ---------------------------------------------------------------------


async def test_list_stage_filter_returns_only_that_stage(
    client, auth_headers, db_session, recruiter, skills
):
    # spec 002 §9.2 · CA-API-29
    opening = await published_opening(db_session, recruiter, skills)
    await seed(db_session, opening.id, 2)
    interview = await seed(
        db_session, opening.id, 1, stage=ApplicationStage.INTERVIEW, prefix="iv"
    )
    interview_id = str(interview[0].id)

    response = await client.get(
        f"{url(opening.id)}?stage=interview", headers=auth_headers
    )
    body = response.json()
    assert response.status_code == 200
    assert body["total"] == 1
    assert [(item["id"], item["stage"]) for item in body["items"]] == [
        (interview_id, "interview")
    ]


async def test_list_stage_filter_without_matches_is_empty(
    client, auth_headers, db_session, recruiter, skills
):
    # spec 002 §9.2
    opening = await published_opening(db_session, recruiter, skills)
    await seed(db_session, opening.id, 1)
    response = await client.get(f"{url(opening.id)}?stage=offer", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["items"] == []
    assert response.json()["total"] == 0


async def test_list_unknown_stage_is_validation_error(
    client, auth_headers, db_session, recruiter, skills
):
    # spec 002 §9.2 · CA-API-29: unknown value -> 422 validation_error
    opening = await published_opening(db_session, recruiter, skills)
    response = await client.get(f"{url(opening.id)}?stage=hired", headers=auth_headers)
    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"
    assert response.json()["fields"] == {"stage": ["enum"]}


# --- 404 ---------------------------------------------------------------------------------


@pytest.mark.parametrize("job_opening_id", [MISSING_ID, "not-a-uuid"])
async def test_list_of_a_missing_opening_is_404(client, auth_headers, job_opening_id):
    # spec 002 §9.2 · CA-API-29
    response = await client.get(url(job_opening_id), headers=auth_headers)
    assert response.status_code == 404
    assert response.json()["code"] == "job_opening_not_found"


# --- 401 -------------------------------------------------------------------------------------
# Without a session: the parametrized test in test_job_openings.py covers this route.


async def test_list_with_an_invalid_token_is_401(client):
    # spec 002 §9.2
    response = await client.get(
        url(MISSING_ID), headers={"Authorization": "Bearer not-a-real-token"}
    )
    assert response.status_code == 401
    assert response.json()["code"] == "authentication_required"


# --- OpenAPI -----------------------------------------------------------------------------------

PATH = "/v1/recruiter/job-openings/{job_opening_id}/applications"


def operation() -> dict:
    return app.openapi()["paths"][PATH]["get"]


def test_openapi_documents_the_route_and_its_responses():
    # spec 002 §9.2, §12 · plan §6.2
    responses = operation()["responses"]
    schema = responses["200"]["content"]["application/json"]["schema"]
    assert schema == {"$ref": "#/components/schemas/Page_ApplicationSummary_"}
    for code in ("401", "404", "422"):
        error = responses[code]["content"]["application/json"]["schema"]
        assert error == {"$ref": "#/components/schemas/ErrorResponse"}, code
    assert operation()["security"] == [{"HTTPBearer": []}]


def test_openapi_stage_filter_is_the_application_stage_enum():
    # spec 002 §9.2
    parameters = {p["name"]: p for p in operation()["parameters"]}
    assert {"job_opening_id", "stage", "page", "page_size"} <= set(parameters)
    stage = parameters["stage"]
    assert stage["in"] == "query"
    assert stage["required"] is False
    assert {"$ref": "#/components/schemas/ApplicationStage"} in stage["schema"]["anyOf"]
    enum = app.openapi()["components"]["schemas"]["ApplicationStage"]["enum"]
    assert enum == [stage.value for stage in ApplicationStage]


def test_openapi_application_summary_has_no_email():
    # spec 002 §9.2
    schema = app.openapi()["components"]["schemas"]["ApplicationSummary"]
    assert set(schema["properties"]) == ITEM_KEYS
