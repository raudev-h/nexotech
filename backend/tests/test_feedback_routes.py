"""Save, generate and publish the feedback (T-BE-04.03, 04.04, 04.05).

Spec 005 §10, RF-F6-04.1, .2, .4, .6, .8, .11, .12, RF-F6-02.10, .11, .20, .21,
CA-F6-02-09, 10, 15, 16, CA-F6-04-01, 02, 04, 06, 08, 11, 12; plan P-18, P-20 to
P-24. Real database; only the LLM is a double (``get_llm_provider``).
"""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, update

from app.api.dependencies import get_llm_provider
from app.main import app
from app.models import Application
from app.models.enums import ApplicationStage as Stage
from app.services import recruiters as recruiters_service
from tests.fakes import FakeLLMProvider
from tests.helpers import (
    MISSING_ID,
    add_application,
    body,
    logged,
    published_opening,
    url,
)

NOTE = "NOTA_INTERNA_SENTINELA"
OLD_TEXT = "  Texto anterior\ncon saltos\n"
OLD_GENERATED_AT = datetime(2020, 1, 2, 3, 4, 5, tzinfo=UTC)
PUBLISHED_AT = datetime(2030, 3, 9, 10, 11, 12, tzinfo=UTC)
WARNINGS = {
    "feedback_source": "template",
    "feedback_fallback_reason": "llm_timeout",
    "feedback_generated_without_analysis": True,
    "feedback_learning_path_shortened": True,
}
DRAFT = {
    "feedback_text": OLD_TEXT,
    "feedback_edited": False,
    "feedback_generated_at": OLD_GENERATED_AT,
    **WARNINGS,
}
ROUTES = ["save", "generate", "publish"]
BODIES = {"save": {"text": "Hola"}, "generate": {}, "publish": {"text": "Hola"}}
TRACKING_URL = "/v1/applications/tracking"


def route(kind: str, application_id) -> tuple[str, str]:
    base = f"/v1/recruiter/applications/{application_id}/feedback"
    return {
        "save": ("PUT", base),
        "generate": ("POST", base + "/generate"),
        "publish": ("POST", base + "/publish"),
    }[kind]


async def call(client, kind, application_id, json, headers):
    method, path = route(kind, application_id)
    return await client.request(method, path, json=json, headers=headers)


@pytest.fixture
def provider():
    fake = FakeLLMProvider("ok")
    app.dependency_overrides[get_llm_provider] = lambda: fake
    try:
        yield fake
    finally:
        app.dependency_overrides.pop(get_llm_provider, None)


@pytest.fixture
async def opening(db_session, recruiter, skills):
    return await published_opening(db_session, recruiter, skills)


async def make(db_session, opening, *, stage=Stage.REJECTED, **columns) -> str:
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


async def reload(db_session, application_id) -> Application:
    await db_session.rollback()  # proves the writes were committed
    db_session.expire_all()
    row = await db_session.scalar(
        select(Application)
        .where(Application.id == application_id)
        .execution_options(populate_existing=True)
    )
    assert row is not None
    return row


async def assert_unchanged(db_session, application_id, **expected):
    row = await reload(db_session, application_id)
    for column, value in expected.items():
        assert getattr(row, column) == value, column


# --- 401 · 404 · 422 before 404 ---------------------------------------------------------


@pytest.mark.parametrize("kind", ROUTES)
async def test_feedback_routes_require_a_session(client, db_session, opening, kind):
    # CA-F6-04-11 · RF-F6-04.11
    row_id = await make(db_session, opening, **DRAFT)
    response = await call(client, kind, row_id, BODIES[kind], None)
    assert response.status_code == 401
    assert response.json()["code"] == "authentication_required"
    await assert_unchanged(db_session, row_id, feedback_text=OLD_TEXT)


@pytest.mark.parametrize("kind", ROUTES)
async def test_feedback_routes_with_an_unknown_id_return_404(
    client, auth_headers, kind
):
    # plan P-23
    response = await call(client, kind, MISSING_ID, BODIES[kind], auth_headers)
    assert response.status_code == 404
    assert response.json()["code"] == "application_not_found"


@pytest.mark.parametrize("kind", ["save", "generate", "publish"])
async def test_feedback_routes_validate_the_body_before_looking_up_the_id(
    client, auth_headers, kind
):
    # plan P-23: 422 before 404
    bad = {"text": "   "} if kind != "generate" else {"discard_edits": "maybe"}
    response = await call(client, kind, MISSING_ID, bad, auth_headers)
    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"


