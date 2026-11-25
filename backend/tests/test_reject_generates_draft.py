"""``/reject`` generates the feedback draft (spec 005 RF-F6-02.1, .2, .8, .10,
CA-F6-02-02, 07, 09 (columns); plan P-19). Task T-BE-03.03.

Real database; ``FakeLLMProvider`` behind ``get_llm_provider``. The API response
shape is T-BE-04.01, so the checks read the columns.
"""

import logging

import pytest
from sqlalchemy import select
from sqlalchemy import text as sql_text
from sqlalchemy.exc import DBAPIError

from app.api.dependencies import get_llm_provider
from app.core.exceptions import FeedbackHasEditsException
from app.main import app
from app.models import Application
from app.models.enums import (
    ApplicationStage,
    FeedbackFallbackReason,
    FeedbackSource,
    PreferredLanguage,
)
from app.services import applications as applications_service
from app.services import feedback_drafts
from app.services.feedback_texts import TEXTS
from tests.fakes import FakeLLMProvider
from tests.helpers import add_application, published_opening

NOTE_SENTINEL = "NOTA_SENTINELA_QZ"
EMAIL = "lucia@example.com"
SECRETS = (EMAIL, "Lucía", "Gómez", "lucia-gh", NOTE_SENTINEL)


def reject_url(application_id) -> str:
    return f"/v1/recruiter/applications/{application_id}/reject"


@pytest.fixture
def provider():
    """The double behind ``get_llm_provider``; override removed afterwards."""
    fake = FakeLLMProvider("ok")
    app.dependency_overrides[get_llm_provider] = lambda: fake
    try:
        yield fake
    finally:
        app.dependency_overrides.pop(get_llm_provider, None)


@pytest.fixture
async def opening(db_session, recruiter, skills):
    return await published_opening(db_session, recruiter, skills)


async def make(db_session, opening, *, language=PreferredLanguage.ES, **kwargs):
    row = await add_application(db_session, opening.id, **kwargs)
    row.preferred_language = language
    await db_session.commit()
    return row.id


async def reload(session, application_id) -> Application:
    await session.rollback()  # proves the writes were committed
    session.expire_all()
    row = await session.scalar(
        select(Application)
        .where(Application.id == application_id)
        .execution_options(populate_existing=True)
    )
    assert row is not None
    return row


async def post_reject(client, headers, application_id, note=NOTE_SENTINEL):
    return await client.post(
        reject_url(application_id),
        json={"reasons": ["missing_required_skills"], "internal_note": note},
        headers=headers,
    )


# --- on_application_rejected ----------------------------------------------------


async def test_on_application_rejected_writes_the_draft(
    db_session, recruiter, skills, provider
):
    # spec 005 RF-F6-02.1 · plan P-19
    opening = await published_opening(db_session, recruiter, skills)
    row = await add_application(db_session, opening.id, stage=ApplicationStage.REJECTED)
    await db_session.commit()

    await applications_service.on_application_rejected(db_session, row.id, provider)

    stored = await reload(db_session, row.id)
    assert stored.feedback_text
    assert stored.feedback_source == FeedbackSource.LLM
    assert len(provider.calls) == 1


async def test_on_application_rejected_does_not_discard_saved_edits(
    db_session, recruiter, skills, provider
):
    # plan P-19: discard_edits=False, so an edited draft raises feedback_has_edits
    opening = await published_opening(db_session, recruiter, skills)
    row = await add_application(db_session, opening.id, stage=ApplicationStage.REJECTED)
    row.feedback_text = "EDITED BY THE RECRUITER"
    row.feedback_edited = True
    await db_session.commit()

    with pytest.raises(FeedbackHasEditsException):
        await applications_service.on_application_rejected(db_session, row.id, provider)

    stored = await reload(db_session, row.id)
    assert stored.feedback_text == "EDITED BY THE RECRUITER"
    assert stored.feedback_edited is True
    assert provider.calls == []


# --- /reject writes the draft ----------------------------------------------------


@pytest.mark.parametrize(
    "language", [PreferredLanguage.ES, PreferredLanguage.EN], ids=["es", "en"]
)
async def test_reject_leaves_the_template_draft_in_the_preferred_language(
    client, auth_headers, db_session, opening, language
):
    # spec 005 RF-F6-02.2, CA-F6-02-02, 07 · no LLM configured (production wiring)
    other = (
        PreferredLanguage.EN
        if language == PreferredLanguage.ES
        else PreferredLanguage.ES
    )
    row_id = await make(db_session, opening, language=language)

    response = await post_reject(client, auth_headers, row_id)

    assert response.status_code == 200, response.text
    row = await reload(db_session, row_id)
    assert row.stage == ApplicationStage.REJECTED
    assert row.feedback_text
    assert TEXTS[language].thanks_title in row.feedback_text
    assert TEXTS[other].thanks_title not in row.feedback_text
    assert row.feedback_source == FeedbackSource.TEMPLATE
    assert row.feedback_fallback_reason == FeedbackFallbackReason.NO_LLM_CONFIGURED
    assert row.feedback_edited is False
    assert row.feedback_generated_at is not None
    assert row.feedback_published_at is None


