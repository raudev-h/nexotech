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
    EvidenceLink,
    ProfileEvidence,
    ProfileSkill,
    evidence_level,
    repository_key,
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
    repository_count: int
    latest_activity_at: datetime | None
    evidence_count: int
    evidence: tuple[EvidenceLink, ...]


@dataclass(frozen=True)
class FitResult:
    score: Decimal
    covers_all_required_skills: bool
    required_covered: int
    required_total: int
    preferred_covered: int
    preferred_total: int
    requirements: tuple[RequirementFit, ...]


def _evidence_sort_key(
    row: ProfileEvidence,
) -> tuple[bool, float, str, bool, str, str, str]:
    """Spec 004 §7.1 order: last_activity_at DESC (NULLs last), repository name ASC,
    file_path ASC (NULLs first), then repository_url and evidence_url ASC.

    ``ProfileEvidence`` carries no ``id`` (the last key in spec §7.1). Within one
    requirement, repository_url with file_path is unique (unique index), so the
    order is total; evidence_url closes the key over every EvidenceLink field.
    """
    when = row.last_activity_at
    return (
        when is None,
        -when.timestamp() if when is not None else 0.0,
        row.repository_full_name or "",
        row.file_path is not None,
        row.file_path or "",
        row.repository_url or "",
        row.evidence_url or "",
    )


def _requirement_fit(
    item: FitRequirementInput,
    rows: Sequence[ProfileEvidence],
    reference_time: datetime,
    thresholds: EvidenceThresholds,
) -> RequirementFit:
    """Detected evidence wins over declared, even when weak (spec 004 CA-F3-01-03; RF-F1-07)."""
    detected = [row for row in rows if row.source == EvidenceSource.DETECTED]
    if not detected:
        declared = any(row.source == EvidenceSource.DECLARED for row in rows)
        return RequirementFit(
            skill=item.skill,
            requirement_type=item.requirement_type,
            status=(
                MatchExplanation.DECLARED if declared else MatchExplanation.NO_EVIDENCE
            ),
            repository_count=0,
            latest_activity_at=None,
            evidence_count=0,
            evidence=(),
        )
    level = evidence_level(
        detected,
        reference_time,
        thresholds.min_repositories,
        thresholds.recent_months,
    )
    dates = [row.last_activity_at for row in detected if row.last_activity_at]
    return RequirementFit(
        skill=item.skill,
        requirement_type=item.requirement_type,
        status=(
            MatchExplanation.MET
            if level == EvidenceLevel.STRONG
            else MatchExplanation.PARTIAL
        ),
        repository_count=len({repository_key(row) for row in detected}),
        latest_activity_at=max(dates, default=None),
        evidence_count=len(detected),
        evidence=tuple(
            EvidenceLink(
                row.repository_full_name,
                row.repository_url,
                row.file_path,
                row.evidence_url,
            )
            for row in sorted(detected, key=_evidence_sort_key)
        ),
    )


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

    # Required before preferred, then by slug (spec 004 §7.1 "Orden determinista").
    ordered = sorted(
        requirements,
        key=lambda item: (
            item.requirement_type != RequirementType.REQUIRED,
            item.skill.slug,
        ),
    )
    fits = tuple(
        _requirement_fit(
            item, by_slug.get(item.skill.slug, []), reference_time, thresholds
        )
        for item in ordered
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