# --- save ----------------------------------------------------------------------------------


async def test_save_keeps_the_text_as_is_and_returns_the_detail(
    client, auth_headers, db_session, opening
):
    # RF-F6-04.1, .2 · P-21: no trimming of newlines or leading spaces
    row_id = await make(db_session, opening, **DRAFT)
    text = "  \nPrimera línea con espacios iniciales\n\nSegunda línea\n"

    response = await call(client, "save", row_id, {"text": text}, auth_headers)

    assert response.status_code == 200, response.text
    data = response.json()
    assert data["id"] == row_id
    assert data["stage"] == "rejected"
    assert data["feedback"]["text"] == text
    assert data["feedback"]["edited"] is True
    assert data["feedback"]["published_at"] is None
    await assert_unchanged(
        db_session, application_id=row_id, feedback_text=text, feedback_edited=True
    )


async def test_save_the_same_text_does_not_mark_the_draft_as_edited(
    client, auth_headers, db_session, opening
):
    # P-21: edited = true only if it changes
    row_id = await make(db_session, opening, **DRAFT)
    response = await call(client, "save", row_id, {"text": OLD_TEXT}, auth_headers)
    assert response.status_code == 200, response.text
    assert response.json()["feedback"]["edited"] is False
    await assert_unchanged(db_session, row_id, feedback_edited=False)


async def test_save_the_same_text_keeps_an_already_edited_draft_edited(
    client, auth_headers, db_session, opening
):
    # P-21: saving the same text never clears the flag
    row_id = await make(db_session, opening, **{**DRAFT, "feedback_edited": True})
    response = await call(client, "save", row_id, {"text": OLD_TEXT}, auth_headers)
    assert response.status_code == 200, response.text
    assert response.json()["feedback"]["edited"] is True
    await assert_unchanged(db_session, row_id, feedback_edited=True)


async def test_save_over_an_empty_draft_is_accepted_and_marks_it_edited(
    client, auth_headers, db_session, opening
):
    # RF-F6-02.11 · CA-F6-02-10 · P-21 (empty draft after /reject's total failure)
    row_id = await make(db_session, opening)
    response = await call(
        client, "save", row_id, {"text": "Escrito a mano"}, auth_headers
    )
    assert response.status_code == 200, response.text
    feedback = response.json()["feedback"]
    assert feedback["text"] == "Escrito a mano"
    assert feedback["edited"] is True
    await assert_unchanged(
        db_session, row_id, feedback_text="Escrito a mano", feedback_edited=True
    )


async def test_save_keeps_the_warnings_of_the_last_generation(
    client, auth_headers, db_session, opening
):
    # RF-F6-04.12 · CA-F6-04-12 (API) · P-21
    row_id = await make(db_session, opening, **DRAFT)
    response = await call(client, "save", row_id, {"text": "Otro texto"}, auth_headers)
    assert response.status_code == 200, response.text
    feedback = response.json()["feedback"]
    assert feedback["source"] == "template"
    assert feedback["fallback_reason"] == "llm_timeout"
    assert feedback["generated_without_analysis"] is True
    assert feedback["learning_path_shortened"] is True
    assert datetime.fromisoformat(feedback["generated_at"]) == OLD_GENERATED_AT
    await assert_unchanged(db_session, row_id, **WARNINGS)


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("", "validation_error"),
        (" ", "validation_error"),
        (" \t\n \r\n", "validation_error"),
        ("a" * 8001, "validation_error"),
        ("😀" * 8001, "validation_error"),
        ("hola <b>negrita</b>", "html_not_allowed"),
        ("hola \x00 mundo", "validation_error"),
    ],
    ids=["empty", "space", "whitespace", "8001", "8001-emoji", "html", "nul"],
)
async def test_save_an_invalid_text_returns_422_and_keeps_the_previous_one(
    client, auth_headers, db_session, opening, text, code
):
    # RF-F6-04.2 · CA-F6-04-01 · R-24, R-25
    row_id = await make(db_session, opening, **DRAFT)
    response = await call(client, "save", row_id, {"text": text}, auth_headers)
    assert response.status_code == 422, response.text
    assert response.json()["code"] == code
    await assert_unchanged(
        db_session, row_id, feedback_text=OLD_TEXT, feedback_edited=False
    )


