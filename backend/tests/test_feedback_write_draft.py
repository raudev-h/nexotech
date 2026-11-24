"""Draft writing with fallback (spec 005 RF-F6-02.14..17, RNF-BE-14, plan P-09, P-15).

Covers T-BE-03.01: CA-F6-02-11, CA-F6-02-12, CA-F6-02-13 and the log part of
CA-F6-T-03. No database or network: ``FakeLLMProvider`` stands in for the LLM.
"""

import asyncio
import json
import logging
import time
import uuid
from datetime import UTC, datetime

import pytest

from app.core.ports import LLMProviderError
from app.models.enums import (
    AnalysisStatus,
    FeedbackFallbackReason,
    FeedbackSource,
    MatchExplanation,
    PreferredLanguage,
    RequirementType,
    SkillCategory,
)
from app.services import feedback_drafts
from app.services.feedback import (
    MAX_FEEDBACK_LENGTH,
    CatalogTerm,
    FeedbackProse,
    ProseRejection,
    assemble_feedback,
    build_feedback_parts,
    build_learning_path,
    build_prompt_input,
    render_feedback,
    template_prose,
)
from app.services.feedback_drafts import DraftResult, write_draft
from app.services.feedback_texts import TEXTS
from app.services.fit import RequirementFit
from app.services.verified_profile import ProfileSkill
from tests.fakes import FakeLLMProvider

ES = PreferredLanguage.ES
LOGGER = "app.services.feedback_drafts"
TITLE_SENTINEL = "TITULO_SENTINELA"
CATALOG_TERMS = [CatalogTerm("Django", ()), CatalogTerm("Python", ())]

REQ = RequirementType.REQUIRED
PREF = RequirementType.PREFERRED
LLM_PROSE = (
    "Thank you for applying.",
    "These are your strengths.",
    "These are areas to grow.",
    "These resources can help.",
)


def fit(name: str, status: MatchExplanation, kind: RequirementType = REQ):
    detected = status in (MatchExplanation.MET, MatchExplanation.PARTIAL)
    return RequirementFit(
        skill=ProfileSkill(
            slug=name.lower(), name=name, category=SkillCategory.LANGUAGE
        ),
        requirement_type=kind,
        status=status,
        repository_count=2 if detected else 0,
        latest_activity_at=datetime(2026, 3, 4, tzinfo=UTC) if detected else None,
        evidence_count=0,
        evidence=(),
    )


def resources_for(slug: str, count: int = 1) -> list[dict[str, str]]:
    return [
        {
            "title": f"{slug} course {index}",
            "url": f"https://c.example/{slug}/{index}",
            "language": "es" if index % 2 == 0 else "en",
        }
        for index in range(count)
    ]


def build(requirements, status=AnalysisStatus.COMPLETED, resources=None):
    parts = build_feedback_parts(requirements, (), status)
    resources = resources or {
        item.skill.slug: resources_for(item.skill.slug) for item in requirements
    }
    path = build_learning_path(parts, resources, ES)
    prompt = build_prompt_input(requirements, parts, ES, TITLE_SENTINEL, "junior")
    return parts, path, prompt


MIXED = [
    fit("Beta", MatchExplanation.MET),
    fit("Charlie", MatchExplanation.NO_EVIDENCE),
]


async def draft(
    provider, requirements=MIXED, status=AnalysisStatus.COMPLETED, app_id=None
):
    parts, path, prompt = build(requirements, status)
    app_id = app_id or uuid.uuid4()
    result = await write_draft(
        parts, path, prompt, CATALOG_TERMS, provider, ES, application_id=app_id
    )
    return result, parts, path, prompt, app_id


def template_text(parts, path) -> str:
    return render_feedback(
        parts, path, template_prose(parts, TEXTS[ES]), TEXTS[ES], ES
    ).text


def records(caplog):
    return [r for r in caplog.records if r.name == LOGGER]


def all_logged(caplog) -> str:
    return "\n".join(r.getMessage() for r in caplog.records)


