"""API tests of ``POST /v1/job-openings/{id}/applications`` (T-BE-02.07) and
``GET /v1/applications/tracking`` (T-BE-03.03).

Spec 002-postulaciones §9.1, §10, §11, §12. HTTP layer only: the rules of the
service are tested in ``test_applications_service.py``, so here there is one
representative case per status code plus what belongs to the router.
"""

import hashlib
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.api.dependencies import get_code_host_verifier
from app.core.ports import AccountCheck, AccountCheckOutcome
from app.main import app
from app.models import Application, Skill, SkillEvidence
from app.models.enums import (
    AnalysisStatus,
    ApplicationStage,
    CodeHostingProvider,
    EvidenceSource,
    RejectionReason,
)
from app.services import applications as applications_service
from app.services import job_openings as job_openings_service
from tests.fakes import FakeCodeHostVerifier
from tests.helpers import add_application, create, published_opening

MISSING_ID = "00000000-0000-4000-8000-000000000000"
EMAIL = "Lucia@Example.com"
NAME = "Lucía Gómez"
GITHUB = CodeHostingProvider.GITHUB
GITLAB = CodeHostingProvider.GITLAB


@pytest.fixture
def verifier() -> Iterator[FakeCodeHostVerifier]:
    """The double behind ``get_code_host_verifier``; override removed afterwards."""
    fake = FakeCodeHostVerifier()
    app.dependency_overrides[get_code_host_verifier] = lambda: fake
    try:
        yield fake
    finally:
        app.dependency_overrides.pop(get_code_host_verifier, None)


@dataclass(frozen=True)
class OpeningRef:
    id: uuid.UUID
    title: str


@pytest.fixture
async def opening(db_session, recruiter, skills):
    job_opening = await published_opening(db_session, recruiter, skills)
    # Plain values: the client fixture rolls the session back when a request
    # fails, which expires ORM objects, so tests must not touch them afterwards.
    return OpeningRef(id=job_opening.id, title=job_opening.title)


def url(job_opening_id) -> str:
    return f"/v1/job-openings/{job_opening_id}/applications"


def body(**overrides) -> dict:
    data = {
        "candidate_name": NAME,
        "candidate_email": EMAIL,
        "preferred_language": "es",
        "github_username": "octocat",
        "repo_analysis_consent": True,
    }
    return data | overrides


async def stored(db_session, job_opening_id=None) -> list[Application]:
    query = select(Application)
    if job_opening_id is not None:
        query = query.where(Application.job_opening_id == job_opening_id)
    return list((await db_session.scalars(query)).all())


# --- 201 ---------------------------------------------------------------------------


async def test_create_application_returns_201_with_the_exact_shape(
    client, verifier, opening
):
    # spec 002 §9.1 · CA-B-07-01
    response = await client.post(url(opening.id), json=body())
    assert response.status_code == 201, response.text
    data = response.json()
    assert set(data) == {"application_id", "tracking_token", "job_opening"}
    assert uuid.UUID(data["application_id"])
    assert data["tracking_token"]
    assert data["job_opening"] == {"id": str(opening.id), "title": opening.title}


async def test_create_application_response_leaks_no_candidate_data(
    client, verifier, opening, db_session
):
    # spec 002 §9.1 · H-16
    response = await client.post(url(opening.id), json=body())
    assert response.status_code == 201
    text = response.text
    saved = (await stored(db_session, opening.id))[0]
    for leaked in ("lucia@example.com", NAME, "octocat", saved.tracking_token_hash):
        assert leaked not in text


async def test_create_application_has_cache_control_no_store(client, verifier, opening):
    # spec 002 §9.1 · CA-API-28
    response = await client.post(url(opening.id), json=body())
    assert response.status_code == 201
    assert response.headers["Cache-Control"] == "no-store"


async def test_create_application_stores_the_sha256_of_the_returned_token(
    client, verifier, opening, db_session
):
    # spec 002 §9.1, §7 · CA-B-07-01
    response = await client.post(url(opening.id), json=body())
    data = response.json()
    [saved] = await stored(db_session, opening.id)
    assert str(saved.id) == data["application_id"]
    assert saved.stage == ApplicationStage.RECEIVED
    assert (
        saved.tracking_token_hash
        == hashlib.sha256(data["tracking_token"].encode()).hexdigest()
    )
    assert saved.tracking_token_hash != data["tracking_token"]


