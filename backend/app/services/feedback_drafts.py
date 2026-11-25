"""Feedback drafts: LLM or template, and the transactions around them
(spec 005 RF-F6-02, plan P-15, P-18).

The logs carry only the application id, the source, the fallback reason and the
rule or error code: never the text, the prose, the prompt nor the message of a
provider error (RF-F6-T.3).
"""

import asyncio
import logging
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    ApplicationNotFoundException,
    ApplicationNotRejectedException,
    FeedbackAlreadyPublishedException,
    FeedbackHasEditsException,
)
from app.core.ports import FeedbackPromptInput, LLMProvider, LLMProviderError
from app.models import Application
from app.models.enums import (
    ApplicationStage,
    FeedbackFallbackReason,
    FeedbackSource,
    PreferredLanguage,
)
from app.repositories import applications as applications_repository
from app.repositories import skills as skills_repository
from app.services import fit_scores
from app.services.feedback import (
    MAX_FEEDBACK_LENGTH,
    CatalogTerm,
    FeedbackParts,
    FeedbackProse,
    LearningPath,
    ProseRejection,
    assemble_feedback,
    build_feedback_parts,
    build_learning_path,
    build_prompt_input,
    render_feedback,
    template_prose,
    validate_llm_prose,
)
from app.services.feedback_texts import TEXTS
from app.services.fit import calculate_fit

# RNF-BE-14. Read at call time so tests can lower it.
LLM_TIMEOUT_SECONDS: float = 15

logger = logging.getLogger(__name__)


def is_feedback_overdue(
    application: Application, database_now: datetime, days: int
) -> bool:
    """Rejected, never published and rejected more than ``days`` x 24 h before
    ``database_now`` (spec 005 §5, RF-F6-05; plan P-25). Pure: reads nothing else."""
    if (
        application.stage != ApplicationStage.REJECTED
        or application.rejected_at is None
        or application.feedback_published_at is not None
    ):
        return False
    return database_now - application.rejected_at > timedelta(days=days)


@dataclass(frozen=True)
class DraftResult:
    text: str
    source: FeedbackSource
    fallback_reason: FeedbackFallbackReason | None
    learning_path_shortened: bool
    generated_without_analysis: bool


async def _llm_prose(
    provider: LLMProvider,
    prompt_input: FeedbackPromptInput,
    catalog: Sequence[CatalogTerm],
) -> FeedbackProse | tuple[FeedbackFallbackReason, str]:
    """The LLM prose, or the fallback reason plus the code that goes to the log."""
    try:
        async with asyncio.timeout(LLM_TIMEOUT_SECONDS):
            raw = await provider.write_feedback_prose(prompt_input)
    except TimeoutError:
        return FeedbackFallbackReason.LLM_TIMEOUT, "timeout"
    except LLMProviderError as error:
        return FeedbackFallbackReason.LLM_ERROR, error.code
    except Exception as error:  # noqa: BLE001 - any failure means the template
        # Only the class name: the message may carry the prompt (RF-F6-T.3).
        return FeedbackFallbackReason.LLM_ERROR, type(error).__name__
    prose = validate_llm_prose(raw, prompt_input, catalog)
    if isinstance(prose, ProseRejection):
        return FeedbackFallbackReason.OUTPUT_REJECTED, prose.value
    return prose


async def write_draft(
    parts: FeedbackParts,
    path: LearningPath,
    prompt_input: FeedbackPromptInput,
    catalog: Sequence[CatalogTerm],
    provider: LLMProvider | None,
    language: PreferredLanguage,
    *,
    application_id: uuid.UUID,
) -> DraftResult:
    """Draft with the LLM prose when it is usable, with the template otherwise
    (RF-F6-02.14 to .17). Makes no database access."""
    texts = TEXTS[language]
    if provider is None:
        outcome: FeedbackProse | tuple[FeedbackFallbackReason, str] = (
            FeedbackFallbackReason.NO_LLM_CONFIGURED,
            "none",
        )
    else:
        outcome = await _llm_prose(provider, prompt_input, catalog)

    if isinstance(outcome, FeedbackProse):
        text = assemble_feedback(parts, path, outcome, texts, language)
        if len(text) <= MAX_FEEDBACK_LENGTH:
            logger.info(
                "feedback draft for application %s: source=%s",
                application_id,
                FeedbackSource.LLM.value,
            )
            return DraftResult(
                text=text,
                source=FeedbackSource.LLM,
                fallback_reason=None,
                learning_path_shortened=False,
                generated_without_analysis=parts.generated_without_analysis,
            )
        # LLM prose that does not fit is discarded, not shortened (plan P-09).
        outcome = (
            FeedbackFallbackReason.OUTPUT_REJECTED,
            ProseRejection.TOO_LONG.value,
        )

    reason, code = outcome
    logger.warning(
        "feedback draft for application %s: source=%s reason=%s code=%s",
        application_id,
        FeedbackSource.TEMPLATE.value,
        reason.value,
        code,
    )
    rendered = render_feedback(
        parts, path, template_prose(parts, texts), texts, language
    )
    return DraftResult(
        text=rendered.text,
        source=FeedbackSource.TEMPLATE,
        fallback_reason=reason,
        learning_path_shortened=rendered.learning_path_shortened,
        generated_without_analysis=parts.generated_without_analysis,
    )