@pytest.mark.parametrize("bad", [None, 0, False, [], {}, 123])
async def test_save_a_text_that_is_not_a_string_returns_422(
    client, auth_headers, db_session, opening, bad
):
    # falsy non-strings are not "empty text" to be coerced
    row_id = await make(db_session, opening, **DRAFT)
    response = await call(client, "save", row_id, {"text": bad}, auth_headers)
    assert response.status_code == 422, response.text
    assert response.json()["code"] == "validation_error"
    await assert_unchanged(db_session, row_id, feedback_text=OLD_TEXT)


@pytest.mark.parametrize(
    "payload", [{}, {"text": "ok", "extra": 1}], ids=["no-text", "extra"]
)
async def test_save_with_a_missing_text_or_extra_keys_returns_422(
    client, auth_headers, db_session, opening, payload
):
    # P-24: extra="forbid"
    row_id = await make(db_session, opening, **DRAFT)
    response = await call(client, "save", row_id, payload, auth_headers)
    assert response.status_code == 422, response.text
    await assert_unchanged(db_session, row_id, feedback_text=OLD_TEXT)


async def test_save_accepts_8000_characters_counted_as_code_points(
    client, auth_headers, db_session, opening
):
    # RF-F6-04.2 · D-FE-60: len() of code points, emojis count as one
    row_id = await make(db_session, opening, **DRAFT)
    text = "😀" * 7999 + "é"
    assert len(text) == 8000 and len(text.encode()) > 8000
    response = await call(client, "save", row_id, {"text": text}, auth_headers)
    assert response.status_code == 200, response.text
    await assert_unchanged(db_session, row_id, feedback_text=text)


async def test_save_accepts_a_text_with_a_link_and_non_ascii(
    client, auth_headers, db_session, opening
):
    # spec §10: a link written by the recruiter is accepted
    row_id = await make(db_session, opening, **DRAFT)
    text = "Mira https://example.com/curso ñandú"
    response = await call(client, "save", row_id, {"text": text}, auth_headers)
    assert response.status_code == 200, response.text
    assert response.json()["feedback"]["text"] == text


async def test_another_recruiter_can_save(client, db_session, opening):
    # RF-F6-04.11 (spec 001 Q1): not only who rejected
    await recruiters_service.create_or_update(
        db_session, email="luis@example.com", full_name="Luis", password="luis-password"
    )
    login = await client.post(
        "/v1/auth/login",
        json={"email": "luis@example.com", "password": "luis-password"},
    )
    headers = {"Authorization": f"Bearer {login.json()['token']}"}
    row_id = await make(db_session, opening, **DRAFT)

    response = await call(client, "save", row_id, {"text": "De Luis"}, headers)

    assert response.status_code == 200, response.text
    await assert_unchanged(db_session, row_id, feedback_text="De Luis")


@pytest.mark.parametrize("kind", ["save", "publish"])
async def test_save_and_publish_on_an_application_not_rejected_return_409(
    client, auth_headers, db_session, opening, kind
):
    # RF-F6-04.6 · CA-F6-04-06
    row_id = await make(db_session, opening, stage=Stage.IN_REVIEW)
    response = await call(client, kind, row_id, {"text": "Hola"}, auth_headers)
    assert response.status_code == 409
    assert response.json()["code"] == "application_not_rejected"
    await assert_unchanged(
        db_session, row_id, feedback_text=None, feedback_published_at=None
    )


async def test_generate_on_an_application_not_rejected_returns_409(
    client, auth_headers, db_session, opening, provider
):
    row_id = await make(db_session, opening, stage=Stage.INTERVIEW)
    response = await call(client, "generate", row_id, {}, auth_headers)
    assert response.status_code == 409
    assert response.json()["code"] == "application_not_rejected"
    assert provider.calls == []
    await assert_unchanged(db_session, row_id, feedback_text=None)


# --- publish ------------------------------------------------------------------------------


