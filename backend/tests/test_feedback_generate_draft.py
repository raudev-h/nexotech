"""``generate_draft`` with a session (spec 005 RF-F6-02.18, .20, .21, .23,
CA-F6-02-14, 15, 16, plan P-18, §7.2). Task T-BE-03.02.

Real database (``db_session``), ``FakeLLMProvider`` or ``None`` as the provider.
"""

import json
import uuid
from dataclasses import asdict
from datetime import timedelta
from decimal import Decimal

import pytest
from sqlalchemy import func, select, update

from app.core.exceptions import (
    ApplicationNotFoundException,
    ApplicationNotRejectedException,
    FeedbackAlreadyPublishedException,
    FeedbackHasEditsException,
)
from app.models import Application
from app.models.enums import (
    AnalysisStatus,
    ApplicationStage,
    FeedbackFallbackReason,
    FeedbackSource,
    PreferredLanguage,
)
from app.services.feedback_drafts import generate_draft
from app.services.feedback_texts import TEXTS
from tests.fakes import FakeLLMProvider
from tests.helpers import add_application, detected, published_opening

ES = TEXTS[PreferredLanguage.ES]
EN = TEXTS[PreferredLanguage.EN]
NOTE_SENTINEL = "NOTA_SENTINELA_QZ"
NAME_SENTINEL = "NOMBRE_SENTINELA_QZ"
EMAIL_SENTINEL = "correo-sentinela-qz@example.com"
USER_SENTINEL = "usuario-sentinela-qz"
PUBLISHED_TEXT = "PUBLISHED TEXT"
EDITED_TEXT = "EDITED BY THE RECRUITER"

FASTAPI_URL = "https://fastapi.tiangolo.com/tutorial/"
POSTGRES_URL = "https://www.postgresql.org/docs/current/tutorial.html"
DOCKER_URL = "https://docs.docker.com/get-started/"  # the preferred skill


async def rejected(db_session, recruiter, skills, **kwargs) -> Application:
    opening = await published_opening(db_session, recruiter, skills)
    return await add_application(
        db_session,
        opening.id,
        stage=ApplicationStage.REJECTED,
        rejection_reasons=["missing_required_skills"],
        **kwargs,
    )


async def set_columns(session, application_id, **values) -> None:
    # Core update on the table, not the ORM entity: it never synchronizes the
    # in-memory object, so the hooks can prove the lock re-reads the row.
    table = Application.__table__
    await session.execute(
        update(table).where(table.c.id == application_id).values(**values)
    )
    await session.commit()


async def reload(session, application_id) -> Application:
    session.expire_all()
    row = await session.scalar(
        select(Application)
        .where(Application.id == application_id)
        .execution_options(populate_existing=True)
    )
    assert row is not None
    return row


class HookedProvider(FakeLLMProvider):
    """Runs ``hook()`` while the provider is called."""

    def __init__(self, hook) -> None:
        super().__init__("ok")
        self.hook = hook

    async def write_feedback_prose(self, prompt_input):
        await self.hook()
        return await super().write_feedback_prose(prompt_input)


def section(text: str, title: str, next_title: str) -> str:
    return text.split(title, 1)[1].split(next_title, 1)[0]


# --- columns written -------------------------------------------------------------


async def test_generate_draft_with_llm_writes_all_columns(
    db_session, recruiter, skills
):
    # spec 005 RF-F6-02.18
    application = await rejected(db_session, recruiter, skills)
    provider = FakeLLMProvider("ok")

    await generate_draft(db_session, application.id, provider, discard_edits=False)

    row = await reload(db_session, application.id)
    assert row.feedback_text and "Thank you for applying." in row.feedback_text
    assert row.feedback_source == FeedbackSource.LLM
    assert row.feedback_fallback_reason is None
    assert row.feedback_generated_without_analysis is False
    assert row.feedback_learning_path_shortened is False
    assert row.feedback_edited is False
    assert row.feedback_generated_at is not None
    assert row.feedback_generated_at.tzinfo is not None
    # the database clock (constant inside the test savepoint)
    assert row.feedback_generated_at == await db_session.scalar(select(func.now()))
    assert len(provider.calls) == 1