def _check_can_generate(
    application: Application | None, *, discard_edits: bool
) -> Application:
    """The 404 and 409 rules of generating, in the order of plan P-23."""
    if application is None:
        raise ApplicationNotFoundException()
    if application.stage != ApplicationStage.REJECTED:
        raise ApplicationNotRejectedException()
    if application.feedback_published_at is not None:
        raise FeedbackAlreadyPublishedException()
    if application.feedback_edited and not discard_edits:
        raise FeedbackHasEditsException()
    return application


async def generate_draft(
    session: AsyncSession,
    application_id: uuid.UUID,
    provider: LLMProvider | None,
    *,
    discard_edits: bool,
) -> None:
    """Generate or regenerate the draft with the current F1 and F3 data
    (RF-F6-02.20 to .23, plan P-18).

    The LLM is called with no open transaction, so no pooled connection waits on
    it. Then the row is locked and the rules are checked again: a publication
    or an edit saved meanwhile wins and the new draft is discarded. Commits.
    """
    application = _check_can_generate(
        await applications_repository.get(session, application_id, with_seniority=True),
        discard_edits=discard_edits,
    )
    opening = application.job_opening
    requirements = fit_scores.requirements_input(opening.requirements)
    fit = calculate_fit(
        requirements,
        [fit_scores.profile_evidence(row) for row in application.skill_evidence],
        # Current time on purpose (RF-F6-02.20: current data), even if the
        # detail view uses fit_computed_at.
        reference_time=datetime.now(UTC),
        thresholds=fit_scores.thresholds(),
    )
    parts = build_feedback_parts(
        fit.requirements, application.rejection_reasons, application.analysis_status
    )
    language = application.preferred_language
    path = build_learning_path(
        parts,
        {row.skill.slug: row.skill.learning_resources for row in opening.requirements},
        language,
    )
    prompt_input = build_prompt_input(
        fit.requirements, parts, language, opening.title, opening.seniority_level.value
    )
    catalog = [
        CatalogTerm(name=name, aliases=tuple(aliases))
        for name, aliases in await skills_repository.list_catalog_terms(session)
    ]
    # End the read transaction before waiting on the LLM (precedent: step 7 of
    # ``applications.create``).
    await session.commit()

    draft = await write_draft(
        parts,
        path,
        prompt_input,
        catalog,
        provider,
        language,
        application_id=application_id,
    )

    application = _check_can_generate(
        await applications_repository.lock(session, application_id),
        discard_edits=discard_edits,
    )
    application.feedback_text = draft.text
    application.feedback_source = draft.source.value
    application.feedback_fallback_reason = (
        draft.fallback_reason.value if draft.fallback_reason else None
    )
    application.feedback_generated_without_analysis = draft.generated_without_analysis
    application.feedback_learning_path_shortened = draft.learning_path_shortened
    application.feedback_generated_at = func.now()
    application.feedback_edited = False
    await session.commit()


async def _lock_rejected_unpublished(
    session: AsyncSession, application_id: uuid.UUID
) -> Application:
    application = await applications_repository.lock(session, application_id)
    if application is None:
        raise ApplicationNotFoundException()
    if application.stage != ApplicationStage.REJECTED:
        raise ApplicationNotRejectedException()
    if application.feedback_published_at is not None:
        raise FeedbackAlreadyPublishedException()
    return application


async def save_text(
    session: AsyncSession, application_id: uuid.UUID, text: str
) -> None:
    """Saves the recruiter text as sent, under ``FOR UPDATE`` (plan P-21).
    ``feedback_edited`` becomes true only when the text changes. Commits."""
    application = await _lock_rejected_unpublished(session, application_id)
    if text != application.feedback_text:
        application.feedback_text = text
        application.feedback_edited = True
    await session.commit()


async def publish(session: AsyncSession, application_id: uuid.UUID, text: str) -> None:
    """Stores the sent text and the database time as publication, in one
    transaction (plan P-22). Commits."""
    application = await _lock_rejected_unpublished(session, application_id)
    if text != application.feedback_text:
        application.feedback_text = text
        application.feedback_edited = True
    application.feedback_published_at = func.now()
    await session.commit()
