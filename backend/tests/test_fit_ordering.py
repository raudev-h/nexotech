"""Fit evidence summary, deterministic order and speed (spec 004 §7.1, §8.2, §11).

T-BE-01.03 (CA-F3-01-02, CA-F3-02-02) and T-BE-01.04 (CA-F3-01-08). No database.
The evidence cap of 5 is applied later in the API schema, not in calculate_fit.
"""

import random
import time
from datetime import UTC, datetime, timedelta

import pytest

from app.models.enums import (
    EvidenceSource,
    RequirementType,
    SkillCategory,
)
from app.services.fit import (
    EvidenceThresholds,
    FitRequirementInput,
    calculate_fit,
)
from app.services.verified_profile import EvidenceLink, ProfileEvidence, ProfileSkill

NOW = datetime(2025, 6, 15, 12, 0, tzinfo=UTC)
THRESHOLDS = EvidenceThresholds(2, 12)
REQ = RequirementType.REQUIRED
PREF = RequirementType.PREFERRED

FASTAPI = ProfileSkill("fastapi", "FastAPI", SkillCategory.FRAMEWORK)
POSTGRES = ProfileSkill("postgresql", "PostgreSQL", SkillCategory.DATABASE)
DOCKER = ProfileSkill("docker", "Docker", SkillCategory.TOOL)
AWS = ProfileSkill("aws", "AWS", SkillCategory.CLOUD)


def det(
    skill,
    repo="ana/api",
    when=NOW - timedelta(days=30),
    path="pyproject.toml",
    repo_url=None,
    evidence_url=None,
):
    return ProfileEvidence(
        skill=skill,
        source=EvidenceSource.DETECTED,
        repository_full_name=repo,
        repository_url=repo_url or f"https://github.com/{repo}",
        file_path=path,
        evidence_url=evidence_url or f"https://github.com/{repo}/blob/main/{path}",
        last_activity_at=when,
    )


def dec(skill):
    return ProfileEvidence(
        skill=skill,
        source=EvidenceSource.DECLARED,
        repository_full_name=None,
        repository_url=None,
        file_path=None,
        evidence_url=None,
        last_activity_at=None,
    )


def link(row):
    return EvidenceLink(
        row.repository_full_name, row.repository_url, row.file_path, row.evidence_url
    )


def run(requirements, evidence):
    return calculate_fit(
        requirements, evidence, reference_time=NOW, thresholds=THRESHOLDS
    )


def only(skill, evidence, requirement_type=REQ):
    return run([FitRequirementInput(skill, requirement_type)], evidence).requirements[0]


def day(n):
    return NOW - timedelta(days=n)


# ------------------------------------------------ summary fields (§8.2)


def test_declared_requirement_has_empty_evidence_summary():
    # spec 004 §7.1; CA-F3-02-02
    fit = only(FASTAPI, [dec(FASTAPI)])
    assert fit.repository_count == 0
    assert fit.latest_activity_at is None
    assert fit.evidence_count == 0
    assert fit.evidence == ()


def test_requirement_without_rows_has_empty_evidence_summary():
    # spec 004 §7.1
    fit = only(FASTAPI, [])
    assert (fit.repository_count, fit.latest_activity_at, fit.evidence_count) == (
        0,
        None,
        0,
    )
    assert fit.evidence == ()


def test_declared_row_next_to_detected_rows_is_not_counted_or_listed():
    # spec 004 §8.2: only detected rows are evidence
    rows = [dec(FASTAPI), det(FASTAPI, "ana/one"), det(FASTAPI, "ana/two")]
    fit = only(FASTAPI, rows)
    assert fit.evidence_count == 2
    assert all(isinstance(e, EvidenceLink) for e in fit.evidence)
    assert len(fit.evidence) == 2


def test_two_files_of_the_same_repository_count_one_repository():
    # spec 004 §8.2; CA-F3-02-02
    rows = [det(FASTAPI, "ana/api", path="a.toml"), det(FASTAPI, "ana/api", path="b")]
    fit = only(FASTAPI, rows)
    assert fit.repository_count == 1
    assert fit.evidence_count == 2


def test_repository_count_is_case_insensitive():
    # spec 004 §8.2: Owner/Repo and owner/repo are one repository
    rows = [det(FASTAPI, "Ana/API", path="a"), det(FASTAPI, "ana/api", path="b")]
    fit = only(FASTAPI, rows)
    assert fit.repository_count == 1
    assert fit.evidence_count == 2