async def test_create_application_is_public_and_ignores_a_bad_authorization_header(
    client, verifier, opening
):
    # spec 002 §9 public route: no session, never 401
    response = await client.post(
        url(opening.id), json=body(), headers={"Authorization": "Bearer nope"}
    )
    assert response.status_code == 201


async def test_same_email_in_another_job_opening_returns_201(
    client, verifier, opening, db_session, recruiter, skills
):
    # CA-API-22
    other = await create(db_session, recruiter, skills, title="Otra vacante")
    await job_openings_service.publish(db_session, str(other.id))
    assert (await client.post(url(opening.id), json=body())).status_code == 201
    assert (await client.post(url(other.id), json=body())).status_code == 201


# --- format errors: 422 before anything else (CA-API-23) ---------------------------


@pytest.mark.parametrize(
    ("overrides", "code", "field", "field_code"),
    [
        (
            {"candidate_name": ""},
            "validation_error",
            "candidate_name",
            "string_too_short",
        ),
        (
            {"candidate_name": "x" * 101},
            "validation_error",
            "candidate_name",
            "string_too_long",
        ),
        (
            {"candidate_name": "<b>Lucia</b>"},
            "html_not_allowed",
            "candidate_name",
            "html_not_allowed",
        ),
        (
            {"github_username": "octo/cat"},
            "validation_error",
            "github_username",
            "string_pattern_mismatch",
        ),
        (
            {"github_username": "octo cat"},
            "validation_error",
            "github_username",
            "string_pattern_mismatch",
        ),
        (
            {"gitlab_username": "oct/ocat"},
            "validation_error",
            "gitlab_username",
            "string_pattern_mismatch",
        ),
        (
            {"gitlab_username": "octo cat"},
            "validation_error",
            "gitlab_username",
            "string_pattern_mismatch",
        ),
        (
            {"declared_skill_ids": None},
            "validation_error",
            "declared_skill_ids",
            "list_type",
        ),
        (
            {"declared_skill_ids": ["not-a-uuid"]},
            "validation_error",
            "declared_skill_ids.0",
            "uuid_parsing",
        ),
        (
            {"unknown_field": "x"},
            "validation_error",
            "unknown_field",
            "extra_forbidden",
        ),
    ],
    ids=[
        "empty-name",
        "name-101-chars",
        "html-name",
        "github-slash",
        "github-space",
        "gitlab-slash",
        "gitlab-space",
        "skills-null",
        "skill-not-uuid",
        "unknown-field",
    ],
)
async def test_format_errors_return_422_with_their_code_and_do_not_call_the_provider(
    client, verifier, opening, db_session, overrides, code, field, field_code
):
    # spec 002 §10.1, §11 · CA-API-23 · CA-B-07-10
    response = await client.post(url(opening.id), json=body(**overrides))
    assert response.status_code == 422
    data = response.json()
    assert data["code"] == code
    assert field in data["fields"]
    assert data["fields"][field] == [field_code]
    assert verifier.calls == []
    assert await stored(db_session) == []


@pytest.mark.parametrize(
    "overrides",
    [
        {"candidate_name": "<script>alert(1)</script>"},
        {"github_username": "octo/secret"},
        {"gitlab_username": "gl secret"},
        {"candidate_email": "not-an-email-secret"},
        {"declared_skill_ids": ["secret-not-uuid"]},
        {"secret_extra_field": "secret-value"},
    ],
)
async def test_422_responses_never_echo_the_submitted_values(
    client, verifier, opening, overrides
):
    # spec 002 §12 · CA-API-34
    response = await client.post(url(opening.id), json=body(**overrides))
    assert response.status_code == 422
    for value in overrides.values():
        text = value if isinstance(value, str) else value[0]
        assert text not in response.text
    assert "lucia@example.com" not in response.text.lower()
    assert NAME not in response.text
    assert set(response.json()) <= {"code", "message", "fields"}


async def test_invalid_body_with_nonexistent_job_opening_returns_422_not_404(
    client, verifier
):
    # spec 002 §10.2 first bullet: FastAPI validates the body first
    response = await client.post(url(MISSING_ID), json=body(candidate_name=""))
    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"
    assert verifier.calls == []