@pytest.fixture
def debug(caplog):
    caplog.set_level(logging.DEBUG)
    return caplog


# ------------------------------------------------------------ CA-F6-02-11


async def test_valid_llm_prose_gives_llm_source_and_its_sentences():
    """CA-F6-02-11, RF-F6-02.14"""
    provider = FakeLLMProvider("ok")
    result, *_ = await draft(provider)
    assert isinstance(result, DraftResult)
    assert result.source == FeedbackSource.LLM
    assert result.fallback_reason is None
    assert result.learning_path_shortened is False
    assert all(sentence in result.text for sentence in LLM_PROSE)
    assert "Beta" in result.text and "Charlie" in result.text


async def test_provider_receives_exactly_the_given_prompt_input():
    """CA-F6-02-11, plan P-04"""
    provider = FakeLLMProvider("ok")
    _, _, _, prompt, _ = await draft(provider)
    assert len(provider.calls) == 1
    assert provider.calls[0] is prompt


async def test_llm_draft_keeps_the_full_learning_path_without_shortening():
    """plan P-09: LLM prose is assembled with the FULL path"""

    provider = FakeLLMProvider("ok")
    result, parts, path, _, _ = await draft(provider)
    expected = assemble_feedback(parts, path, FeedbackProse(*LLM_PROSE), TEXTS[ES], ES)
    assert result.text == expected


# ------------------------------------------------------------ CA-F6-02-12


async def test_no_provider_uses_template_with_no_llm_configured():
    """CA-F6-02-12, RF-F6-02.15"""
    result, parts, path, _, _ = await draft(None)
    assert result.source == FeedbackSource.TEMPLATE
    assert result.fallback_reason == FeedbackFallbackReason.NO_LLM_CONFIGURED
    assert result.text == template_text(parts, path)


async def test_provider_error_uses_template_with_llm_error():
    """CA-F6-02-12, RF-F6-02.17"""
    provider = FakeLLMProvider("error")
    result, parts, path, _, _ = await draft(provider)
    assert result.source == FeedbackSource.TEMPLATE
    assert result.fallback_reason == FeedbackFallbackReason.LLM_ERROR
    assert result.text == template_text(parts, path)


async def test_unexpected_exception_uses_template_with_llm_error():
    """RF-F6-02.17: any exception, not only LLMProviderError"""
    provider = FakeLLMProvider("crash")
    result, parts, path, _, _ = await draft(provider)
    assert result.fallback_reason == FeedbackFallbackReason.LLM_ERROR
    assert result.text == template_text(parts, path)


async def test_timeout_uses_template_with_llm_timeout_and_returns_fast(monkeypatch):
    """CA-F6-02-12, RNF-BE-14"""
    monkeypatch.setattr(feedback_drafts, "LLM_TIMEOUT_SECONDS", 0.05)
    provider = FakeLLMProvider("wait")
    started = time.monotonic()
    result, parts, path, _, _ = await draft(provider)
    assert time.monotonic() - started < 2
    assert result.source == FeedbackSource.TEMPLATE
    assert result.fallback_reason == FeedbackFallbackReason.LLM_TIMEOUT
    assert result.text == template_text(parts, path)


def test_default_timeout_is_15_seconds():
    """RNF-BE-14"""
    assert feedback_drafts.LLM_TIMEOUT_SECONDS == 15


async def test_template_draft_without_analysis_copies_the_flag():
    """generated_without_analysis is copied from the parts"""
    result, parts, path, _, _ = await draft(
        None, requirements=MIXED, status=AnalysisStatus.FAILED
    )
    assert parts.generated_without_analysis is True
    assert result.generated_without_analysis is True
    assert result.text == template_text(parts, path)


async def test_llm_draft_copies_generated_without_analysis_false():
    result, *_ = await draft(FakeLLMProvider("ok"))
    assert result.generated_without_analysis is False


async def test_llm_draft_copies_generated_without_analysis_true():
    result, parts, *_ = await draft(
        FakeLLMProvider("ok"), status=AnalysisStatus.PENDING
    )
    assert parts.generated_without_analysis is True
    assert result.generated_without_analysis is True
    assert result.source == FeedbackSource.LLM