def test_repository_count_counts_distinct_repositories():
    # spec 004 §8.2
    rows = [
        det(FASTAPI, "ana/one"),
        det(FASTAPI, "ana/two"),
        det(FASTAPI, "ana/one", path="x"),
    ]
    fit = only(FASTAPI, rows)
    assert (fit.repository_count, fit.evidence_count) == (2, 3)


def test_latest_activity_is_the_max_of_detected_rows():
    # spec 004 §8.2
    rows = [det(FASTAPI, "ana/one", day(90)), det(FASTAPI, "ana/two", day(10))]
    assert only(FASTAPI, rows).latest_activity_at == day(10)


def test_latest_activity_ignores_null_dates():
    # spec 004 §8.2: NULL never wins over a real date
    rows = [det(FASTAPI, "ana/one", None), det(FASTAPI, "ana/two", day(400))]
    assert only(FASTAPI, rows).latest_activity_at == day(400)


def test_latest_activity_is_none_when_all_detected_dates_are_null():
    # spec 004 §8.2
    rows = [det(FASTAPI, "ana/one", None), det(FASTAPI, "ana/two", None)]
    fit = only(FASTAPI, rows)
    assert fit.latest_activity_at is None
    assert fit.evidence_count == 2


def test_evidence_links_carry_the_four_row_fields():
    # spec 004 §8.2
    row = det(FASTAPI, "ana/one", path="src/main.py")
    fit = only(FASTAPI, [row])
    assert isinstance(fit.evidence, tuple)
    assert fit.evidence == (
        EvidenceLink(
            "ana/one",
            "https://github.com/ana/one",
            "src/main.py",
            "https://github.com/ana/one/blob/main/src/main.py",
        ),
    )


def test_evidence_is_not_capped_in_the_service():
    # orchestrator decision: the cap of 5 is applied in the API schema
    rows = [det(FASTAPI, f"ana/r{i}", day(i)) for i in range(8)]
    fit = only(FASTAPI, rows)
    assert len(fit.evidence) == 8
    assert fit.evidence_count == 8


def test_evidence_of_other_skills_does_not_leak_into_the_summary():
    # spec 004 §7.1, plan P-03
    rows = [det(FASTAPI, "ana/one"), det(POSTGRES, "ana/two"), det(AWS, "ana/three")]
    fit = only(FASTAPI, rows)
    assert (fit.repository_count, fit.evidence_count) == (1, 1)
    assert fit.evidence == (link(rows[0]),)


# ------------------------------------------------- requirement order


def test_requirements_are_ordered_required_first_then_by_slug():
    # spec 004 §7.1 "Orden determinista"; CA-F3-01-02
    requirements = [
        FitRequirementInput(POSTGRES, PREF),
        FitRequirementInput(DOCKER, REQ),
        FitRequirementInput(AWS, PREF),
        FitRequirementInput(FASTAPI, REQ),
    ]
    result = run(requirements, [])
    assert [(r.requirement_type, r.skill.slug) for r in result.requirements] == [
        (REQ, "docker"),
        (REQ, "fastapi"),
        (PREF, "aws"),
        (PREF, "postgresql"),
    ]


# --------------------------------------------------- evidence order


def test_evidence_is_ordered_by_last_activity_desc_nulls_last():
    # spec 004 §7.1; CA-F3-02-02
    rows = [
        det(FASTAPI, "ana/c", None),
        det(FASTAPI, "ana/a", day(100)),
        det(FASTAPI, "ana/b", day(5)),
    ]
    fit = only(FASTAPI, rows)
    assert [e.repository_full_name for e in fit.evidence] == ["ana/b", "ana/a", "ana/c"]


def test_evidence_ties_on_date_break_by_repository_name_ascending():
    # spec 004 §7.1
    rows = [det(FASTAPI, n, day(5)) for n in ("ana/c", "ana/a", "ana/b")]
    fit = only(FASTAPI, rows)
    assert [e.repository_full_name for e in fit.evidence] == ["ana/a", "ana/b", "ana/c"]


def test_evidence_ties_on_repository_break_by_file_path_nulls_first():
    # spec 004 §7.1: file_path NULLs first, then ascending
    rows = [
        det(FASTAPI, "ana/a", day(5), "z.toml"),
        det(FASTAPI, "ana/a", day(5), "a.toml"),
        det(FASTAPI, "ana/a", day(5), None, evidence_url="https://x/none"),
    ]
    fit = only(FASTAPI, rows)
    assert [e.file_path for e in fit.evidence] == [None, "a.toml", "z.toml"]