async def test_generate_draft_without_provider_writes_template(
    db_session, recruiter, skills
):
    # spec 005 RF-F6-02.18, .14
    application = await rejected(db_session, recruiter, skills)

    await generate_draft(db_session, application.id, None, discard_edits=False)

    row = await reload(db_session, application.id)
    assert row.feedback_text and ES.thanks_title in row.feedback_text
    assert row.feedback_source == FeedbackSource.TEMPLATE
    assert row.feedback_fallback_reason == FeedbackFallbackReason.NO_LLM_CONFIGURED
    assert row.feedback_edited is False
    assert row.feedback_generated_at is not None
    assert row.feedback_generated_at.tzinfo is not None


async def test_generate_draft_persists_after_rollback(db_session, recruiter, skills):
    # edge case: the write must be committed, not just flushed
    application = await rejected(db_session, recruiter, skills)

    await generate_draft(db_session, application.id, None, discard_edits=False)
    await db_session.rollback()

    row = await reload(db_session, application.id)
    assert row.feedback_text is not None
    assert row.feedback_generated_at is not None


# --- current data ----------------------------------------------------------------


async def test_regenerate_after_adding_evidence_changes_the_draft(
    db_session, recruiter, skills, monkeypatch
):
    # spec 005 CA-F6-02-15, RF-F6-02.21
    monkeypatch.setenv("EVIDENCE_STRONG_MIN_REPOSITORIES", "1")
    application = await rejected(
        db_session, recruiter, skills, github_username="lucia-dev"
    )
    await set_columns(
        db_session, application.id, analysis_status=AnalysisStatus.COMPLETED
    )
    await generate_draft(db_session, application.id, None, discard_edits=False)
    before = (await reload(db_session, application.id)).feedback_text
    assert "FastAPI" in section(before, ES.gaps_title, ES.learning_path_title)
    assert "FastAPI" not in section(before, ES.strengths_title, ES.gaps_title)

    db_session.add(detected(application.id, skills["fastapi"]))
    await db_session.commit()
    await generate_draft(db_session, application.id, None, discard_edits=False)

    after = (await reload(db_session, application.id)).feedback_text
    assert after != before
    assert "FastAPI" in section(after, ES.strengths_title, ES.gaps_title)
    assert "FastAPI" not in section(after, ES.gaps_title, ES.learning_path_title)


async def test_regenerate_with_discard_resets_every_feedback_column(
    db_session, recruiter, skills
):
    # spec 005 CA-F6-02-15
    application = await rejected(db_session, recruiter, skills)
    old = (await reload(db_session, application.id)).created_at
    await set_columns(
        db_session,
        application.id,
        feedback_text=EDITED_TEXT,
        feedback_source=FeedbackSource.TEMPLATE,
        feedback_fallback_reason=FeedbackFallbackReason.LLM_ERROR,
        feedback_generated_without_analysis=True,
        feedback_learning_path_shortened=True,
        feedback_edited=True,
        feedback_generated_at=old - timedelta(days=30),
    )
    stale = (await reload(db_session, application.id)).feedback_generated_at

    await generate_draft(
        db_session, application.id, FakeLLMProvider("ok"), discard_edits=True
    )

    row = await reload(db_session, application.id)
    assert row.feedback_source == FeedbackSource.LLM
    assert row.feedback_fallback_reason is None
    assert row.feedback_generated_without_analysis is False
    assert row.feedback_learning_path_shortened is False
    assert row.feedback_edited is False
    assert row.feedback_generated_at > stale


# --- generated without analysis ----------------------------------------------------


@pytest.mark.parametrize(
    "status", [AnalysisStatus.PENDING, AnalysisStatus.RUNNING, AnalysisStatus.FAILED]
)
async def test_generate_draft_without_analysis_lists_only_required_resources(
    db_session, recruiter, skills, status
):
    # spec 005 CA-F6-02-14, RF-F6-02.19
    application = await rejected(
        db_session, recruiter, skills, github_username="lucia-dev"
    )
    values = {"analysis_status": status}
    if status == AnalysisStatus.FAILED:
        values["analysis_error"] = "network_error"
    await set_columns(db_session, application.id, **values)

    await generate_draft(db_session, application.id, None, discard_edits=False)

    row = await reload(db_session, application.id)
    assert row.feedback_generated_without_analysis is True
    assert FASTAPI_URL in row.feedback_text
    assert POSTGRES_URL in row.feedback_text
    assert DOCKER_URL not in row.feedback_text