async def test_publish_stores_the_sent_text_and_the_date_in_one_transaction(
    client, auth_headers, db_session, opening
):
    # RF-F6-04.4 · CA-F6-04-02 · P-22: the sent text, not the saved one
    row_id = await make(
        db_session,
        opening,
        **{**DRAFT, "feedback_text": "guardado", "feedback_edited": True},
    )
    sent = "\n  Texto enviado al publicar\ncon saltos\n"
    before = datetime.now(UTC) - timedelta(minutes=1)

    response = await call(client, "publish", row_id, {"text": sent}, auth_headers)

    assert response.status_code == 200, response.text
    feedback = response.json()["feedback"]
    assert feedback["text"] == sent
    published_at = datetime.fromisoformat(feedback["published_at"])
    assert before < published_at < datetime.now(UTC) + timedelta(minutes=1)
    row = await reload(db_session, row_id)
    assert row.feedback_text == sent
    assert row.feedback_published_at == published_at
    assert row.feedback_edited is True  # differs from the saved text (P-22)
    assert feedback["edited"] is True


async def test_publish_the_unchanged_draft_keeps_edited_false(
    client, auth_headers, db_session, opening
):
    # P-22: edited as in P-21
    row_id = await make(db_session, opening, **DRAFT)
    response = await call(client, "publish", row_id, {"text": OLD_TEXT}, auth_headers)
    assert response.status_code == 200, response.text
    assert response.json()["feedback"]["edited"] is False
    assert response.json()["feedback"]["published_at"] is not None


async def test_publish_over_an_empty_draft_works(
    client, auth_headers, db_session, opening
):
    row_id = await make(db_session, opening)
    response = await call(
        client, "publish", row_id, {"text": "Escrito a mano"}, auth_headers
    )
    assert response.status_code == 200, response.text
    await assert_unchanged(db_session, row_id, feedback_text="Escrito a mano")


async def test_publish_shows_rejected_text_and_date_in_the_tracking(
    client, verifier, auth_headers, db_session, opening
):
    # RF-F6-04.8 · CA-F6-04-08 (API)
    created = await client.post(url(opening.id), json=body())
    assert created.status_code == 201, created.text
    row = (
        (await db_session.execute(select(Application).order_by(Application.created_at)))
        .scalars()
        .one()
    )
    row_id = str(row.id)
    await db_session.execute(
        update(Application)
        .where(Application.id == row.id)
        .values(stage=Stage.REJECTED, rejection_reasons=["other"], **DRAFT)
    )
    await db_session.commit()
    headers = {"X-Tracking-Token": created.json()["tracking_token"]}
    hidden = await client.get(TRACKING_URL, headers=headers)
    assert hidden.json()["stage"] == "in_review"
    assert hidden.json()["feedback"] is None

    sent = "Texto final\npara el candidato"
    published = await call(client, "publish", row_id, {"text": sent}, auth_headers)
    assert published.status_code == 200, published.text

    shown = await client.get(TRACKING_URL, headers=headers)
    data = shown.json()
    assert data["stage"] == "rejected"
    assert data["feedback"]["text"] == sent
    assert (
        data["feedback"]["published_at"] == published.json()["feedback"]["published_at"]
    )


@pytest.mark.parametrize(
    "text",
    ["", "   \n\t", "a" * 8001, "<b>x</b>", "a\x00b"],
    ids=["empty", "whitespace", "8001", "html", "nul"],
)
async def test_publish_an_invalid_text_returns_422_and_publishes_nothing(
    client, auth_headers, db_session, opening, text
):
    # RF-F6-04.2 · CA-F6-04-04
    row_id = await make(db_session, opening, **DRAFT)
    response = await call(client, "publish", row_id, {"text": text}, auth_headers)
    assert response.status_code == 422, response.text
    assert response.json()["code"] in {"validation_error", "html_not_allowed"}
    await assert_unchanged(
        db_session, row_id, feedback_text=OLD_TEXT, feedback_published_at=None
    )


async def test_publish_with_extra_keys_returns_422(
    client, auth_headers, db_session, opening
):
    row_id = await make(db_session, opening, **DRAFT)
    response = await call(
        client, "publish", row_id, {"text": "ok", "discard_edits": True}, auth_headers
    )
    assert response.status_code == 422, response.text
    await assert_unchanged(db_session, row_id, feedback_published_at=None)


# --- published: everything is 409 and nothing changes -----------------------------------------