async def test_non_uuid_job_opening_id_with_valid_body_returns_404(client, verifier):
    # spec 002 §10.2 step 2 · CA-API-21
    response = await client.post(url("not-a-uuid"), json=body())
    assert response.status_code == 404
    assert response.json()["code"] == "job_opening_not_found"


async def test_nonexistent_job_opening_returns_404(client, verifier):
    # CA-API-21
    response = await client.post(url(MISSING_ID), json=body())
    assert response.status_code == 404
    assert response.json()["code"] == "job_opening_not_found"
    assert verifier.calls == []


async def test_draft_job_opening_returns_404(
    client, verifier, db_session, recruiter, skills
):
    # CA-API-21
    draft = await create(db_session, recruiter, skills)
    response = await client.post(url(draft.id), json=body())
    assert response.status_code == 404
    assert response.json()["code"] == "job_opening_not_found"


# --- business errors: one per status code (§10.3, §11) -----------------------------


async def test_closed_job_opening_returns_409_not_accepting_applications(
    client, verifier, opening, db_session
):
    # CA-API-21
    await job_openings_service.close(db_session, str(opening.id))
    response = await client.post(url(opening.id), json=body())
    assert response.status_code == 409
    assert response.json()["code"] == "job_opening_not_accepting_applications"
    assert await stored(db_session) == []
    assert verifier.calls == []


async def test_duplicate_email_returns_409_application_already_exists(
    client, verifier, opening, db_session
):
    # CA-B-07-09
    await add_application(db_session, opening.id, email="lucia@example.com")
    # Commit (a savepoint release): a failing request rolls the session back.
    await db_session.commit()
    response = await client.post(url(opening.id), json=body())
    assert response.status_code == 409
    assert response.json()["code"] == "application_already_exists"
    assert len(await stored(db_session, opening.id)) == 1
    assert verifier.calls == []


async def test_no_account_and_no_skill_returns_422_requires_evidence_source(
    client, verifier, opening, db_session
):
    # CA-B-07-02
    response = await client.post(
        url(opening.id), json=body(github_username=None, repo_analysis_consent=False)
    )
    assert response.status_code == 422
    assert response.json()["code"] == "application_requires_evidence_source"
    assert await stored(db_session) == []


async def test_account_without_consent_returns_422_consent_required(
    client, verifier, opening, db_session
):
    # CA-B-07-03
    response = await client.post(
        url(opening.id), json=body(repo_analysis_consent=False)
    )
    assert response.status_code == 422
    assert response.json()["code"] == "repo_analysis_consent_required"
    assert verifier.calls == []
    assert await stored(db_session) == []


async def test_invalid_declared_skills_returns_422_with_reasons_and_unknown_ids(
    client, verifier, opening, db_session, skills
):
    # CA-F1-07-02 · spec §10.3
    unknown = str(uuid.uuid4())
    known = str(skills["docker"])
    response = await client.post(
        url(opening.id),
        json=body(
            github_username=None,
            repo_analysis_consent=False,
            declared_skill_ids=[known, known, unknown],
        ),
    )
    assert response.status_code == 422
    data = response.json()
    assert data["code"] == "invalid_declared_skills"
    assert set(data["fields"]["declared_skill_ids"]) == {
        "duplicate_skill",
        "unknown_skill",
    }
    assert data["fields"]["unknown_skill_ids"] == [unknown]
    assert await stored(db_session) == []


async def test_invalid_account_returns_422_with_reasons_per_field(
    client, verifier, opening, db_session
):
    # CA-B-07-05, CA-B-07-06 · spec §10.3
    verifier.results.update(
        {
            (GITHUB, "octocat"): AccountCheck(
                AccountCheckOutcome.ACCOUNT_IS_ORGANIZATION
            ),
            (GITLAB, "tanuki"): AccountCheck(AccountCheckOutcome.UNAVAILABLE),
        }
    )
    response = await client.post(url(opening.id), json=body(gitlab_username="tanuki"))
    assert response.status_code == 422
    data = response.json()
    assert data["code"] == "invalid_code_host_accounts"
    assert data["fields"] == {
        "github_username": ["account_is_organization"],
        "gitlab_username": ["unavailable"],
    }
    assert await stored(db_session) == []


