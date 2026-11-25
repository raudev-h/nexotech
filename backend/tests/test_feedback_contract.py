"""``feedback`` in the detail, the reject and stage answers and the candidate
tracking (T-BE-04.01): spec 005 RF-F6-04.3, .8, .10, .12 (API), CA-F6-02-01,
CA-F6-04-03, 08 (API), 10; plan P-26, P-27.
"""

from datetime import UTC, datetime

import pytest
from sqlalchemy import update

from app.api.dependencies import get_github_reader, get_llm_provider
from app.main import app
from app.models import Application
from app.models.enums import ApplicationStage as Stage
from tests.fakes import FakeGitHubReader, FakeLLMProvider
from tests.helpers import add_application, body, published_opening, stored, url

NOTE = "NOTA_INTERNA_SENTINELA"
FEEDBACK_KEYS = {
    "text",
    "source",
    "fallback_reason",
    "generated_without_analysis",
    "learning_path_shortened",
    "generated_at",
    "edited",
    "published_at",
}
TRACKING_URL = "/v1/applications/tracking"
OWNERSHIP_URL = "/v1/applications/tracking/ownership-verification"
HEADER = "X-Tracking-Token"
USERNAME = "zq-fb-user"
GENERATED_AT = datetime(2030, 3, 4, 5, 6, 7, tzinfo=UTC)
PUBLISHED_AT = datetime(2030, 3, 9, 10, 11, 12, tzinfo=UTC)
DRAFT = "  \nPrimera línea con espacios iniciales\n\nSegunda línea\n"


def detail_url(application_id) -> str:
    return f"/v1/recruiter/applications/{application_id}"


def reject_url(application_id) -> str:
    return f"/v1/recruiter/applications/{application_id}/reject"


def stage_url(application_id) -> str:
    return f"/v1/recruiter/applications/{application_id}/stage"


def parse(value: str) -> datetime:
    return datetime.fromisoformat(value)


@pytest.fixture
async def opening(db_session, recruiter, skills):
    return await published_opening(db_session, recruiter, skills)


async def make(db_session, opening, *, stage=None, **columns) -> str:
    row = await add_application(
        db_session,
        opening.id,
        stage=stage,
        rejection_internal_note=NOTE if stage == Stage.REJECTED else None,
    )
    if columns:
        await db_session.execute(
            update(Application).where(Application.id == row.id).values(**columns)
        )
    await db_session.commit()
    return str(row.id)


PREPARED = {
    "feedback_text": DRAFT,
    "feedback_source": "template",
    "feedback_fallback_reason": "llm_timeout",
    "feedback_generated_without_analysis": True,
    "feedback_learning_path_shortened": True,
    "feedback_edited": True,
    "feedback_generated_at": GENERATED_AT,
}


# --- recruiter detail -----------------------------------------------------------------


@pytest.mark.parametrize(
    "stage",
    [Stage.RECEIVED, Stage.IN_REVIEW, Stage.INTERVIEW, Stage.OFFER],
    ids=lambda s: s.value,
)
async def test_detail_feedback_is_null_when_not_rejected(
    client, auth_headers, db_session, opening, stage
):
    # spec 005 §6 / plan P-26: null unless rejected
    row_id = await make(db_session, opening, stage=stage)
    response = await client.get(detail_url(row_id), headers=auth_headers)
    assert response.status_code == 200, response.text
    assert response.json()["feedback"] is None


async def test_detail_of_a_rejected_application_carries_the_eight_fields(
    client, auth_headers, db_session, opening
):
    # RF-F6-04.12 (API) · plan P-26. Text kept as is (newlines, leading spaces).
    row_id = await make(db_session, opening, stage=Stage.REJECTED, **PREPARED)
    response = await client.get(detail_url(row_id), headers=auth_headers)
    assert response.status_code == 200, response.text
    feedback = response.json()["feedback"]
    assert set(feedback) == FEEDBACK_KEYS
    assert feedback["text"] == DRAFT
    assert feedback["source"] == "template"
    assert feedback["fallback_reason"] == "llm_timeout"
    assert feedback["generated_without_analysis"] is True
    assert feedback["learning_path_shortened"] is True
    assert feedback["edited"] is True
    assert parse(feedback["generated_at"]) == GENERATED_AT
    assert feedback["published_at"] is None


async def test_detail_of_a_rejected_application_with_an_empty_draft(
    client, auth_headers, db_session, opening
):
    # RF-F6-02.8: total failure leaves no draft. The block is still there, with
    # the falsy values explicit (False, null), none of them dropped.
    row_id = await make(db_session, opening, stage=Stage.REJECTED)
    response = await client.get(detail_url(row_id), headers=auth_headers)
    feedback = response.json()["feedback"]
    assert feedback == {
        "text": None,
        "source": None,
        "fallback_reason": None,
        "generated_without_analysis": False,
        "learning_path_shortened": False,
        "generated_at": None,
        "edited": False,
        "published_at": None,
    }