# ------------------------------------------------------------ CA-F6-02-13


@pytest.mark.parametrize("mode", ["invalid_json", "url", "foreign_skill"])
async def test_rejected_output_uses_template_with_output_rejected(mode):
    """CA-F6-02-13, RF-F6-02.16, .17"""
    result, parts, path, _, _ = await draft(FakeLLMProvider(mode))
    assert result.source == FeedbackSource.TEMPLATE
    assert result.fallback_reason == FeedbackFallbackReason.OUTPUT_REJECTED
    assert result.text == template_text(parts, path)
    assert "Visit" not in result.text and "Django" not in result.text


def _long_response() -> str:
    # Valid, no URL nor foreign skill, raw reply under the limit.
    intro = ("palabra " * 237).strip()  # ~1900 chars
    assert len(intro) * 4 < MAX_FEEDBACK_LENGTH
    return json.dumps(
        {
            "thanks": intro,
            "strengths_intro": intro,
            "gaps_intro": intro,
            "learning_path_intro": intro,
        }
    )


def _many_gaps():
    return [fit(f"Gap{index:02d}", MatchExplanation.NO_EVIDENCE) for index in range(15)]


async def test_valid_prose_that_makes_the_draft_too_long_uses_template(debug):
    """CA-F6-02-13, plan P-09: too_long after assembling with the full path"""
    requirements = _many_gaps()
    parts, path, prompt = build(
        requirements,
        resources={
            item.skill.slug: resources_for(item.skill.slug, 4) for item in requirements
        },
    )
    provider = FakeLLMProvider("ok", response=_long_response())
    result = await write_draft(
        parts, path, prompt, CATALOG_TERMS, provider, ES, application_id=uuid.uuid4()
    )
    expected = render_feedback(
        parts, path, template_prose(parts, TEXTS[ES]), TEXTS[ES], ES
    )
    assert result.source == FeedbackSource.TEMPLATE
    assert result.fallback_reason == FeedbackFallbackReason.OUTPUT_REJECTED
    assert result.text == expected.text
    assert result.learning_path_shortened == expected.learning_path_shortened
    assert len(result.text) <= MAX_FEEDBACK_LENGTH
    assert "palabra" not in result.text
    assert ProseRejection.TOO_LONG.value in all_logged(debug)


def _assert_no_leak(caplog, result, prompt, *extra):
    text = all_logged(caplog)
    for sentence in (*LLM_PROSE, "Visit https://example.com", "You could learn Django"):
        assert sentence not in text
    assert TITLE_SENTINEL not in text
    assert "this is not json" not in text
    assert result.text not in text
    assert "Beta" not in text and "Charlie" not in text
    for item in extra:
        assert item not in text


async def test_ok_logs_one_info_record_without_prose(debug):
    """CA-F6-T-03, RNF-BE-14, plan §8"""
    result, _, _, prompt, app_id = await draft(FakeLLMProvider("ok"))
    [record] = records(debug)
    assert record.levelno == logging.INFO
    message = record.getMessage()
    assert str(app_id) in message
    assert "llm" in message
    _assert_no_leak(debug, result, prompt)


async def test_crash_logs_class_name_not_message(debug):
    """CA-F6-T-03: exception class name only, never str(exc)"""
    result, _, _, prompt, app_id = await draft(FakeLLMProvider("crash"))
    [record] = records(debug)
    assert record.levelno == logging.WARNING
    message = record.getMessage()
    assert str(app_id) in message
    assert FeedbackFallbackReason.LLM_ERROR.value in message
    assert "RuntimeError" in message
    assert "template" in message
    _assert_no_leak(debug, result, prompt, "job_title", "seniority_level")
    assert record.exc_info is None or record.exc_info[0] is None