async def test_unavailable_provider_returns_503_with_the_affected_field(
    client, verifier, opening, db_session
):
    # CA-B-07-07 · spec §10.3
    verifier.results.update(
        {(GITHUB, "octocat"): AccountCheck(AccountCheckOutcome.UNAVAILABLE)}
    )
    response = await client.post(url(opening.id), json=body())
    assert response.status_code == 503
    data = response.json()
    assert data["code"] == "code_host_unavailable"
    assert data["fields"] == {"github_username": ["unavailable"]}
    assert await stored(db_session) == []


# --- end to end: CA-API-24, CA-API-25, CA-B-07-04, CA-B-07-12 -------------------------


async def test_empty_usernames_are_null_and_email_is_stored_lowercase(
    client, verifier, opening, db_session, skills
):
    # CA-API-24
    response = await client.post(
        url(opening.id),
        json=body(
            candidate_email="  LUCIA@Example.COM ",
            github_username="",
            gitlab_username="",
            repo_analysis_consent=False,
            declared_skill_ids=[str(skills["docker"])],
        ),
    )
    assert response.status_code == 201, response.text
    [saved] = await stored(db_session, opening.id)
    assert saved.candidate_email == "lucia@example.com"
    assert saved.github_username is None
    assert saved.gitlab_username is None
    assert saved.analysis_status == AnalysisStatus.NOT_APPLICABLE
    assert verifier.calls == []
    evidence = (await db_session.scalars(select(SkillEvidence))).all()
    assert [(e.skill_id, e.source) for e in evidence] == [
        (skills["docker"], EvidenceSource.DECLARED)
    ]


async def test_account_with_consent_omitted_returns_422_consent_required(
    client, verifier, opening
):
    # CA-API-25
    data = body()
    del data["repo_analysis_consent"]
    response = await client.post(url(opening.id), json=data)
    assert response.status_code == 422
    assert response.json()["code"] == "repo_analysis_consent_required"


async def test_consent_true_without_accounts_returns_201_and_stores_false(
    client, verifier, opening, db_session, skills
):
    # CA-API-25
    response = await client.post(
        url(opening.id),
        json=body(
            github_username=None,
            repo_analysis_consent=True,
            declared_skill_ids=[str(skills["docker"])],
        ),
    )
    assert response.status_code == 201, response.text
    [saved] = await stored(db_session, opening.id)
    assert saved.repo_analysis_consent is False


async def test_canonical_username_from_the_provider_is_stored(
    client, verifier, opening, db_session
):
    # CA-B-07-04
    verifier.results.update(
        {
            (GITHUB, "octocat"): AccountCheck(
                AccountCheckOutcome.VALID, canonical_username="OctoCat"
            )
        }
    )
    response = await client.post(url(opening.id), json=body())
    assert response.status_code == 201, response.text
    [saved] = await stored(db_session, opening.id)
    assert saved.github_username == "OctoCat"


async def test_failing_on_application_created_still_returns_201_with_the_token(
    client, verifier, opening, db_session, monkeypatch
):
    # CA-B-07-12
    calls = []

    async def boom(application_id):
        calls.append(application_id)
        raise RuntimeError("hook failed")

    monkeypatch.setattr(applications_service, "on_application_created", boom)
    response = await client.post(url(opening.id), json=body())
    assert response.status_code == 201, response.text
    assert len(calls) == 1
    data = response.json()
    assert data["tracking_token"]
    [saved] = await stored(db_session, opening.id)
    assert str(saved.id) == data["application_id"]


# --- contract ----------------------------------------------------------------------


def test_openapi_documents_create_application_with_its_schemas():
    # spec 002 plan §6.1
    paths = app.openapi()["paths"]
    matches = [
        path
        for path in paths
        if path.startswith("/v1/job-openings/") and path.endswith("/applications")
    ]
    assert len(matches) == 1
    operation = paths[matches[0]]["post"]
    responses = operation["responses"]
    assert responses["201"]["content"]["application/json"]["schema"] == {
        "$ref": "#/components/schemas/ApplicationCreated"
    }
    for status_code in ("404", "409", "422", "503"):
        assert responses[status_code]["content"]["application/json"]["schema"] == {
            "$ref": "#/components/schemas/ErrorResponse"
        }
    assert "security" not in operation


# --- GET /v1/applications/tracking (T-BE-03.03) -------------------------------------

