"""Value sets added by feature 003 (verified profile)."""

from enum import StrEnum

from app.models import enums


def test_evidence_level_has_exactly_strong_and_weak_in_order():
    # spec 003 §5
    assert issubclass(enums.EvidenceLevel, StrEnum)
    assert [m.value for m in enums.EvidenceLevel] == ["strong", "weak"]


def test_ownership_status_has_exactly_verified_and_not_verified_in_order():
    # spec 003 §5
    assert issubclass(enums.OwnershipStatus, StrEnum)
    assert [m.value for m in enums.OwnershipStatus] == ["verified", "not_verified"]


def test_ownership_check_result_has_exactly_the_four_results_in_order():
    # spec 003 §8.2
    assert issubclass(enums.OwnershipCheckResult, StrEnum)
    assert [m.value for m in enums.OwnershipCheckResult] == [
        "verified",
        "code_not_found",
        "user_not_found",
        "unavailable",
    ]
