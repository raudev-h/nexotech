"""Pure fit calculation, no database (spec 004 §6, §7.1; plan 004 P-01, P-02, P-03, P-05)."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

from app.models.enums import (
    EvidenceLevel,
    EvidenceSource,
    MatchExplanation,
    RequirementType,
)
from app.services.verified_profile import (
    ProfileEvidence,
    ProfileSkill,
    evidence_level,
)

# Spec 004 §7.1 (Q-01): weight of each requirement type and value of each status.
REQUIREMENT_WEIGHTS = {
    RequirementType.REQUIRED: Decimal(3),
    RequirementType.PREFERRED: Decimal(1),
}
STATUS_VALUES = {
    MatchExplanation.MET: Decimal(1),
    MatchExplanation.PARTIAL: Decimal("0.5"),
    MatchExplanation.DECLARED: Decimal("0.25"),
    MatchExplanation.NO_EVIDENCE: Decimal(0),
}
# Spec 004 §7.1: only met and partial cover a requirement; declared never does.
_COVERING_STATUSES = frozenset({MatchExplanation.MET, MatchExplanation.PARTIAL})
_SCORE_QUANTUM = Decimal("0.01")


@dataclass(frozen=True)
class EvidenceThresholds:
    """Strong-evidence thresholds, read from analysis settings by the caller."""

    min_repositories: int
    recent_months: int


@dataclass(frozen=True)
class FitRequirementInput:
    skill: ProfileSkill
    requirement_type: RequirementType


@dataclass(frozen=True)
class RequirementFit:
    skill: ProfileSkill
    requirement_type: RequirementType
    status: MatchExplanation


@dataclass(frozen=True)
class FitResult:
    score: Decimal
    covers_all_required_skills: bool
    required_covered: int
    required_total: int
    preferred_covered: int
    preferred_total: int
    requirements: tuple[RequirementFit, ...]


def _requirement_status(
    rows: Sequence[ProfileEvidence],
    reference_time: datetime,
    thresholds: EvidenceThresholds,
) -> MatchExplanation:
    """Detected evidence wins over declared, even when weak (spec 004 CA-F3-01-03; RF-F1-07)."""
    detected = [row for row in rows if row.source == EvidenceSource.DETECTED]
    if detected:
        level = evidence_level(
            detected,
            reference_time,
            thresholds.min_repositories,
            thresholds.recent_months,
        )
        return (
            MatchExplanation.MET
            if level == EvidenceLevel.STRONG
            else MatchExplanation.PARTIAL
        )
    if any(row.source == EvidenceSource.DECLARED for row in rows):
        return MatchExplanation.DECLARED
    return MatchExplanation.NO_EVIDENCE


def calculate_fit(
    requirements: Iterable[FitRequirementInput],
    evidence: Iterable[ProfileEvidence],
    *,
    reference_time: datetime,
    thresholds: EvidenceThresholds,
) -> FitResult:
    """Score a candidate against a vacancy (spec 004 §7.1, Q-01).

    Evidence is grouped by skill slug; skills that are not requested are ignored.
    score = sum(weight * value) / sum(weight) * 100, rounded half up to 2 decimals;
    it is 0.00 without requirements.
    """
    by_slug: dict[str, list[ProfileEvidence]] = {}
    for row in evidence:
        by_slug.setdefault(row.skill.slug, []).append(row)

    fits = tuple(
        RequirementFit(
            skill=item.skill,
            requirement_type=item.requirement_type,
            status=_requirement_status(
                by_slug.get(item.skill.slug, []), reference_time, thresholds
            ),
        )
        for item in requirements
    )

    total_weight = Decimal(0)
    weighted_value = Decimal(0)
    covered = {RequirementType.REQUIRED: 0, RequirementType.PREFERRED: 0}
    totals = {RequirementType.REQUIRED: 0, RequirementType.PREFERRED: 0}
    for fit in fits:
        weight = REQUIREMENT_WEIGHTS[fit.requirement_type]
        total_weight += weight
        weighted_value += weight * STATUS_VALUES[fit.status]
        totals[fit.requirement_type] += 1
        if fit.status in _COVERING_STATUSES:
            covered[fit.requirement_type] += 1

    score = (weighted_value * 100 / max(total_weight, Decimal(1))).quantize(
        _SCORE_QUANTUM, rounding=ROUND_HALF_UP
    )
    required_total = totals[RequirementType.REQUIRED]
    required_covered = covered[RequirementType.REQUIRED]
    return FitResult(
        score=score,
        covers_all_required_skills=required_total > 0
        and required_covered == required_total,
        required_covered=required_covered,
        required_total=required_total,
        preferred_covered=covered[RequirementType.PREFERRED],
        preferred_total=totals[RequirementType.PREFERRED],
        requirements=fits,
    )