@pytest.mark.parametrize(
    "language", [PreferredLanguage.ES, PreferredLanguage.EN], ids=["es", "en"]
)
async def test_reject_with_llm_sends_the_candidate_language_and_stores_llm_draft(
    client, auth_headers, db_session, opening, provider, language
):
    # spec 005 RF-F6-02.1, .2, CA-F6-02-09 (columns)
    row_id = await make(db_session, opening, language=language)

    response = await post_reject(client, auth_headers, row_id)

    assert response.status_code == 200, response.text
    row = await reload(db_session, row_id)
    assert row.feedback_source == FeedbackSource.LLM
    assert row.feedback_fallback_reason is None
    assert "Thank you for applying." in row.feedback_text
    assert TEXTS[language].thanks_title in row.feedback_text
    assert len(provider.calls) == 1
    assert provider.calls[0].language == language.value
    assert row.feedback_generated_at is not None


async def test_reject_with_failing_llm_falls_back_to_the_template(
    client, auth_headers, db_session, opening
):
    # spec 005 RF-F6-02.8 (LLM down is not a failure of /reject)
    fake = FakeLLMProvider("error")
    app.dependency_overrides[get_llm_provider] = lambda: fake
    try:
        row_id = await make(db_session, opening)
        response = await post_reject(client, auth_headers, row_id)
    finally:
        app.dependency_overrides.pop(get_llm_provider, None)

    assert response.status_code == 200, response.text
    row = await reload(db_session, row_id)
    assert row.feedback_source == FeedbackSource.TEMPLATE
    assert row.feedback_fallback_reason == FeedbackFallbackReason.LLM_ERROR
    assert row.feedback_text


async def test_internal_note_is_not_in_the_draft_nor_sent_to_the_provider(
    client, auth_headers, db_session, opening, provider
):
    # spec 005 RF-F6-02.8 · §12
    row_id = await make(db_session, opening, github_username="lucia-gh")

    response = await post_reject(client, auth_headers, row_id)

    assert response.status_code == 200, response.text
    row = await reload(db_session, row_id)
    assert NOTE_SENTINEL not in row.feedback_text
    assert provider.calls
    sent = repr(provider.calls)
    for secret in (NOTE_SENTINEL, "Lucía", "Gómez", EMAIL, "lucia-gh"):
        assert secret not in sent
        assert secret not in row.feedback_text


async def test_internal_note_is_not_in_the_template_draft(
    client, auth_headers, db_session, opening
):
    # spec 005 RF-F6-02.8, no provider
    row_id = await make(db_session, opening)
    await post_reject(client, auth_headers, row_id)
    row = await reload(db_session, row_id)
    assert row.feedback_text
    assert NOTE_SENTINEL not in row.feedback_text
    assert row.rejection_internal_note == NOTE_SENTINEL


async def test_reject_without_a_note_still_generates_the_draft(
    client, auth_headers, db_session, opening, provider
):
    # edge: absent note
    row_id = await make(db_session, opening)
    response = await client.post(
        reject_url(row_id), json={"reasons": ["other"]}, headers=auth_headers
    )
    assert response.status_code == 200, response.text
    assert (await reload(db_session, row_id)).feedback_text


# --- generate_draft fails --------------------------------------------------------


@pytest.fixture
def broken_template(monkeypatch):
    def broken(*args, **kwargs):
        raise ValueError(
            "zq-template-broken Lucía Gómez lucia@example.com NOTA_SENTINELA_QZ"
        )

    monkeypatch.setattr(feedback_drafts, "render_feedback", broken)


async def test_reject_when_generate_draft_raises_still_returns_200_and_no_draft(
    client, auth_headers, db_session, opening, broken_template
):
    # spec 005 RF-F6-02.10 · CA-F6-02-09 · plan P-19
    row_id = await make(db_session, opening)

    response = await post_reject(client, auth_headers, row_id)

    assert response.status_code == 200, response.text
    assert response.json()["stage"] == "rejected"
    row = await reload(db_session, row_id)
    assert row.stage == ApplicationStage.REJECTED
    assert row.rejected_at is not None
    assert row.rejection_internal_note == NOTE_SENTINEL
    assert row.feedback_text is None
    assert row.feedback_source is None
    assert row.feedback_generated_at is None
    assert row.feedback_edited is False


