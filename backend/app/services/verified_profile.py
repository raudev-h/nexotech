"""Pure verified-profile logic, no database (spec 003 §9, §11.1, §11.2; plan P-03)."""

import calendar
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

from app.models.enums import (
    AnalysisStatus,
    EvidenceLevel,
    EvidenceSource,
    OwnershipStatus,
    SkillCategory,
)

# Spec 003 §11.1: at most 5 proofs per skill.
MAX_EVIDENCE_LINKS = 5
_CATEGORY_ORDER = {category: index for index, category in enumerate(SkillCategory)}


@dataclass(frozen=True)
class ProfileSkill:
    slug: str
    name: str
    category: SkillCategory


@dataclass(frozen=True)
class ProfileEvidence:
    """One evidence row of a skill, detected or declared."""

    skill: ProfileSkill
    source: EvidenceSource
    repository_full_name: str | None
    repository_url: str | None
    file_path: str | None
    evidence_url: str | None
    last_activity_at: datetime | None


@dataclass(frozen=True)
class ProfileAccount:
    username: str
    ownership_status: OwnershipStatus
    ownership_verified_at: datetime | None


@dataclass(frozen=True)
class EvidenceLink:
    repository_full_name: str | None
    repository_url: str | None
    file_path: str | None
    evidence_url: str | None


@dataclass(frozen=True)
class DetectedSkillProfile:
    skill: ProfileSkill
    repository_count: int
    last_activity_at: datetime | None
    evidence_level: EvidenceLevel
    verified_evidence_level: EvidenceLevel | None
    evidence: tuple[EvidenceLink, ...]


@dataclass(frozen=True)
class VerifiedProfile:
    account: ProfileAccount | None
    detected_skills: tuple[DetectedSkillProfile, ...]
    declared_only_skills: tuple[ProfileSkill, ...]


def _months_before(moment: datetime, months: int) -> datetime:
    """Calendar-month subtraction; a missing day falls back to the month's last."""
    total = moment.year * 12 + (moment.month - 1) - months
    year, month = divmod(total, 12)
    month += 1
    day = min(moment.day, calendar.monthrange(year, month)[1])
    return moment.replace(year=year, month=month, day=day)


def _detected(evidences: Iterable[ProfileEvidence]) -> list[ProfileEvidence]:
    return [e for e in evidences if e.source == EvidenceSource.DETECTED]


def repository_key(evidence: ProfileEvidence) -> str:
    """Case-insensitive repository identity (spec 003 §9); shared with the fit
    calculation."""
    # The detected_has_repository_data CHECK guarantees the repository name.
    return (evidence.repository_full_name or "").casefold()


def evidence_level(
    evidences: Iterable[ProfileEvidence],
    now: datetime,
    min_repositories: int,
    recent_months: int,
) -> EvidenceLevel:
    """``strong`` with >= N distinct repositories and one active in the last M months.

    Repositories are compared case-insensitively; the cutoff is inclusive
    (spec 003 §9). ``now`` must be aware and is converted to UTC.
    """
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    cutoff = _months_before(now.astimezone(UTC), recent_months)
    repositories: set[str] = set()
    has_recent = False
    for evidence in _detected(evidences):
        repositories.add(repository_key(evidence))
        if (
            evidence.last_activity_at is not None
            and evidence.last_activity_at >= cutoff
        ):
            has_recent = True
    if len(repositories) >= min_repositories and has_recent:
        return EvidenceLevel.STRONG
    return EvidenceLevel.WEAK


def _skill_sort_key(skill: ProfileSkill) -> tuple[int, str, str]:
    return (_CATEGORY_ORDER[skill.category], skill.name.casefold(), skill.slug)


def _link_sort_key(evidence: ProfileEvidence) -> tuple[bool, float, str, bool, str]:
    when = evidence.last_activity_at
    return (
        when is None,
        -when.timestamp() if when is not None else 0.0,
        evidence.repository_full_name or "",
        evidence.file_path is not None,
        evidence.file_path or "",
    )


def _detected_skill(
    skill: ProfileSkill,
    evidences: Sequence[ProfileEvidence],
    now: datetime,
    min_repositories: int,
    recent_months: int,
    is_verified: bool,
) -> DetectedSkillProfile:
    level = evidence_level(evidences, now, min_repositories, recent_months)
    dates = [e.last_activity_at for e in evidences if e.last_activity_at is not None]
    links = sorted(evidences, key=_link_sort_key)[:MAX_EVIDENCE_LINKS]
    return DetectedSkillProfile(
        skill=skill,
        repository_count=len({repository_key(e) for e in evidences}),
        last_activity_at=max(dates) if dates else None,
        evidence_level=level,
        verified_evidence_level=level if is_verified else None,
        evidence=tuple(
            EvidenceLink(
                e.repository_full_name, e.repository_url, e.file_path, e.evidence_url
            )
            for e in links
        ),
    )


def build_verified_profile(
    analysis_status: AnalysisStatus,
    username: str | None,
    verified_at: datetime | None,
    evidences: Iterable[ProfileEvidence],
    now: datetime,
    min_repositories: int,
    recent_months: int,
) -> VerifiedProfile:
    """Assemble the profile of a candidate (spec 003 §9, §11.1, §11.2)."""
    rows = list(evidences)
    account = None
    if username is not None:
        account = ProfileAccount(
            username,
            OwnershipStatus.VERIFIED
            if verified_at is not None
            else OwnershipStatus.NOT_VERIFIED,
            verified_at,
        )

    detected: list[DetectedSkillProfile] = []
    if account is not None and analysis_status == AnalysisStatus.COMPLETED:
        by_slug: dict[str, list[ProfileEvidence]] = {}
        for evidence in _detected(rows):
            by_slug.setdefault(evidence.skill.slug, []).append(evidence)
        detected = [
            _detected_skill(
                group[0].skill,
                group,
                now,
                min_repositories,
                recent_months,
                verified_at is not None,
            )
            for group in by_slug.values()
        ]
        detected.sort(key=lambda d: _skill_sort_key(d.skill))

    shown = {d.skill.slug for d in detected}
    declared = {
        e.skill.slug: e.skill
        for e in rows
        if e.source == EvidenceSource.DECLARED and e.skill.slug not in shown
    }
    return VerifiedProfile(
        account=account,
        detected_skills=tuple(detected),
        declared_only_skills=tuple(sorted(declared.values(), key=_skill_sort_key)),
    )