async def test_generate_draft_not_applicable_is_a_normal_draft(
    db_session, recruiter, skills
):
    # spec 005 CA-F6-02-14
    application = await rejected(db_session, recruiter, skills)
    assert application.analysis_status == AnalysisStatus.NOT_APPLICABLE

    await generate_draft(db_session, application.id, None, discard_edits=False)

    row = await reload(db_session, application.id)
    assert row.feedback_generated_without_analysis is False


# --- 409s and 404 -------------------------------------------------------------------


async def test_generate_draft_not_rejected_raises_and_writes_nothing(
    db_session, recruiter, skills
):
    # spec 005 RF-F6-02.20
    opening = await published_opening(db_session, recruiter, skills)
    application = await add_application(db_session, opening.id)
    provider = FakeLLMProvider("ok")

    with pytest.raises(ApplicationNotRejectedException):
        await generate_draft(db_session, application.id, provider, discard_edits=False)

    row = await reload(db_session, application.id)
    assert row.feedback_text is None
    assert row.feedback_generated_at is None
    assert provider.calls == []


async def test_generate_draft_published_raises_and_keeps_everything(
    db_session, recruiter, skills
):
    # spec 005 RF-F6-02.20, .23
    application = await rejected(db_session, recruiter, skills)
    await set_columns(
        db_session,
        application.id,
        feedback_text=PUBLISHED_TEXT,
        feedback_published_at=Application.__table__.c.created_at,
    )
    before = await reload(db_session, application.id)
    published_at = before.feedback_published_at
    provider = FakeLLMProvider("ok")

    with pytest.raises(FeedbackAlreadyPublishedException):
        await generate_draft(db_session, application.id, provider, discard_edits=True)

    row = await reload(db_session, application.id)
    assert row.feedback_text == PUBLISHED_TEXT
    assert row.feedback_published_at == published_at
    assert row.feedback_generated_at is None
    assert provider.calls == []


async def test_generate_draft_edited_without_discard_raises_and_keeps_text(
    db_session, recruiter, skills
):
    # spec 005 RF-F6-02.20, CA-F6-02-16
    application = await rejected(db_session, recruiter, skills)
    await set_columns(
        db_session, application.id, feedback_text=EDITED_TEXT, feedback_edited=True
    )
    provider = FakeLLMProvider("ok")

    with pytest.raises(FeedbackHasEditsException):
        await generate_draft(db_session, application.id, provider, discard_edits=False)

    row = await reload(db_session, application.id)
    assert row.feedback_text == EDITED_TEXT
    assert row.feedback_edited is True
    assert provider.calls == []


async def test_generate_draft_edited_with_discard_regenerates(
    db_session, recruiter, skills
):
    # spec 005 CA-F6-02-16 (service part)
    application = await rejected(db_session, recruiter, skills)
    await set_columns(
        db_session, application.id, feedback_text=EDITED_TEXT, feedback_edited=True
    )

    await generate_draft(db_session, application.id, None, discard_edits=True)

    row = await reload(db_session, application.id)
    assert row.feedback_text != EDITED_TEXT
    assert ES.thanks_title in row.feedback_text
    assert row.feedback_edited is False
    assert row.feedback_generated_at is not None


async def test_generate_draft_unknown_application_raises_not_found(db_session):
    # spec 005 RF-F6-02.20
    with pytest.raises(ApplicationNotFoundException):
        await generate_draft(db_session, uuid.uuid4(), None, discard_edits=False)


# --- transactions ---------------------------------------------------------------------


async def test_generate_draft_calls_the_llm_outside_a_transaction(
    db_session, recruiter, skills
):
    # spec 005 plan P-18: no connection held during the LLM call
    application = await rejected(db_session, recruiter, skills)
    states: list[bool] = []

    async def hook():
        states.append(db_session.in_transaction())

    await generate_draft(
        db_session, application.id, HookedProvider(hook), discard_edits=False
    )

    assert states == [False]


async def test_generate_draft_rechecks_published_under_the_lock(
    db_session, recruiter, skills
):
    # spec 005 CA-F6-02-18 (service level), RF-F6-02.23
    application = await rejected(db_session, recruiter, skills)

    async def hook():
        await set_columns(
            db_session,
            application.id,
            feedback_text=PUBLISHED_TEXT,
            feedback_published_at=Application.__table__.c.created_at,
        )

    with pytest.raises(FeedbackAlreadyPublishedException):
        await generate_draft(
            db_session, application.id, HookedProvider(hook), discard_edits=True
        )

    row = await reload(db_session, application.id)
    assert row.feedback_text == PUBLISHED_TEXT
    assert row.feedback_generated_at is None