async def test_detail_shows_the_publication_date_once_published(
    client, auth_headers, db_session, opening
):
    # RF-F6-04.12 (warnings hidden by the UI after publishing; the data stays)
    row_id = await make(
        db_session,
        opening,
        stage=Stage.REJECTED,
        **PREPARED,
        feedback_published_at=PUBLISHED_AT,
    )
    response = await client.get(detail_url(row_id), headers=auth_headers)
    data = response.json()
    assert parse(data["feedback"]["published_at"]) == PUBLISHED_AT
    assert data["feedback"]["text"] == DRAFT
    assert data["feedback_overdue"] is False


async def test_the_feedback_block_never_carries_the_internal_note(
    client, auth_headers, db_session, opening
):
    # spec §12: the note stays in rejection_internal_note only
    row_id = await make(db_session, opening, stage=Stage.REJECTED, **PREPARED)
    response = await client.get(detail_url(row_id), headers=auth_headers)
    data = response.json()
    assert data["rejection_internal_note"] == NOTE
    assert NOTE not in repr(data["feedback"])


# --- /reject and /stage ----------------------------------------------------------------


async def test_reject_answers_with_the_template_draft_and_its_date(
    client, auth_headers, db_session, opening
):
    # CA-F6-02-01 · RF-F6-04.12 · no LLM configured (production wiring)
    row_id = await make(db_session, opening)
    response = await client.post(
        reject_url(row_id),
        json={"reasons": ["missing_required_skills"], "internal_note": NOTE},
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["stage"] == "rejected"
    feedback = data["feedback"]
    assert set(feedback) == FEEDBACK_KEYS
    assert isinstance(feedback["text"], str) and feedback["text"].strip()
    assert feedback["source"] == "template"
    assert feedback["fallback_reason"] == "no_llm_configured"
    assert feedback["edited"] is False
    assert feedback["published_at"] is None
    assert parse(feedback["generated_at"]).tzinfo is not None
    assert NOTE not in feedback["text"]
    assert data["feedback_overdue"] is False

    # the same block comes back from the detail (what was answered is what was saved)
    again = await client.get(detail_url(row_id), headers=auth_headers)
    assert again.json()["feedback"] == feedback


async def test_reject_with_an_llm_answers_source_llm_without_fallback_reason(
    client, auth_headers, db_session, opening
):
    # CA-F6-02-01 · production dependency replaced only by the LLM double
    fake = FakeLLMProvider("ok")
    app.dependency_overrides[get_llm_provider] = lambda: fake
    try:
        row_id = await make(db_session, opening)
        response = await client.post(
            reject_url(row_id), json={"reasons": ["other"]}, headers=auth_headers
        )
    finally:
        app.dependency_overrides.pop(get_llm_provider, None)
    assert response.status_code == 200, response.text
    feedback = response.json()["feedback"]
    assert feedback["source"] == "llm"
    assert feedback["fallback_reason"] is None
    assert "Thank you for applying." in feedback["text"]


async def test_stage_change_answers_feedback_null(
    client, auth_headers, db_session, opening
):
    # spec 005 §6: not rejected -> null, also in the /stage answer
    row_id = await make(db_session, opening)
    response = await client.post(
        stage_url(row_id), json={"stage": "in_review"}, headers=auth_headers
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["stage"] == "in_review"
    assert data["feedback"] is None
    assert data["feedback_overdue"] is False


# --- candidate tracking ------------------------------------------------------------------


async def apply(client, opening, verifier, **overrides) -> dict:
    response = await client.post(url(opening.id), json=body(**overrides))
    assert response.status_code == 201, response.text
    return response.json()


async def set_state(db_session, application_id, **columns):
    await db_session.execute(
        update(Application).where(Application.id == application_id).values(**columns)
    )
    await db_session.commit()


async def application_id_of(db_session, opening):
    [row] = await stored(db_session, opening.id)
    return row.id


async def track(client, token):
    return await client.get(TRACKING_URL, headers={HEADER: token})


REJECTED = {"stage": Stage.REJECTED, "rejection_reasons": ["other"]}


async def test_tracking_feedback_is_null_for_an_active_application(
    client, verifier, opening
):
    # CA-F6-04-03
    created = await apply(client, opening, verifier)
    data = (await track(client, created["tracking_token"])).json()
    assert data["feedback"] is None


async def test_tracking_shows_in_review_and_null_until_published(
    client, verifier, opening, db_session
):
    # CA-F6-04-03 · RF-F6-04.3 (R-34): unpublished draft stays hidden
    created = await apply(client, opening, verifier)
    row_id = await application_id_of(db_session, opening)
    await set_state(
        db_session, row_id, **REJECTED, **PREPARED, rejected_at=GENERATED_AT
    )

    response = await track(client, created["tracking_token"])

    assert response.status_code == 200, response.text
    data = response.json()
    assert data["stage"] == "in_review"
    assert data["feedback"] is None
    assert DRAFT.strip().splitlines()[0] not in response.text


async def test_tracking_shows_rejected_text_and_date_once_published(
    client, verifier, opening, db_session
):
    # CA-F6-04-08 (API) · RF-F6-04.8 · CA-F6-04-10 · RF-F6-04.10
    created = await apply(client, opening, verifier)
    row_id = await application_id_of(db_session, opening)
    await set_state(
        db_session,
        row_id,
        **REJECTED,
        **{**PREPARED, "feedback_text": "Texto publicado\ncon saltos"},
        rejected_at=GENERATED_AT,
        feedback_published_at=PUBLISHED_AT,
    )

    response = await track(client, created["tracking_token"])

    assert response.status_code == 200, response.text
    data = response.json()
    assert data["stage"] == "rejected"
    assert set(data["feedback"]) == {"text", "published_at"}
    assert data["feedback"]["text"] == "Texto publicado\ncon saltos"
    assert parse(data["feedback"]["published_at"]) == PUBLISHED_AT
    for hidden in ("template", "llm_timeout", NOTE, "fit_score", "rejection_reasons"):
        assert hidden not in response.text


# --- ownership verification (inherits the tracking body) ----------------------------------


@pytest.fixture
def reader():
    fake = FakeGitHubReader()
    app.dependency_overrides[get_github_reader] = lambda: fake
    try:
        yield fake
    finally:
        app.dependency_overrides.pop(get_github_reader, None)


async def verify(client, reader, token):
    reader.responses[("get_bio", USERNAME)] = "sin codigo"
    return await client.post(OWNERSHIP_URL, headers={HEADER: token})


async def test_ownership_verification_feedback_null_before_publishing(
    client, verifier, reader, opening, db_session
):
    # plan P-26: OwnershipVerification inherits ApplicationTracking
    created = await apply(client, opening, verifier, github_username=USERNAME)
    row_id = await application_id_of(db_session, opening)
    await set_state(
        db_session, row_id, **REJECTED, **PREPARED, rejected_at=GENERATED_AT
    )

    response = await verify(client, reader, created["tracking_token"])

    assert response.status_code == 200, response.text
    data = response.json()
    assert data["stage"] == "in_review"
    assert data["feedback"] is None


async def test_ownership_verification_carries_the_published_feedback(
    client, verifier, reader, opening, db_session
):
    created = await apply(client, opening, verifier, github_username=USERNAME)
    row_id = await application_id_of(db_session, opening)
    await set_state(
        db_session,
        row_id,
        **REJECTED,
        **PREPARED,
        rejected_at=GENERATED_AT,
        feedback_published_at=PUBLISHED_AT,
    )

    response = await verify(client, reader, created["tracking_token"])

    assert response.status_code == 200, response.text
    data = response.json()
    assert data["stage"] == "rejected"
    assert set(data["feedback"]) == {"text", "published_at"}
    assert data["feedback"]["text"] == DRAFT
    assert parse(data["feedback"]["published_at"]) == PUBLISHED_AT


# --- OpenAPI -----------------------------------------------------------------------------


def schemas() -> dict:
    return app.openapi()["components"]["schemas"]


def ref(name: str) -> dict:
    return {"$ref": f"#/components/schemas/{name}"}


def test_openapi_publishes_the_feedback_enums():
    # plan P-27 · spec §6
    assert schemas()["FeedbackSource"]["enum"] == ["llm", "template"]
    assert schemas()["FeedbackFallbackReason"]["enum"] == [
        "no_llm_configured",
        "llm_error",
        "llm_timeout",
        "output_rejected",
    ]


def test_openapi_recruiter_feedback_has_the_eight_required_fields():
    # plan P-26
    schema = schemas()["RecruiterFeedback"]
    assert set(schema["properties"]) == FEEDBACK_KEYS
    assert set(schema["required"]) == FEEDBACK_KEYS
    options = schema["properties"]["source"]["anyOf"]
    assert ref("FeedbackSource") in options and {"type": "null"} in options
    options = schema["properties"]["fallback_reason"]["anyOf"]
    assert ref("FeedbackFallbackReason") in options and {"type": "null"} in options


def test_openapi_published_feedback_has_only_text_and_published_at():
    # RF-F6-04.10
    schema = schemas()["PublishedFeedback"]
    assert set(schema["properties"]) == {"text", "published_at"}
    assert set(schema["required"]) == {"text", "published_at"}


@pytest.mark.parametrize("name", ["ApplicationDetail", "ApplicationSummary"])
def test_openapi_feedback_overdue_is_a_required_boolean(name):
    # RF-F6-05.1
    schema = schemas()[name]
    assert schema["properties"]["feedback_overdue"]["type"] == "boolean"
    assert "feedback_overdue" in schema["required"]


def test_openapi_detail_feedback_is_a_nullable_recruiter_feedback():
    schema = schemas()["ApplicationDetail"]
    options = schema["properties"]["feedback"]["anyOf"]
    assert ref("RecruiterFeedback") in options and {"type": "null"} in options
    assert "feedback" in schema["required"]


@pytest.mark.parametrize("name", ["ApplicationTracking", "OwnershipVerification"])
def test_openapi_tracking_feedback_is_a_nullable_published_feedback(name):
    schema = schemas()[name]
    options = schema["properties"]["feedback"]["anyOf"]
    assert ref("PublishedFeedback") in options and {"type": "null"} in options
    assert "feedback" in schema["required"]