@pytest.mark.parametrize("kind", ROUTES)
async def test_a_published_feedback_answers_409_and_changes_neither_text_nor_date(
    client, auth_headers, db_session, opening, provider, kind
):
    # RF-F6-04.6 · CA-F6-04-06 · RF-F6-04.7
    row_id = await make(
        db_session,
        opening,
        **{
            **DRAFT,
            "feedback_text": "publicado",
            "feedback_published_at": PUBLISHED_AT,
        },
    )
    payload = {"generate": {"discard_edits": True}}.get(kind, {"text": "otro texto"})

    response = await call(client, kind, row_id, payload, auth_headers)

    assert response.status_code == 409, response.text
    assert response.json()["code"] == "feedback_already_published"
    assert provider.calls == []
    await assert_unchanged(
        db_session,
        row_id,
        feedback_text="publicado",
        feedback_published_at=PUBLISHED_AT,
    )


async def test_publishing_twice_keeps_the_first_text_and_date(
    client, auth_headers, db_session, opening
):
    # spec §10 (double click) · RF-F6-04.6
    row_id = await make(db_session, opening, **DRAFT)
    first = await call(client, "publish", row_id, {"text": "primero"}, auth_headers)
    second = await call(client, "publish", row_id, {"text": "segundo"}, auth_headers)
    assert first.status_code == 200, first.text
    assert second.status_code == 409
    assert second.json()["code"] == "feedback_already_published"
    row = await reload(db_session, row_id)
    assert row.feedback_text == "primero"
    assert row.feedback_published_at == datetime.fromisoformat(
        first.json()["feedback"]["published_at"]
    )


async def test_a_published_feedback_with_edits_answers_already_published_not_has_edits(
    client, auth_headers, db_session, opening, provider
):
    # P-23 order: feedback_already_published before feedback_has_edits
    row_id = await make(
        db_session,
        opening,
        **{**DRAFT, "feedback_edited": True, "feedback_published_at": PUBLISHED_AT},
    )
    response = await call(client, "generate", row_id, {}, auth_headers)
    assert response.status_code == 409
    assert response.json()["code"] == "feedback_already_published"


async def test_an_invalid_body_wins_over_the_published_409(
    client, auth_headers, db_session, opening
):
    # P-23: 422 before any 409
    row_id = await make(
        db_session, opening, **{**DRAFT, "feedback_published_at": PUBLISHED_AT}
    )
    response = await call(client, "save", row_id, {"text": " "}, auth_headers)
    assert response.status_code == 422


# --- generate ------------------------------------------------------------------------------------


async def test_generate_on_an_empty_draft_creates_it(
    client, auth_headers, db_session, opening, provider
):
    # RF-F6-02.10 · CA-F6-02-09 (Generar): after /reject's total failure
    row_id = await make(db_session, opening)

    response = await call(client, "generate", row_id, {}, auth_headers)

    assert response.status_code == 200, response.text
    feedback = response.json()["feedback"]
    assert "Thank you for applying." in feedback["text"]
    assert feedback["source"] == "llm"
    assert feedback["edited"] is False
    assert feedback["generated_at"] is not None
    assert NOTE not in feedback["text"]
    assert len(provider.calls) == 1
    row = await reload(db_session, row_id)
    assert row.feedback_text == feedback["text"]
    assert row.feedback_generated_at is not None


async def test_generate_without_a_provider_uses_the_template(
    client, auth_headers, db_session, opening
):
    # production wiring: no LLM configured (no override) -> template, still 200
    row_id = await make(db_session, opening)
    response = await call(client, "generate", row_id, {}, auth_headers)
    assert response.status_code == 200, response.text
    feedback = response.json()["feedback"]
    assert feedback["source"] == "template"
    assert feedback["fallback_reason"] == "no_llm_configured"
    assert feedback["text"].strip()


@pytest.mark.parametrize("payload", [{}, {"discard_edits": False}])
async def test_generate_discard_edits_defaults_to_false(
    client, auth_headers, db_session, opening, provider, payload
):
    # P-24 · plan API table: body {discard_edits}, false by default
    row_id = await make(db_session, opening, **DRAFT)
    response = await call(client, "generate", row_id, payload, auth_headers)
    assert response.status_code == 200, response.text
    assert response.json()["feedback"]["source"] == "llm"