def test_evidence_ties_on_file_path_break_by_repository_url():
    # orchestrator decision: repository_url replaces the missing id
    rows = [
        det(FASTAPI, "ana/a", day(5), "f", repo_url="https://github.com/ana/a-2"),
        det(FASTAPI, "ana/a", day(5), "f", repo_url="https://github.com/ana/a-1"),
    ]
    fit = only(FASTAPI, rows)
    assert [e.repository_url for e in fit.evidence] == [
        "https://github.com/ana/a-1",
        "https://github.com/ana/a-2",
    ]


def test_evidence_last_tie_breaker_is_evidence_url():
    # orchestrator decision: evidence_url is the final key
    rows = [
        det(FASTAPI, "ana/a", day(5), "f", evidence_url="https://x/2"),
        det(FASTAPI, "ana/a", day(5), "f", evidence_url="https://x/1"),
    ]
    fit = only(FASTAPI, rows)
    assert [e.evidence_url for e in fit.evidence] == ["https://x/1", "https://x/2"]


def test_evidence_date_outranks_repository_name():
    # spec 004 §7.1: date is the first key
    rows = [det(FASTAPI, "ana/a", day(50)), det(FASTAPI, "ana/z", day(1))]
    fit = only(FASTAPI, rows)
    assert [e.repository_full_name for e in fit.evidence] == ["ana/z", "ana/a"]


# ------------------------------------------------------- determinism


def messy_evidence():
    rows = []
    for skill in (FASTAPI, POSTGRES, DOCKER):
        for repo in ("ana/a", "ana/b", "Ana/A", "ana/c"):
            for path in ("a.toml", "b.toml", None):
                for when in (day(3), day(3), None, day(40)):
                    rows.append(
                        det(
                            skill,
                            repo,
                            when,
                            path,
                            evidence_url=f"https://x/{skill.slug}/{repo}/{path}/{when}",
                        )
                    )
        rows.append(dec(skill))
    return rows


REQUIREMENTS = [
    FitRequirementInput(FASTAPI, REQ),
    FitRequirementInput(POSTGRES, PREF),
    FitRequirementInput(DOCKER, REQ),
    FitRequirementInput(AWS, PREF),
]


@pytest.mark.parametrize("seed", [0, 1, 7, 42, 2025])
def test_fit_result_is_identical_when_inputs_are_shuffled(seed):
    # CA-F3-01-02: ties on date and repository name included
    expected = run(REQUIREMENTS, messy_evidence())
    rng = random.Random(seed)
    evidence = messy_evidence()
    requirements = list(REQUIREMENTS)
    rng.shuffle(evidence)
    rng.shuffle(requirements)
    assert run(requirements, evidence) == expected


def test_shuffled_evidence_with_tied_keys_gives_the_same_link_order():
    # CA-F3-01-02: identical date and repository, different files
    rows = [det(FASTAPI, "ana/a", day(5), f"f{i}.py") for i in range(10)]
    expected = only(FASTAPI, rows).evidence
    for seed in range(5):
        shuffled = list(rows)
        random.Random(seed).shuffle(shuffled)
        assert only(FASTAPI, shuffled).evidence == expected


# ------------------------------------------------------- performance


def test_fit_with_20_requirements_and_300_rows_runs_under_100_ms():
    # CA-F3-01-08 (T-BE-01.04): best of 5 runs
    skills = [ProfileSkill(f"s{i:02d}", f"S{i}", SkillCategory.TOOL) for i in range(20)]
    requirements = [
        FitRequirementInput(s, REQ if i % 2 == 0 else PREF)
        for i, s in enumerate(skills)
    ]
    evidence = []
    for n in range(300):
        skill = skills[n % 20]
        if n % 10 == 9:
            evidence.append(dec(skill))
        else:
            evidence.append(
                det(skill, f"ana/repo{n % 10}", day(n % 400), f"dir/file{n}.txt")
            )
    best = float("inf")
    for _ in range(5):
        start = time.perf_counter()
        result = run(requirements, evidence)
        best = min(best, time.perf_counter() - start)
    assert len(result.requirements) == 20
    assert best < 0.1
