"""Phases 3 to 5: job openings in the recruiter panel and on the landing."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError
from sqlalchemy import func, select, update

from app.core.exceptions import (
    InvalidJobRequirementsException,
    InvalidStatusTransitionException,
    ValidationException,
)
from app.main import app
from app.models import JobOpening, JobOpeningRequirement
from app.repositories import job_openings as job_openings_repository
from app.schemas.job_openings import (
    JobOpeningCreate,
    JobOpeningDetail,
    JobOpeningUpdate,
)
from app.services import job_openings as job_openings_service
from tests.helpers import DESCRIPTION, create, payload

# Fixed, not uuid4(): parametrized test ids must be the same in every
# collection, or IDEs that rerun tests by id (VS Code) cannot find them.
MISSING_ID = "00000000-0000-4000-8000-000000000000"


async def count_job_openings(db_session) -> int:
    return await db_session.scalar(select(func.count()).select_from(JobOpening))


# --- T-BE-03.01 · schemas ------------------------------------------------------------


def test_ca_b_03_05_title_and_description_are_trimmed():
    data = JobOpeningCreate.model_validate(
        payload(
            {
                "fastapi": uuid.uuid4(),
                "postgresql": uuid.uuid4(),
                "docker": uuid.uuid4(),
            }
        )
        | {"title": "   Backend Python   ", "description": f"  {DESCRIPTION}  "}
    )
    assert data.title == "Backend Python"
    assert data.description == DESCRIPTION


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("title", "ab"),
        ("title", "x" * 121),
        ("title", "     "),
        ("description", "too short"),
        ("description", "x" * 5001),
        ("description", " " * 30),
        ("seniority_level", "mid"),
        ("work_mode", "office"),
        ("location", "x" * 121),
    ],
)
def test_ca_b_03_02_and_05_invalid_fields_are_rejected(skills_ids, field, value):
    with pytest.raises(ValidationError) as error:
        JobOpeningCreate.model_validate(payload(skills_ids, **{field: value}))
    assert {item["loc"][0] for item in error.value.errors()} == {field}


@pytest.mark.parametrize(
    "missing", ["title", "description", "seniority_level", "work_mode"]
)
def test_ca_b_03_02_required_fields_have_no_default(skills_ids, missing):
    data = payload(skills_ids)
    del data[missing]
    with pytest.raises(ValidationError):
        JobOpeningCreate.model_validate(data)


def test_ca_b_03_03_accepts_the_three_levels_and_modes(skills_ids):
    for level in ("junior", "semi_senior", "senior"):
        for mode in ("remote", "onsite", "hybrid"):
            JobOpeningCreate.model_validate(
                payload(skills_ids, seniority_level=level, work_mode=mode)
            )


def test_blank_location_is_none(skills_ids):
    assert (
        JobOpeningCreate.model_validate(payload(skills_ids, location="  ")).location
        is None
    )


def test_unknown_fields_are_rejected(skills_ids):
    with pytest.raises(ValidationError):
        JobOpeningCreate.model_validate(payload(skills_ids, status="published"))


def test_update_must_not_be_empty():
    with pytest.raises(ValidationError) as error:
        JobOpeningUpdate.model_validate({})
    assert error.value.errors()[0]["type"] == "empty_update"


def test_update_cannot_null_a_required_field():
    with pytest.raises(ValidationError):
        JobOpeningUpdate.model_validate({"title": None})


@pytest.fixture
def skills_ids() -> dict[str, uuid.UUID]:
    return {"fastapi": uuid.uuid4(), "postgresql": uuid.uuid4(), "docker": uuid.uuid4()}


# --- T-BE-03.03 · requirement and location rules ---------------------------------------


@pytest.mark.parametrize(
    ("requirements", "reason"),
    [
        ([], "missing_required_skill"),
        ([("docker", "preferred")], "missing_required_skill"),
        ([("fastapi", "required"), ("fastapi", "preferred")], "duplicate_skill"),
    ],
)
async def test_ca_b_03_06_requirement_rules(
    db_session, recruiter, skills, requirements, reason
):
    items = [
        {"skill_id": str(skills[slug]), "requirement_type": kind}
        for slug, kind in requirements
    ]
    with pytest.raises(InvalidJobRequirementsException) as error:
        await create(db_session, recruiter, skills, requirements=items)
    assert reason in error.value.fields["requirements"]


async def test_ca_b_03_06_at_most_20_requirements(db_session, recruiter, skills):
    items = [
        {"skill_id": str(skill_id), "requirement_type": "required"}
        for skill_id in list(skills.values())[:21]
    ]
    with pytest.raises(InvalidJobRequirementsException) as error:
        await create(db_session, recruiter, skills, requirements=items)
    assert error.value.fields["requirements"] == ["too_many_requirements"]


async def test_ca_b_03_06_skills_must_exist_in_the_catalog(
    db_session, recruiter, skills
):
    unknown = uuid.uuid4()
    items = [
        {"skill_id": str(skills["fastapi"]), "requirement_type": "required"},
        {"skill_id": str(unknown), "requirement_type": "preferred"},
    ]
    with pytest.raises(InvalidJobRequirementsException) as error:
        await create(db_session, recruiter, skills, requirements=items)
    assert error.value.fields == {
        "requirements": ["unknown_skill"],
        "unknown_skill_ids": [str(unknown)],
    }


@pytest.mark.parametrize(
    ("work_mode", "location", "valid"),
    [
        ("onsite", None, False),
        ("hybrid", None, False),
        ("onsite", "La Habana", True),
        ("remote", None, True),
        ("remote", "La Habana", True),
    ],
)
async def test_ca_b_03_04_location_depends_on_work_mode(
    db_session, recruiter, skills, work_mode, location, valid
):
    if valid:
        await create(
            db_session, recruiter, skills, work_mode=work_mode, location=location
        )
        return
    with pytest.raises(ValidationException) as error:
        await create(
            db_session, recruiter, skills, work_mode=work_mode, location=location
        )
    assert error.value.fields == {"location": ["missing"]}


# --- T-BE-03.04 · repository -----------------------------------------------------------------


async def test_detail_is_fully_loaded_without_lazy_loads(db_session, recruiter, skills):
    created = await create(db_session, recruiter, skills)
    db_session.expunge_all()
    loaded = await job_openings_repository.get(db_session, created.id)
    # lazy="raise" would fail here if anything were missing.
    detail = JobOpeningDetail.from_model(loaded)
    assert [skill.slug for skill in detail.required_skills] == ["fastapi", "postgresql"]


# --- T-BE-03.05 · POST /v1/recruiter/job-openings --------------------------------------------


async def test_ca_api_04_create_returns_a_draft(
    client, auth_headers, skills, recruiter
):
    response = await client.post(
        "/v1/recruiter/job-openings", json=payload(skills), headers=auth_headers
    )
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "draft"
    assert body["published_at"] is None
    assert [skill["slug"] for skill in body["required_skills"]] == [
        "fastapi",
        "postgresql",
    ]
    assert [skill["slug"] for skill in body["preferred_skills"]] == ["docker"]
    assert body["description"] == DESCRIPTION  # CA-B-03-09: as written, newlines kept


async def test_ca_api_05_without_required_skill_nothing_is_saved(
    client, auth_headers, skills, db_session
):
    body = payload(
        skills,
        requirements=[
            {"skill_id": str(skills["docker"]), "requirement_type": "preferred"}
        ],
    )
    response = await client.post(
        "/v1/recruiter/job-openings", json=body, headers=auth_headers
    )
    assert response.status_code == 422
    assert response.json()["code"] == "invalid_job_requirements"
    assert response.json()["fields"]["requirements"] == ["missing_required_skill"]
    assert await count_job_openings(db_session) == 0


async def test_ca_api_06_repeated_or_unknown_skill(client, auth_headers, skills):
    body = payload(
        skills,
        requirements=[
            {"skill_id": str(skills["fastapi"]), "requirement_type": "required"},
            {"skill_id": str(skills["fastapi"]), "requirement_type": "preferred"},
            {"skill_id": str(uuid.uuid4()), "requirement_type": "preferred"},
        ],
    )
    response = await client.post(
        "/v1/recruiter/job-openings", json=body, headers=auth_headers
    )
    assert response.status_code == 422
    assert response.json()["code"] == "invalid_job_requirements"
    assert set(response.json()["fields"]["requirements"]) == {
        "duplicate_skill",
        "unknown_skill",
    }


@pytest.mark.parametrize(
    ("field", "value", "error_type"),
    [
        ("title", "", "string_too_short"),
        ("title", "x" * 121, "string_too_long"),
        ("description", "   ", "string_too_short"),
        ("description", "x" * 5001, "string_too_long"),
    ],
)
async def test_ca_api_07_and_ca_b_03_07_field_errors(
    client, auth_headers, skills, field, value, error_type
):
    response = await client.post(
        "/v1/recruiter/job-openings",
        json=payload(skills, **{field: value}),
        headers=auth_headers,
    )
    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"
    assert response.json()["fields"] == {field: [error_type]}


async def test_creator_is_the_session_recruiter(
    client, auth_headers, skills, db_session, recruiter
):
    response = await client.post(
        "/v1/recruiter/job-openings", json=payload(skills), headers=auth_headers
    )
    created = await db_session.get(JobOpening, uuid.UUID(response.json()["id"]))
    assert created.created_by_recruiter_id == recruiter.id


# --- T-BE-03.06 · GET /v1/recruiter/job-openings ----------------------------------------------


async def test_ca_b_04_06_panel_lists_every_status(
    client, auth_headers, db_session, recruiter, skills
):
    draft = await create(db_session, recruiter, skills, title="Draft one")
    published = await create(db_session, recruiter, skills, title="Published one")
    await job_openings_service.publish(db_session, str(published.id))
    closed = await create(db_session, recruiter, skills, title="Closed one")
    await job_openings_service.publish(db_session, str(closed.id))
    await job_openings_service.close(db_session, str(closed.id))

    base = datetime(2026, 11, 1, tzinfo=UTC)
    for offset, job_opening in enumerate([draft, published, closed]):
        await db_session.execute(
            update(JobOpening)
            .where(JobOpening.id == job_opening.id)
            .values(updated_at=base + timedelta(hours=offset))
        )

    response = await client.get("/v1/recruiter/job-openings", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 3
    assert [item["status"] for item in body["items"]] == [
        "closed",
        "published",
        "draft",
    ]

    only_drafts = await client.get(
        "/v1/recruiter/job-openings?status=draft", headers=auth_headers
    )
    assert [item["title"] for item in only_drafts.json()["items"]] == ["Draft one"]


async def test_ca_b_04_07_panel_shows_openings_of_other_recruiters(
    client, auth_headers, db_session, skills
):
    from app.services import recruiters as recruiters_service

    colleague = await recruiters_service.create_or_update(
        db_session, email="luis@example.com", full_name="Luis", password="luis-password"
    )
    await create(db_session, colleague, skills)
    response = await client.get("/v1/recruiter/job-openings", headers=auth_headers)
    assert response.json()["total"] == 1


async def test_panel_list_is_paginated(
    client, auth_headers, db_session, recruiter, skills
):
    for index in range(3):
        await create(db_session, recruiter, skills, title=f"Opening {index}")
    response = await client.get(
        "/v1/recruiter/job-openings?page=2&page_size=2", headers=auth_headers
    )
    body = response.json()
    assert (body["total"], body["page"], body["page_size"]) == (3, 2, 2)
    assert len(body["items"]) == 1


# --- T-BE-03.07 · GET /v1/recruiter/job-openings/{id} -------------------------------------------


async def test_ca_b_08_01_panel_detail_includes_drafts(
    client, auth_headers, db_session, recruiter, skills
):
    draft = await create(db_session, recruiter, skills)
    response = await client.get(
        f"/v1/recruiter/job-openings/{draft.id}", headers=auth_headers
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "draft"
    assert {"required_skills", "preferred_skills", "description"} <= set(body)


@pytest.mark.parametrize("job_opening_id", [MISSING_ID, "not-a-uuid"])
async def test_panel_detail_of_missing_opening_is_404(
    client, auth_headers, job_opening_id
):
    response = await client.get(
        f"/v1/recruiter/job-openings/{job_opening_id}", headers=auth_headers
    )
    assert response.status_code == 404
    assert response.json()["code"] == "job_opening_not_found"


# --- T-BE-03.08 · 401 on every recruiter route -----------------------------------------------


def recruiter_operations() -> list[tuple[str, str]]:
    paths = app.openapi()["paths"]
    operations = [
        (
            method,
            path.replace("{job_opening_id}", MISSING_ID).replace(
                "{application_id}", MISSING_ID
            ),
        )
        for path, methods in paths.items()
        if path.startswith("/v1/recruiter/")
        for method in methods
    ]
    # + spec 002 §9.2 applications list, detail, stage change and reject (CA-API-32)
    # + spec 003 §6.4 relaunch of the analysis (CA-API-36)
    # + spec 005 PUT feedback, POST feedback/generate and /publish (CA-F6-04-11)
    assert len(operations) == 15
    return operations


@pytest.mark.parametrize(("method", "path"), recruiter_operations())
async def test_ca_api_13_recruiter_routes_require_a_session(client, method, path):
    response = await client.request(method, path)
    assert response.status_code == 401
    assert response.json()["code"] == "authentication_required"


# --- T-BE-04.01 / 04.02 · PATCH ------------------------------------------------------------------


async def test_ca_b_03_11_draft_edits_any_field_and_replaces_requirements(
    client, auth_headers, db_session, recruiter, skills, monkeypatch
):
    changed = []

    async def spy(job_opening_id):
        changed.append(job_opening_id)

    monkeypatch.setattr(job_openings_service, "on_requirements_changed", spy)
    draft = await create(db_session, recruiter, skills)
    response = await client.patch(
        f"/v1/recruiter/job-openings/{draft.id}",
        json={
            "seniority_level": "senior",
            "requirements": [
                {"skill_id": str(skills["python"]), "requirement_type": "required"},
                {"skill_id": str(skills["fastapi"]), "requirement_type": "preferred"},
            ],
        },
        headers=auth_headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["seniority_level"] == "senior"
    assert body["title"] == "Backend Python semi-senior"
    assert [skill["slug"] for skill in body["required_skills"]] == ["python"]
    assert [skill["slug"] for skill in body["preferred_skills"]] == ["fastapi"]
    assert changed == [draft.id]
    rows = await db_session.scalar(
        select(func.count()).select_from(JobOpeningRequirement)
    )
    assert rows == 2


async def test_ca_b_03_12_last_save_wins(
    client, auth_headers, db_session, recruiter, skills
):
    draft = await create(db_session, recruiter, skills)
    url = f"/v1/recruiter/job-openings/{draft.id}"
    await client.patch(url, json={"title": "First title"}, headers=auth_headers)
    response = await client.patch(
        url, json={"title": "Second title"}, headers=auth_headers
    )
    assert response.json()["title"] == "Second title"


async def test_patch_checks_location_against_the_resulting_work_mode(
    client, auth_headers, db_session, recruiter, skills
):
    draft = await create(db_session, recruiter, skills)
    response = await client.patch(
        f"/v1/recruiter/job-openings/{draft.id}",
        json={"work_mode": "onsite"},
        headers=auth_headers,
    )
    assert response.status_code == 422
    assert response.json()["fields"] == {"location": ["missing"]}


async def test_empty_patch_is_validation_error(
    client, auth_headers, db_session, recruiter, skills
):
    draft = await create(db_session, recruiter, skills)
    response = await client.patch(
        f"/v1/recruiter/job-openings/{draft.id}", json={}, headers=auth_headers
    )
    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"


async def test_ca_b_03_11_published_only_edits_title_and_description(
    client, auth_headers, db_session, recruiter, skills
):
    opening = await create(db_session, recruiter, skills)
    await job_openings_service.publish(db_session, str(opening.id))
    url = f"/v1/recruiter/job-openings/{opening.id}"

    allowed = await client.patch(
        url,
        json={"title": "New title", "description": DESCRIPTION},
        headers=auth_headers,
    )
    assert allowed.status_code == 200
    assert allowed.json()["title"] == "New title"

    blocked = await client.patch(
        url,
        json={
            "title": "Other title",
            "seniority_level": "semi_senior",
            "requirements": [],
        },
        headers=auth_headers,
    )
    assert blocked.status_code == 409
    assert blocked.json()["code"] == "job_opening_not_editable"
    assert blocked.json()["fields"] == {
        "requirements": ["not_editable"],
        "seniority_level": ["not_editable"],
    }
    unchanged = await client.get(url, headers=auth_headers)
    assert unchanged.json()["title"] == "New title"


async def test_ca_api_12_closed_is_not_editable(
    client, auth_headers, db_session, recruiter, skills
):
    opening = await create(db_session, recruiter, skills)
    await job_openings_service.publish(db_session, str(opening.id))
    await job_openings_service.close(db_session, str(opening.id))
    response = await client.patch(
        f"/v1/recruiter/job-openings/{opening.id}",
        json={"title": "New title"},
        headers=auth_headers,
    )
    assert response.status_code == 409
    assert response.json()["code"] == "job_opening_not_editable"


# --- T-BE-04.03 / 04.04 · publish and close --------------------------------------------------------


async def test_ca_b_04_01_publish_then_close(
    client, auth_headers, db_session, recruiter, skills
):
    opening = await create(db_session, recruiter, skills)
    base = f"/v1/recruiter/job-openings/{opening.id}"

    published = await client.post(f"{base}/publish", headers=auth_headers)
    assert published.status_code == 200
    assert published.json()["status"] == "published"
    assert published.json()["published_at"] is not None

    closed = await client.post(f"{base}/close", headers=auth_headers)
    assert closed.status_code == 200
    assert closed.json()["status"] == "closed"
    assert closed.json()["closed_at"] is not None
    assert closed.json()["published_at"] == published.json()["published_at"]


async def test_ca_b_04_08_publishing_twice_is_a_conflict(
    client, auth_headers, db_session, recruiter, skills
):
    opening = await create(db_session, recruiter, skills)
    url = f"/v1/recruiter/job-openings/{opening.id}/publish"
    await client.post(url, headers=auth_headers)
    response = await client.post(url, headers=auth_headers)
    assert response.status_code == 409
    assert response.json()["code"] == "invalid_status_transition"


@pytest.mark.parametrize(
    ("setup", "action"),
    [
        ([], "close"),  # CA-B-04-03: a draft cannot be closed
        (["publish", "close"], "publish"),  # no going back
        (["publish", "close"], "close"),
    ],
)
async def test_ca_api_11_invalid_transitions(
    db_session, recruiter, skills, setup, action
):
    opening = await create(db_session, recruiter, skills)
    for step in setup:
        await getattr(job_openings_service, step)(db_session, str(opening.id))
    with pytest.raises(InvalidStatusTransitionException):
        await getattr(job_openings_service, action)(db_session, str(opening.id))


async def test_ca_b_04_05_closing_keeps_the_opening(db_session, recruiter, skills):
    opening = await create(db_session, recruiter, skills)
    await job_openings_service.publish(db_session, str(opening.id))
    await job_openings_service.close(db_session, str(opening.id))
    kept = await job_openings_repository.get(db_session, opening.id)
    assert kept is not None
    assert len(kept.requirements) == 3


# --- T-BE-04.05 · delete ---------------------------------------------------------------------------


async def test_ca_b_04_04_only_drafts_can_be_deleted(
    client, auth_headers, db_session, recruiter, skills
):
    draft = await create(db_session, recruiter, skills)
    response = await client.delete(
        f"/v1/recruiter/job-openings/{draft.id}", headers=auth_headers
    )
    assert response.status_code == 204
    assert await count_job_openings(db_session) == 0
    assert (
        await db_session.scalar(select(func.count()).select_from(JobOpeningRequirement))
        == 0
    )

    published_id = str((await create(db_session, recruiter, skills)).id)
    await job_openings_service.publish(db_session, published_id)
    response = await client.delete(
        f"/v1/recruiter/job-openings/{published_id}", headers=auth_headers
    )
    assert response.status_code == 409
    assert response.json()["code"] == "job_opening_not_deletable"

    await job_openings_service.close(db_session, published_id)
    response = await client.delete(
        f"/v1/recruiter/job-openings/{published_id}", headers=auth_headers
    )
    assert response.status_code == 409


# --- T-BE-05.01 / 05.02 · public list --------------------------------------------------------------


async def test_ca_api_08_09_landing_shows_only_published_newest_first(
    client, db_session, recruiter, skills
):
    await create(db_session, recruiter, skills, title="Still a draft")
    older = await create(db_session, recruiter, skills, title="Older")
    newer = await create(db_session, recruiter, skills, title="Newer")
    closed = await create(db_session, recruiter, skills, title="Closed")
    base = datetime(2026, 11, 1, tzinfo=UTC)
    await job_openings_service.publish(db_session, str(older.id), now=base)
    await job_openings_service.publish(
        db_session, str(newer.id), now=base + timedelta(days=1)
    )
    await job_openings_service.publish(db_session, str(closed.id), now=base)
    await job_openings_service.close(db_session, str(closed.id))

    response = await client.get("/v1/job-openings")
    assert response.status_code == 200
    body = response.json()
    assert [item["title"] for item in body["items"]] == ["Newer", "Older"]
    assert body["total"] == 2
    item = body["items"][0]
    # CA-B-05-04: title, level, work mode and required skills.
    assert item["seniority_level"] == "semi_senior"
    assert item["work_mode"] == "remote"
    assert [skill["slug"] for skill in item["required_skills"]] == [
        "fastapi",
        "postgresql",
    ]


async def test_ca_b_05_02_same_publication_date_is_ordered_by_id(
    client, db_session, recruiter, skills
):
    moment = datetime(2026, 11, 1, tzinfo=UTC)
    ids = []
    for index in range(3):
        opening = await create(db_session, recruiter, skills, title=f"Tie {index}")
        await job_openings_service.publish(db_session, str(opening.id), now=moment)
        ids.append(str(opening.id))
    response = await client.get("/v1/job-openings")
    assert [item["id"] for item in response.json()["items"]] == sorted(
        ids, reverse=True
    )


async def test_ca_api_14_empty_landing_is_not_an_error(client):
    response = await client.get("/v1/job-openings")
    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0, "page": 1, "page_size": 20}


async def test_ca_api_14_page_size_over_50_is_rejected(client):
    response = await client.get("/v1/job-openings?page_size=51")
    assert response.status_code == 422


# --- T-BE-05.03 · public detail -----------------------------------------------------------------------


async def test_ca_b_06_01_public_detail_splits_requirements(
    client, db_session, recruiter, skills
):
    opening = await create(db_session, recruiter, skills)
    await job_openings_service.publish(db_session, str(opening.id))
    response = await client.get(f"/v1/job-openings/{opening.id}")
    assert response.status_code == 200
    body = response.json()
    assert [skill["slug"] for skill in body["required_skills"]] == [
        "fastapi",
        "postgresql",
    ]
    assert [skill["slug"] for skill in body["preferred_skills"]] == ["docker"]


async def test_ca_api_10_closed_detail_stays_reachable(
    client, db_session, recruiter, skills
):
    opening = await create(db_session, recruiter, skills)
    await job_openings_service.publish(db_session, str(opening.id))
    await job_openings_service.close(db_session, str(opening.id))
    listing = await client.get("/v1/job-openings")
    assert listing.json()["items"] == []
    response = await client.get(f"/v1/job-openings/{opening.id}")
    assert response.status_code == 200
    assert response.json()["status"] == "closed"


async def test_ca_api_08_draft_detail_is_not_public(
    client, db_session, recruiter, skills
):
    draft = await create(db_session, recruiter, skills)
    response = await client.get(f"/v1/job-openings/{draft.id}")
    assert response.status_code == 404
    assert response.json()["code"] == "job_opening_not_found"


@pytest.mark.parametrize("job_opening_id", [MISSING_ID, "not-a-uuid", "123"])
async def test_ca_api_15_unknown_or_malformed_id_is_404(client, job_opening_id):
    response = await client.get(f"/v1/job-openings/{job_opening_id}")
    assert response.status_code == 404
    assert response.json()["code"] == "job_opening_not_found"


# --- T-BE-05.04 · demo job opening in the seed -------------------------------------------------------


async def test_seed_publishes_the_demo_job_opening_once(
    client, db_session, recruiter, skills
):
    from app.seed.loader import seed_demo_job_opening

    assert await seed_demo_job_opening(db_session, recruiter) is True
    assert await seed_demo_job_opening(db_session, recruiter) is False
    response = await client.get("/v1/job-openings")
    items = response.json()["items"]
    assert [item["title"] for item in items] == ["Backend Python semi-senior"]
    assert [skill["slug"] for skill in items[0]["required_skills"]] == [
        "fastapi",
        "postgresql",
    ]


async def test_seed_skips_the_demo_job_opening_without_recruiter(
    db_session, skills, caplog
):
    from app.seed.loader import seed_demo_job_opening

    assert await seed_demo_job_opening(db_session, None) is False
    assert await count_job_openings(db_session) == 0
    assert "demo job opening was not created" in caplog.text