async def test_generate_draft_rechecks_edits_under_the_lock(
    db_session, recruiter, skills
):
    # spec 005 CA-F6-02-18 (service level)
    application = await rejected(db_session, recruiter, skills)

    async def hook():
        await set_columns(
            db_session, application.id, feedback_text=EDITED_TEXT, feedback_edited=True
        )

    with pytest.raises(FeedbackHasEditsException):
        await generate_draft(
            db_session, application.id, HookedProvider(hook), discard_edits=False
        )

    row = await reload(db_session, application.id)
    assert row.feedback_text == EDITED_TEXT
    assert row.feedback_edited is True


async def test_generate_draft_rechecks_stage_under_the_lock(
    db_session, recruiter, skills
):
    # spec 005 RF-F6-02.23: the same three rules after the LLM
    application = await rejected(db_session, recruiter, skills)

    async def hook():
        await set_columns(
            db_session,
            application.id,
            stage=ApplicationStage.IN_REVIEW,
            rejection_reasons=[],
        )

    with pytest.raises(ApplicationNotRejectedException):
        await generate_draft(
            db_session, application.id, HookedProvider(hook), discard_edits=False
        )

    assert (await reload(db_session, application.id)).feedback_text is None


# --- what is not touched ----------------------------------------------------------------


async def test_generate_draft_does_not_touch_other_columns(
    db_session, recruiter, skills
):
    # spec 005 RF-F6-02.18
    application = await rejected(
        db_session, recruiter, skills, rejection_internal_note=NOTE_SENTINEL
    )
    await set_columns(db_session, application.id, fit_score=Decimal("42.50"))
    before = await reload(db_session, application.id)
    snapshot = (
        before.stage,
        list(before.rejection_reasons),
        before.rejection_internal_note,
        before.feedback_published_at,
        before.fit_score,
        before.rejected_at,
    )

    await generate_draft(db_session, application.id, None, discard_edits=False)

    after = await reload(db_session, application.id)
    assert (
        after.stage,
        list(after.rejection_reasons),
        after.rejection_internal_note,
        after.feedback_published_at,
        after.fit_score,
        after.rejected_at,
    ) == snapshot


# --- privacy ------------------------------------------------------------------------------


async def test_internal_note_is_not_in_the_draft_nor_in_the_prompt(
    db_session, recruiter, skills
):
    # spec 005 CA-F6-02-07
    application = await rejected(
        db_session, recruiter, skills, rejection_internal_note=NOTE_SENTINEL
    )
    provider = FakeLLMProvider("ok")

    await generate_draft(db_session, application.id, provider, discard_edits=False)
    await generate_draft(db_session, application.id, None, discard_edits=False)

    assert provider.calls
    prompt = json.dumps([asdict(call) for call in provider.calls], default=str)
    assert NOTE_SENTINEL not in prompt
    assert NOTE_SENTINEL not in (await reload(db_session, application.id)).feedback_text


async def test_candidate_data_is_not_in_the_prompt(db_session, recruiter, skills):
    # spec 005 CA-F6-02-08 (service level)
    application = await rejected(
        db_session,
        recruiter,
        skills,
        email=EMAIL_SENTINEL,
        github_username=USER_SENTINEL,
    )
    await set_columns(db_session, application.id, candidate_name=NAME_SENTINEL)
    provider = FakeLLMProvider("ok")

    await generate_draft(db_session, application.id, provider, discard_edits=False)

    assert provider.calls
    prompt = json.dumps([asdict(call) for call in provider.calls], default=str)
    for sentinel in (NAME_SENTINEL, EMAIL_SENTINEL, USER_SENTINEL):
        assert sentinel.lower() not in prompt.lower()
    text = (await reload(db_session, application.id)).feedback_text
    for sentinel in (NAME_SENTINEL, EMAIL_SENTINEL, USER_SENTINEL):
        assert sentinel.lower() not in text.lower()


# --- language ------------------------------------------------------------------------------


async def test_generate_draft_uses_the_preferred_language(
    db_session, recruiter, skills
):
    # spec 005 CA-F6-02-02
    application = await rejected(db_session, recruiter, skills)
    await set_columns(db_session, application.id, preferred_language="en")

    await generate_draft(db_session, application.id, None, discard_edits=False)

    text = (await reload(db_session, application.id)).feedback_text
    assert EN.thanks_title in text
    assert ES.thanks_title not in text