@pytest.mark.parametrize("payload", [{}, {"discard_edits": False}])
async def test_generate_on_an_edited_draft_without_confirming_returns_409(
    client, auth_headers, db_session, opening, provider, payload
):
    # RF-F6-02.21 · CA-F6-02-16
    row_id = await make(db_session, opening, **{**DRAFT, "feedback_edited": True})
    response = await call(client, "generate", row_id, payload, auth_headers)
    assert response.status_code == 409
    assert response.json()["code"] == "feedback_has_edits"
    assert provider.calls == []
    await assert_unchanged(
        db_session,
        row_id,
        feedback_text=OLD_TEXT,
        feedback_edited=True,
        feedback_generated_at=OLD_GENERATED_AT,
        **WARNINGS,
    )


async def test_generate_discarding_edits_regenerates_with_new_warnings_and_date(
    client, auth_headers, db_session, opening, provider
):
    # RF-F6-02.20, .21 · RF-F6-04.12 · CA-F6-02-15, 16
    row_id = await make(db_session, opening, **{**DRAFT, "feedback_edited": True})

    response = await call(
        client, "generate", row_id, {"discard_edits": True}, auth_headers
    )

    assert response.status_code == 200, response.text
    feedback = response.json()["feedback"]
    assert feedback["edited"] is False
    assert feedback["text"] != OLD_TEXT
    assert feedback["source"] == "llm"
    assert feedback["fallback_reason"] is None
    assert feedback["learning_path_shortened"] is False
    assert datetime.fromisoformat(feedback["generated_at"]) > OLD_GENERATED_AT
    row = await reload(db_session, row_id)
    assert row.feedback_text == feedback["text"]
    assert row.feedback_edited is False
    assert row.feedback_source == "llm"
    assert row.feedback_fallback_reason is None
    assert row.feedback_published_at is None


async def test_generate_over_an_unedited_draft_regenerates_without_confirmation(
    client, auth_headers, db_session, opening, provider
):
    # RF-F6-02.20 · CA-F6-02-15
    row_id = await make(db_session, opening, **DRAFT)
    response = await call(client, "generate", row_id, {}, auth_headers)
    assert response.status_code == 200, response.text
    assert len(provider.calls) == 1
    row = await reload(db_session, row_id)
    assert row.feedback_generated_at > OLD_GENERATED_AT


@pytest.mark.parametrize(
    "payload",
    [
        {"extra": 1},
        {"discard_edits": True, "text": "x"},
        {"discard_edits": "maybe"},
        {"discard_edits": None},
    ],
    ids=["extra", "extra-with-flag", "not-bool", "null"],
)
async def test_generate_with_extra_keys_or_a_bad_flag_returns_422(
    client, auth_headers, db_session, opening, provider, payload
):
    # P-24: extra="forbid"
    row_id = await make(db_session, opening, **{**DRAFT, "feedback_edited": True})
    response = await call(client, "generate", row_id, payload, auth_headers)
    assert response.status_code == 422, response.text
    assert response.json()["code"] == "validation_error"
    assert provider.calls == []
    await assert_unchanged(db_session, row_id, feedback_text=OLD_TEXT)


async def test_generate_with_a_failing_provider_uses_the_template(
    client, auth_headers, db_session, opening
):
    # RF-F6-02.8 (LLM errors never surface): a raised LLMProviderError -> template
    fake = FakeLLMProvider("error")
    app.dependency_overrides[get_llm_provider] = lambda: fake
    try:
        row_id = await make(db_session, opening)
        response = await call(client, "generate", row_id, {}, auth_headers)
    finally:
        app.dependency_overrides.pop(get_llm_provider, None)
    assert response.status_code == 200, response.text
    assert response.json()["feedback"]["source"] == "template"
    assert response.json()["feedback"]["fallback_reason"] == "llm_error"


# --- logs ------------------------------------------------------------------------------------------


@pytest.mark.parametrize("kind", ROUTES)
async def test_the_feedback_routes_do_not_log_text_or_personal_data(
    client, auth_headers, db_session, opening, provider, caplog, debug_logging, kind
):
    # spec §12 · RF-F6-T.3
    row_id = await make(db_session, opening, **DRAFT)
    text = "TEXTO_SECRETO_QZ para el candidato"
    payload = {"generate": {"discard_edits": True}}.get(kind, {"text": text})

    response = await call(client, kind, row_id, payload, auth_headers)

    assert response.status_code == 200, response.text
    output = logged(caplog)
    for secret in (
        "texto_secreto_qz",
        NOTE.lower(),
        "lucia@example.com",
        "lucía",
        "ana@example.com",
        "thank you for applying",
    ):
        assert secret not in output