async def test_reject_failure_log_has_id_and_stable_code_without_traceback_or_data(
    client, auth_headers, db_session, opening, caplog, monkeypatch
):
    # spec 005 RF-F6-02.10, §12 · plan P-19 (no logger.exception)
    row_id = await make(db_session, opening, github_username="lucia-gh")
    messages = []
    for text in ("first message Lucía", "second message lucia-gh"):

        def broken(*args, _text=text, **kwargs):
            raise ValueError(f"{_text} {NOTE_SENTINEL} {EMAIL}")

        monkeypatch.setattr(feedback_drafts, "render_feedback", broken)
        await db_session.execute(
            Application.__table__.update()
            .where(Application.__table__.c.id == row_id)
            .values(stage=ApplicationStage.RECEIVED, rejection_reasons=[])
        )
        await db_session.commit()
        caplog.clear()
        caplog.set_level(logging.DEBUG)
        response = await post_reject(client, auth_headers, row_id)
        assert response.status_code == 200, response.text
        failures = [r for r in caplog.records if r.levelno >= logging.ERROR]
        assert len(failures) == 1
        assert "feedback_draft_on_reject_failed" in failures[0].getMessage()
        assert str(row_id) in failures[0].getMessage()
        assert all(r.exc_info is None for r in caplog.records)
        assert all(r.exc_text is None for r in caplog.records)
        assert "Traceback" not in caplog.text
        assert str(row_id) in caplog.text
        for secret in (*SECRETS, "first message", "second message"):
            assert secret not in caplog.text
        messages.append(
            [r.getMessage() for r in failures if str(row_id) in r.getMessage()]
        )
    # the code does not depend on the exception message
    assert messages[0] and messages[0] == messages[1]


async def test_reject_when_llm_crashes_logs_no_prompt(
    client, auth_headers, db_session, opening, caplog
):
    # spec 005 §12: a non-LLMProviderError whose message holds the prompt
    fake = FakeLLMProvider("crash")
    app.dependency_overrides[get_llm_provider] = lambda: fake
    try:
        row_id = await make(db_session, opening, github_username="lucia-gh")
        caplog.set_level(logging.DEBUG)
        response = await post_reject(client, auth_headers, row_id)
    finally:
        app.dependency_overrides.pop(get_llm_provider, None)

    assert response.status_code == 200, response.text
    assert (await reload(db_session, row_id)).stage == ApplicationStage.REJECTED
    assert "Traceback" not in caplog.text
    for secret in SECRETS:
        assert secret not in caplog.text


async def test_reject_success_logs_no_candidate_data(
    client, auth_headers, db_session, opening, provider, caplog
):
    # spec 005 §12
    row_id = await make(db_session, opening, github_username="lucia-gh")
    caplog.set_level(logging.DEBUG)
    response = await post_reject(client, auth_headers, row_id)
    assert response.status_code == 200, response.text
    for secret in SECRETS:
        assert secret not in caplog.text


async def test_reject_hook_failure_rolls_back_the_session_so_the_detail_loads(
    client, auth_headers, db_session, opening, monkeypatch
):
    # plan P-19: the hook leaves the transaction aborted (real DB error); reject
    # rolls back so the detail loads, and the rejection already committed stays
    async def failing(session, application_id, provider):
        await session.execute(sql_text("SELECT 1/0"))

    monkeypatch.setattr(applications_service, "on_application_rejected", failing)
    row_id = await make(db_session, opening)
    response = await post_reject(client, auth_headers, row_id)
    assert response.status_code == 200, response.text
    assert response.json()["stage"] == "rejected"


async def test_failed_hook_logs_do_not_carry_statement_parameters(
    client, auth_headers, db_session, opening, monkeypatch, caplog
):
    # spec 005 §12: a DB error carries the statement and its parameters
    async def failing(session, application_id, provider):
        raise DBAPIError("SELECT secret", {"p": NOTE_SENTINEL}, Exception(EMAIL))

    monkeypatch.setattr(applications_service, "on_application_rejected", failing)
    row_id = await make(db_session, opening)
    caplog.set_level(logging.DEBUG)
    await post_reject(client, auth_headers, row_id)
    assert str(row_id) in caplog.text
    assert NOTE_SENTINEL not in caplog.text
    assert EMAIL not in caplog.text
    assert "Traceback" not in caplog.text


# --- the rest of /reject is unchanged -------------------------------------------


@pytest.mark.parametrize(
    ("stage", "body", "status"),
    [
        (ApplicationStage.REJECTED, {"reasons": ["other"]}, 409),
        (ApplicationStage.RECEIVED, {"reasons": []}, 422),
    ],
    ids=["409", "422"],
)
async def test_reject_errors_do_not_call_the_provider_nor_write_a_draft(
    client, auth_headers, db_session, opening, provider, stage, body, status
):
    # spec 005 §4: the draft only comes with a successful rejection
    row_id = await make(db_session, opening, stage=stage)
    response = await client.post(reject_url(row_id), json=body, headers=auth_headers)
    assert response.status_code == status
    assert provider.calls == []
    assert (await reload(db_session, row_id)).feedback_text is None