TRACKING_URL = "/v1/applications/tracking"
TRACKING_HEADER = "X-Tracking-Token"


async def apply(client, opening, **overrides) -> dict:
    """Creates an application through the POST route and returns its body."""
    response = await client.post(url(opening.id), json=body(**overrides))
    assert response.status_code == 201, response.text
    return response.json()


async def track(client, token):
    """GET the tracking route; ``None`` omits the header."""
    headers = {} if token is None else {TRACKING_HEADER: token}
    return await client.get(TRACKING_URL, headers=headers)


async def test_tracking_returns_200_with_the_exact_shape_and_values(
    client, verifier, opening, db_session, skills
):
    # spec 002 §9.1, §8.1 · CA-B-08-01
    created = await apply(
        client,
        opening,
        declared_skill_ids=[str(skills["docker"]), str(skills["python"])],
    )
    [saved] = await stored(db_session, opening.id)
    created_at = saved.created_at
    expected_skills = {
        (s.slug, s.name)
        for s in (
            await db_session.scalars(
                select(Skill).where(Skill.id.in_([skills["docker"], skills["python"]]))
            )
        ).all()
    }
    response = await track(client, created["tracking_token"])
    assert response.status_code == 200, response.text
    data = response.json()
    assert set(data) == {"job_opening", "applied_at", "stage", "declared_skills"}
    assert set(data["job_opening"]) == {"id", "title", "status"}
    assert data["job_opening"] == {
        "id": str(opening.id),
        "title": opening.title,
        "status": "published",
    }
    assert datetime.fromisoformat(data["applied_at"]) == created_at
    assert data["stage"] == "received"
    assert all(set(item) == {"slug", "name"} for item in data["declared_skills"])
    assert {(i["slug"], i["name"]) for i in data["declared_skills"]} == expected_skills
    assert len(data["declared_skills"]) == 2


async def test_tracking_without_declared_skills_returns_an_empty_list(
    client, verifier, opening
):
    # spec 002 §9.1
    created = await apply(client, opening)
    response = await track(client, created["tracking_token"])
    assert response.status_code == 200, response.text
    assert response.json()["declared_skills"] == []


async def test_tracking_declared_skills_are_sorted_by_name_ignoring_case(
    client, verifier, opening, skills
):
    # spec 002 §9.1; same order as 001's required_skills
    created = await apply(
        client,
        opening,
        declared_skill_ids=[
            str(skills["pytest"]),
            str(skills["python"]),
            str(skills["react"]),
        ],
    )
    response = await track(client, created["tracking_token"])
    assert response.status_code == 200, response.text
    assert [item["name"] for item in response.json()["declared_skills"]] == [
        "pytest",
        "Python",
        "React",
    ]


async def test_tracking_response_exposes_no_candidate_or_recruiter_data(
    client, verifier, opening, db_session, skills
):
    # spec 002 §9.1, §12 · CA-B-08-02
    created = await apply(
        client,
        opening,
        gitlab_username="gitlab-lucia",
        declared_skill_ids=[str(skills["docker"])],
    )
    note = "NOTA-INTERNA-7f3a"
    reason = RejectionReason.MISSING_REQUIRED_SKILLS.value
    [saved] = await stored(db_session, opening.id)
    saved.stage = ApplicationStage.REJECTED
    saved.rejection_reasons = [reason]
    saved.rejection_internal_note = note
    saved.fit_score = Decimal("73.25")
    await db_session.commit()

    response = await track(client, created["tracking_token"])
    assert response.status_code == 200, response.text

    def keys(value):
        if isinstance(value, dict):
            for key, item in value.items():
                yield key
                yield from keys(item)
        elif isinstance(value, list):
            for item in value:
                yield from keys(item)

    forbidden_keys = {
        "candidate_name",
        "candidate_email",
        "github_username",
        "gitlab_username",
        "preferred_language",
        "rejection_reasons",
        "rejection_internal_note",
        "fit_score",
    }
    assert set(keys(response.json())) & forbidden_keys == set()
    text = response.text.lower()
    for leaked in (
        "lucia@example.com",
        NAME.lower(),
        "octocat",
        "gitlab-lucia",
        note.lower(),
        reason,
        "73.25",
        created["tracking_token"].lower(),
    ):
        assert leaked not in text


