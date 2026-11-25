"""Value sets added by feature 005 (feedback to the rejected candidate)."""

from enum import StrEnum

from app.models import enums


def test_feedback_source_has_exactly_llm_and_template_in_order():
    """T-BE-00.01, spec 005 §6, RF-F6-02.17."""
    assert issubclass(enums.FeedbackSource, StrEnum)
    assert [m.value for m in enums.FeedbackSource] == ["llm", "template"]


def test_feedback_fallback_reason_has_exactly_the_four_reasons_in_order():
    """T-BE-00.01, spec 005 §6, RF-F6-02.17."""
    assert issubclass(enums.FeedbackFallbackReason, StrEnum)
    assert [m.value for m in enums.FeedbackFallbackReason] == [
        "no_llm_configured",
        "llm_error",
        "llm_timeout",
        "output_rejected",
    ]
