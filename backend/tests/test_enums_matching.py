"""Value sets added by feature 004 (explainable matching)."""

from enum import StrEnum

from app.models import enums


def test_application_sort_has_exactly_newest_and_best_fit_in_order():
    # spec 004 §5, §15
    assert issubclass(enums.ApplicationSort, StrEnum)
    assert [m.value for m in enums.ApplicationSort] == ["newest", "best_fit"]


def test_match_explanation_has_exactly_the_four_values_in_order():
    # spec 004 §5, §15
    assert issubclass(enums.MatchExplanation, StrEnum)
    assert [m.value for m in enums.MatchExplanation] == [
        "met",
        "partial",
        "declared",
        "no_evidence",
    ]