@pytest.mark.parametrize(
    "stage", [ApplicationStage.INTERVIEW, ApplicationStage.REJECTED]
)
async def test_tracking_shows_in_review_for_interview_and_rejected(
    client, verifier, opening, db_session, stage
):
    # spec 002 §8.1 · CA-B-08-04
    created = await apply(client, opening)
    [saved] = await stored(db_session, opening.id)
    saved.stage = stage
    if stage == ApplicationStage.REJECTED:
        saved.rejection_reasons = [RejectionReason.OTHER.value]
        saved.feedback_published_at = None
    await db_session.commit()
    response = await track(client, created["tracking_token"])
    assert response.status_code == 200, response.text
    assert response.json()["stage"] == "in_review"


INVALID_TOKENS = {
    "no_header": None,
    "empty": "",
    "short": "abc",
    "very_long": "x" * 500,
    "invalid_characters": "tok en/?#%\"'<>;",
}


@pytest.mark.parametrize("case", list(INVALID_TOKENS))
async def test_tracking_with_a_missing_or_unknown_token_returns_404(
    client, verifier, opening, case
):
    # spec 002 §7, §10.4 · CA-B-08-03
    await apply(client, opening)
    response = await track(client, INVALID_TOKENS[case])
    assert response.status_code == 404, response.text
    assert response.json()["code"] == "application_not_found"


async def test_tracking_404_bodies_are_identical_for_every_invalid_token(
    client, verifier, opening
):
    # spec 002 §7, §10.4 · CA-B-08-03
    await apply(client, opening)
    bodies = []
    for token in INVALID_TOKENS.values():
        response = await track(client, token)
        assert response.status_code == 404
        bodies.append(response.json())
    assert all(item == bodies[0] for item in bodies)


@pytest.mark.parametrize("param", ["token", "tracking_token"])
async def test_tracking_token_in_the_query_string_is_ignored(
    client, verifier, opening, param
):
    # spec 002 §7: the token travels only in the header
    created = await apply(client, opening)
    response = await client.get(TRACKING_URL, params={param: created["tracking_token"]})
    assert response.status_code == 404
    assert response.json()["code"] == "application_not_found"


async def test_tracking_is_public_and_ignores_a_bad_authorization_header(
    client, verifier, opening
):
    # spec 002 §9 public route: no session, never 401
    created = await apply(client, opening)
    response = await client.get(
        TRACKING_URL,
        headers={
            TRACKING_HEADER: created["tracking_token"],
            "Authorization": "Bearer nope",
        },
    )
    assert response.status_code == 200, response.text


def test_openapi_documents_tracking_with_its_header_and_schemas():
    # spec 002 plan §6.1
    paths = app.openapi()["paths"]
    assert TRACKING_URL in paths
    operation = paths[TRACKING_URL]["get"]
    [parameter] = [
        p
        for p in operation["parameters"]
        if p["name"].lower() == TRACKING_HEADER.lower()
    ]
    assert parameter["in"] == "header"
    assert parameter.get("required", False) is False
    responses = operation["responses"]
    assert responses["200"]["content"]["application/json"]["schema"] == {
        "$ref": "#/components/schemas/ApplicationTracking"
    }
    for status_code in ("404", "503"):
        assert responses[status_code]["content"]["application/json"]["schema"] == {
            "$ref": "#/components/schemas/ErrorResponse"
        }
    assert "security" not in operation


@pytest.mark.parametrize("case", list(INVALID_TOKENS))
async def test_tracking_404_has_no_store_for_every_invalid_token_case(
    client, verifier, opening, case
):
    # decision: no-store on every /v1 response without its own Cache-Control
    await apply(client, opening)
    response = await track(client, INVALID_TOKENS[case])
    assert response.status_code == 404
    assert response.headers.get_list("Cache-Control") == ["no-store"]


async def test_create_and_tracking_200_carry_a_single_no_store(
    client, verifier, opening
):
    # spec 002 §7, §9.1 · CA-B-08-01: the router sets it, the middleware must not duplicate it
    response = await client.post(url(opening.id), json=body())
    assert response.status_code == 201
    assert response.headers.get_list("Cache-Control") == ["no-store"]
    response = await track(client, response.json()["tracking_token"])
    assert response.status_code == 200
    assert response.headers.get_list("Cache-Control") == ["no-store"]
