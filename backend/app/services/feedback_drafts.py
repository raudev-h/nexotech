"""Feedback drafts: LLM or template, and later the transactions around them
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

from app.core.ports import FeedbackPromptInput, LLMProvider, LLMProviderError
from app.models.enums import FeedbackFallbackReason, FeedbackSource, PreferredLanguage
from app.services.feedback import (
    MAX_FEEDBACK_LENGTH,
    CatalogTerm,
    FeedbackParts,
    FeedbackProse,
    LearningPath,
    ProseRejection,
    assemble_feedback,
    render_feedback,
    template_prose,
    validate_llm_prose,
)
from app.services.feedback_texts import TEXTS

# RNF-BE-14. Read at call time so tests can lower it.
LLM_TIMEOUT_SECONDS: float = 15

logger = logging.getLogger(__name__)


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