async def test_provider_error_logs_error_code(debug):
    """CA-F6-T-03"""
    result, _, _, prompt, app_id = await draft(FakeLLMProvider("error"))
    [record] = records(debug)
    assert record.levelno == logging.WARNING
    message = record.getMessage()
    assert str(app_id) in message
    assert FeedbackFallbackReason.LLM_ERROR.value in message
    assert "llm_http_error" in message
    _assert_no_leak(debug, result, prompt)


async def test_provider_error_uses_the_code_attribute():
    """The code of LLMProviderError is what is logged, not the message"""

    class Custom:
        async def write_feedback_prose(self, prompt_input):
            raise LLMProviderError("llm_invalid_response")

    logger = logging.getLogger(LOGGER)
    handler = _Collector()
    logger.addHandler(handler)
    try:
        await draft(Custom())
    finally:
        logger.removeHandler(handler)
    [record] = handler.records
    assert "llm_invalid_response" in record.getMessage()


class _Collector(logging.Handler):
    def __init__(self):
        super().__init__(logging.DEBUG)
        self.records: list[logging.LogRecord] = []

    def emit(self, record):
        self.records.append(record)


async def test_rejected_url_logs_rule_without_prose(debug):
    """CA-F6-T-03, RF-F6-02.17: the rule only goes to the log"""
    result, _, _, prompt, app_id = await draft(FakeLLMProvider("url"))
    [record] = records(debug)
    assert record.levelno == logging.WARNING
    message = record.getMessage()
    assert str(app_id) in message
    assert FeedbackFallbackReason.OUTPUT_REJECTED.value in message
    assert ProseRejection.CONTAINS_URL.value in message
    _assert_no_leak(debug, result, prompt, "example.com")


async def test_rejected_foreign_skill_logs_rule_not_the_skill(debug):
    result, _, _, prompt, _ = await draft(FakeLLMProvider("foreign_skill"))
    [record] = records(debug)
    assert ProseRejection.FOREIGN_SKILL.value in record.getMessage()
    _assert_no_leak(debug, result, prompt)


async def test_invalid_json_logs_rule(debug):
    result, _, _, prompt, _ = await draft(FakeLLMProvider("invalid_json"))
    [record] = records(debug)
    assert ProseRejection.INVALID_JSON.value in record.getMessage()
    _assert_no_leak(debug, result, prompt)


async def test_no_provider_logs_one_warning_with_reason(debug):
    _, _, _, _, app_id = await draft(None)
    [record] = records(debug)
    assert record.levelno == logging.WARNING
    message = record.getMessage()
    assert str(app_id) in message
    assert FeedbackFallbackReason.NO_LLM_CONFIGURED.value in message


async def test_timeout_logs_one_warning_with_reason(debug, monkeypatch):
    monkeypatch.setattr(feedback_drafts, "LLM_TIMEOUT_SECONDS", 0.05)
    result, _, _, prompt, app_id = await draft(FakeLLMProvider("wait"))
    [record] = records(debug)
    assert record.levelno == logging.WARNING
    message = record.getMessage()
    assert str(app_id) in message
    assert FeedbackFallbackReason.LLM_TIMEOUT.value in message
    _assert_no_leak(debug, result, prompt)


async def test_too_long_logs_rule_without_prose(debug):
    requirements = _many_gaps()
    parts, path, prompt = build(
        requirements,
        resources={
            item.skill.slug: resources_for(item.skill.slug, 4) for item in requirements
        },
    )
    provider = FakeLLMProvider("ok", response=_long_response())
    app_id = uuid.uuid4()
    result = await write_draft(
        parts, path, prompt, CATALOG_TERMS, provider, ES, application_id=app_id
    )
    [record] = records(debug)
    assert str(app_id) in record.getMessage()
    assert "palabra" not in all_logged(debug)
    assert result.text not in all_logged(debug)


async def test_a_cancelled_request_is_not_turned_into_a_template_draft(caplog):
    """A cancelled request must propagate ``CancelledError`` (it is not an
    ``Exception``), with no draft and no log record."""
    caplog.set_level(logging.DEBUG)
    provider = FakeLLMProvider("wait")
    task = asyncio.create_task(draft(provider))
    await provider.started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert records(caplog) == []
