"""Pure fit calculation (spec 004 §6, §7.1; plan 004 P-01, P-02, P-03, P-05). No database.

Assumption: ``app.services.fit`` imports ``evidence_level`` by name from
``app.services.verified_profile``, so the spy patches ``app.services.fit.evidence_level``.
"""

import dataclasses
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from app.models.enums import (
    EvidenceSource,
    MatchExplanation,
    RequirementType,
    SkillCategory,
)
from app.services import fit as fit_module
from app.services.fit import (
    EvidenceThresholds,
    FitRequirementInput,
    FitResult,
    calculate_fit,
)
from app.services.verified_profile import ProfileEvidence, ProfileSkill
from app.services.verified_profile import evidence_level as real_evidence_level

NOW = datetime(2025, 6, 15, 12, 0, tzinfo=UTC)
RECENT = NOW - timedelta(days=30)
OLD = NOW - timedelta(days=800)
THRESHOLDS = EvidenceThresholds(2, 12)

FASTAPI = ProfileSkill("fastapi", "FastAPI", SkillCategory.FRAMEWORK)
POSTGRES = ProfileSkill("postgresql", "PostgreSQL", SkillCategory.DATABASE)
DOCKER = ProfileSkill("docker", "Docker", SkillCategory.TOOL)
AWS = ProfileSkill("aws", "AWS", SkillCategory.CLOUD)

REQ = RequirementType.REQUIRED
PREF = RequirementType.PREFERRED
MET = MatchExplanation.MET
PARTIAL = MatchExplanation.PARTIAL
DECLARED = MatchExplanation.DECLARED
NONE = MatchExplanation.NO_EVIDENCE


def det(skill, repo="ana/api", when=RECENT, path="pyproject.toml"):
    return ProfileEvidence(
        skill=skill,
        source=EvidenceSource.DETECTED,
        repository_full_name=repo,
        repository_url=f"https://github.com/{repo}",
        file_path=path,
        evidence_url=f"https://github.com/{repo}/blob/main/{path}",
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


def strong(skill):
    return [det(skill, "ana/one"), det(skill, "ana/two")]


def weak(skill):
    return [det(skill, "ana/one")]


def run(requirements, evidence, thresholds=THRESHOLDS):
    return calculate_fit(
        requirements, evidence, reference_time=NOW, thresholds=thresholds
    )


def statuses(result):
    return {r.skill.slug: r.status for r in result.requirements}


DEMO = [
    FitRequirementInput(FASTAPI, REQ),
    FitRequirementInput(POSTGRES, REQ),
    FitRequirementInput(DOCKER, PREF),
]


# ---------------------------------------------------------------- shapes


def test_fit_types_are_frozen_dataclasses():
    # plan 004 P-01, P-02
    for instance in (
        EvidenceThresholds(2, 12),
        FitRequirementInput(FASTAPI, REQ),
        run(DEMO, []),
        run(DEMO, []).requirements[0],
    ):
        assert dataclasses.is_dataclass(instance)
        with pytest.raises(dataclasses.FrozenInstanceError):
            instance.__setattr__(dataclasses.fields(instance)[0].name, None)


def test_evidence_thresholds_holds_both_values():
    # plan 004 P-02
    thresholds = EvidenceThresholds(min_repositories=3, recent_months=6)
    assert (thresholds.min_repositories, thresholds.recent_months) == (3, 6)


def test_calculate_fit_returns_fit_result_with_one_requirement_fit_per_requirement():
    # spec 004 §7.1
    result = run(DEMO, strong(FASTAPI))
    assert isinstance(result, FitResult)
    assert {r.skill.slug for r in result.requirements} == {
        "fastapi",
        "postgresql",
        "docker",
    }
    assert len(result.requirements) == 3
    by_slug = {r.skill.slug: r for r in result.requirements}
    assert by_slug["docker"].requirement_type == PREF
    assert by_slug["fastapi"].requirement_type == REQ


# ---------------------------------------------------- T-BE-01.01 status


def test_requirement_with_strong_detected_evidence_is_met():
    # spec 004 §7.1; CA-F3-02-01
    assert statuses(run([FitRequirementInput(FASTAPI, REQ)], strong(FASTAPI))) == {
        "fastapi": MET
    }


def test_requirement_with_one_repository_is_partial():
    # CA-F3-02-01
    assert statuses(run([FitRequirementInput(FASTAPI, REQ)], weak(FASTAPI))) == {
        "fastapi": PARTIAL
    }


def test_requirement_with_only_old_activity_is_partial():
    # CA-F3-02-01: two repos but none recent -> weak -> partial
    rows = [det(FASTAPI, "ana/one", OLD), det(FASTAPI, "ana/two", OLD)]
    assert statuses(run([FitRequirementInput(FASTAPI, REQ)], rows)) == {
        "fastapi": PARTIAL
    }


def test_requirement_with_detected_rows_without_activity_date_is_partial():
    # CA-F3-02-01: last_activity_at NULL never counts as recent
    rows = [det(FASTAPI, "ana/one", None), det(FASTAPI, "ana/two", None)]
    assert statuses(run([FitRequirementInput(FASTAPI, REQ)], rows)) == {
        "fastapi": PARTIAL
    }


def test_requirement_with_only_declared_row_is_declared():
    # CA-F3-02-01
    assert statuses(run([FitRequirementInput(FASTAPI, REQ)], [dec(FASTAPI)])) == {
        "fastapi": DECLARED
    }


def test_requirement_without_any_row_is_no_evidence():
    # CA-F3-02-01
    assert statuses(run([FitRequirementInput(FASTAPI, REQ)], [])) == {"fastapi": NONE}


def test_declared_and_strong_detected_gives_met():
    # CA-F3-01-03
    rows = [dec(FASTAPI), *strong(FASTAPI)]
    assert statuses(run([FitRequirementInput(FASTAPI, REQ)], rows)) == {"fastapi": MET}


def test_declared_and_weak_detected_gives_partial_not_declared():
    # CA-F3-01-03: detected wins even when weak
    rows = [dec(FASTAPI), *weak(FASTAPI)]
    assert statuses(run([FitRequirementInput(FASTAPI, REQ)], rows)) == {
        "fastapi": PARTIAL
    }


def test_declared_row_listed_first_or_last_does_not_matter():
    # CA-F3-01-03
    for rows in ([dec(FASTAPI), *weak(FASTAPI)], [*weak(FASTAPI), dec(FASTAPI)]):
        assert statuses(run([FitRequirementInput(FASTAPI, REQ)], rows)) == {
            "fastapi": PARTIAL
        }


def test_evidence_of_skills_not_required_is_ignored():
    # CA-F3-01-04
    requirements = [FitRequirementInput(FASTAPI, REQ)]
    base = run(requirements, weak(FASTAPI))
    noisy = run(
        requirements,
        [*weak(FASTAPI), *strong(AWS), dec(DOCKER), *strong(POSTGRES)],
    )
    assert [r.skill.slug for r in noisy.requirements] == ["fastapi"]
    assert noisy.score == base.score
    assert noisy.covers_all_required_skills == base.covers_all_required_skills
    assert (noisy.required_covered, noisy.required_total) == (1, 1)
    assert (noisy.preferred_covered, noisy.preferred_total) == (0, 0)


def test_evidence_of_unrequested_skills_only_gives_zero():
    # CA-F3-01-04
    result = run([FitRequirementInput(FASTAPI, REQ)], [*strong(AWS), dec(DOCKER)])
    assert statuses(result) == {"fastapi": NONE}
    assert result.score == Decimal("0.00")


def test_grouping_is_by_slug_not_by_skill_object_identity():
    # plan 004 P-03: equal slug, different name object -> same skill
    twin = ProfileSkill("fastapi", "Fast API (other name)", SkillCategory.FRAMEWORK)
    rows = [det(FASTAPI, "ana/one"), det(twin, "ana/two")]
    assert statuses(run([FitRequirementInput(FASTAPI, REQ)], rows)) == {"fastapi": MET}


def test_rows_of_different_skills_are_not_mixed_in_one_level():
    # P-03: one repo each for two skills must not add up to strong
    rows = [det(FASTAPI, "ana/one"), det(POSTGRES, "ana/two")]
    result = run(
        [FitRequirementInput(FASTAPI, REQ), FitRequirementInput(POSTGRES, REQ)], rows
    )
    assert statuses(result) == {"fastapi": PARTIAL, "postgresql": PARTIAL}


def test_repositories_are_compared_case_insensitively_via_evidence_level():
    # spec 004 §6: Ana/API and ana/api are one repository -> weak
    rows = [det(FASTAPI, "Ana/API"), det(FASTAPI, "ana/api", path="Dockerfile")]
    assert statuses(run([FitRequirementInput(FASTAPI, REQ)], rows)) == {
        "fastapi": PARTIAL
    }


def test_thresholds_are_applied_as_given():
    # spec 004 §7.1: thresholds passed through to evidence_level
    rows = strong(FASTAPI)
    requirements = [FitRequirementInput(FASTAPI, REQ)]
    assert statuses(run(requirements, rows, EvidenceThresholds(2, 12))) == {
        "fastapi": MET
    }
    assert statuses(run(requirements, rows, EvidenceThresholds(3, 12))) == {
        "fastapi": PARTIAL
    }
    old = [
        det(FASTAPI, "ana/one", NOW - timedelta(days=200)),
        det(FASTAPI, "ana/two", OLD),
    ]
    assert statuses(run(requirements, old, EvidenceThresholds(2, 12))) == {
        "fastapi": MET
    }
    assert statuses(run(requirements, old, EvidenceThresholds(2, 3))) == {
        "fastapi": PARTIAL
    }


def test_reference_time_decides_recent_activity():
    # spec 004 §7.3: the clock is the argument, not the system time
    rows = [det(FASTAPI, "ana/one", RECENT), det(FASTAPI, "ana/two", OLD)]
    requirements = [FitRequirementInput(FASTAPI, REQ)]
    now = calculate_fit(requirements, rows, reference_time=NOW, thresholds=THRESHOLDS)
    later = calculate_fit(
        requirements,
        rows,
        reference_time=NOW + timedelta(days=400),
        thresholds=THRESHOLDS,
    )
    assert statuses(now) == {"fastapi": MET}
    assert statuses(later) == {"fastapi": PARTIAL}


# ------------------------------------------- evidence_level only on detected


@pytest.fixture
def level_calls(monkeypatch):
    calls = []

    def spy(evidences, now, min_repositories, recent_months):
        rows = list(evidences)
        assert rows, "evidence_level must never receive an empty list"
        assert all(e.source == EvidenceSource.DETECTED for e in rows)
        calls.append((rows, now, min_repositories, recent_months))
        return real_evidence_level(rows, now, min_repositories, recent_months)

    monkeypatch.setattr(fit_module, "evidence_level", spy)
    return calls


def test_evidence_level_is_not_called_for_declared_only_or_missing_requirements(
    level_calls,
):
    # plan 004 P-03; T-BE-01.01
    result = run(DEMO, [dec(FASTAPI), dec(POSTGRES)])
    assert statuses(result) == {
        "fastapi": DECLARED,
        "postgresql": DECLARED,
        "docker": NONE,
    }
    assert level_calls == []


def test_evidence_level_receives_only_detected_rows_of_that_skill(level_calls):
    # plan 004 P-03
    rows = [
        dec(FASTAPI),
        *strong(FASTAPI),
        *weak(POSTGRES),
        dec(POSTGRES),
        *strong(AWS),
    ]
    run(DEMO, rows)
    assert len(level_calls) == 2
    seen = {calls_rows[0].skill.slug: calls_rows for calls_rows, *_ in level_calls}
    assert len(seen["fastapi"]) == 2
    assert len(seen["postgresql"]) == 1
    assert "aws" not in seen


def test_evidence_level_receives_reference_time_and_thresholds_unchanged(level_calls):
    # spec 004 §7.1
    run([FitRequirementInput(FASTAPI, REQ)], strong(FASTAPI), EvidenceThresholds(4, 7))
    assert len(level_calls) == 1
    _, now, min_repositories, recent_months = level_calls[0]
    assert (now, min_repositories, recent_months) == (NOW, 4, 7)


# ------------------------------------------------- T-BE-01.02 score


def candidate_a():
    return [*strong(FASTAPI), *weak(POSTGRES), dec(DOCKER)]


def candidate_b():
    return [dec(FASTAPI), dec(POSTGRES), dec(DOCKER)]


def candidate_c():
    return [*strong(FASTAPI), *strong(DOCKER)]


@pytest.mark.parametrize(
    ("evidence", "score", "covers", "required_covered", "preferred_covered", "states"),
    [
        (candidate_a(), "67.86", True, 2, 0, (MET, PARTIAL, DECLARED)),
        (candidate_b(), "25.00", False, 0, 0, (DECLARED, DECLARED, DECLARED)),
        (candidate_c(), "57.14", False, 1, 1, (MET, NONE, MET)),
        ([], "0.00", False, 0, 0, (NONE, NONE, NONE)),
    ],
    ids=["A", "B", "C", "D"],
)
def test_demo_candidates_score_and_coverage(
    evidence, score, covers, required_covered, preferred_covered, states
):
    # CA-F3-01-01; spec 004 §7.1 table; Q-01
    result = run(DEMO, evidence)
    assert result.score == Decimal(score)
    assert isinstance(result.score, Decimal)
    assert result.score.as_tuple().exponent == -2
    assert result.covers_all_required_skills is covers
    assert (result.required_covered, result.required_total) == (required_covered, 2)
    assert (result.preferred_covered, result.preferred_total) == (preferred_covered, 1)
    assert statuses(result) == dict(
        zip(("fastapi", "postgresql", "docker"), states, strict=True)
    )


def test_score_does_not_depend_on_input_order():
    # CA-F3-01-01 (order of requirements and evidence irrelevant to the score)
    result = run(list(reversed(DEMO)), list(reversed(candidate_a())))
    assert result.score == Decimal("67.86")


def test_required_weighs_three_and_preferred_one():
    # spec 004 §7.1 weights: one met preferred + one no_evidence required = 1/4
    result = run(
        [FitRequirementInput(FASTAPI, REQ), FitRequirementInput(DOCKER, PREF)],
        strong(DOCKER),
    )
    assert result.score == Decimal("25.00")
    # and the other way round: 3/4
    result = run(
        [FitRequirementInput(FASTAPI, REQ), FitRequirementInput(DOCKER, PREF)],
        strong(FASTAPI),
    )
    assert result.score == Decimal("75.00")


def test_all_met_scores_one_hundred():
    # spec 004 §7.1: always between 0 and 100
    result = run(DEMO, [*strong(FASTAPI), *strong(POSTGRES), *strong(DOCKER)])
    assert result.score == Decimal("100.00")
    assert result.covers_all_required_skills is True


def test_declared_scores_but_does_not_cover():
    # Q-01
    result = run([FitRequirementInput(FASTAPI, REQ)], [dec(FASTAPI)])
    assert result.score == Decimal("25.00")
    assert result.required_covered == 0
    assert result.covers_all_required_skills is False


def test_partial_covers_a_requirement():
    # Q-01: met and partial cover
    result = run([FitRequirementInput(FASTAPI, REQ)], weak(FASTAPI))
    assert result.required_covered == 1
    assert result.covers_all_required_skills is True
    assert result.score == Decimal("50.00")


def test_covers_requires_all_required_not_only_some():
    # Q-01
    result = run(
        [FitRequirementInput(FASTAPI, REQ), FitRequirementInput(POSTGRES, REQ)],
        strong(FASTAPI),
    )
    assert (result.required_covered, result.required_total) == (1, 2)
    assert result.covers_all_required_skills is False


def test_preferred_coverage_does_not_make_up_for_required():
    # Q-01
    result = run(DEMO, strong(DOCKER))
    assert result.covers_all_required_skills is False
    assert (result.preferred_covered, result.preferred_total) == (1, 1)


def test_covers_is_true_when_required_are_covered_even_if_preferred_are_not():
    # Q-01: only required decide covers_all_required_skills
    result = run(DEMO, [*strong(FASTAPI), *weak(POSTGRES)])
    assert result.covers_all_required_skills is True
    assert result.preferred_covered == 0


def test_only_preferred_requirements_never_cover_all_required():
    # spec 004 §7.1: "y hay al menos uno" required
    result = run([FitRequirementInput(DOCKER, PREF)], strong(DOCKER))
    assert (result.required_covered, result.required_total) == (0, 0)
    assert (result.preferred_covered, result.preferred_total) == (1, 1)
    assert result.covers_all_required_skills is False
    assert result.score == Decimal("100.00")


def test_empty_requirements_return_zero_without_dividing_by_zero():
    # CA-F3-01-09
    result = run([], [])
    assert result.score == Decimal("0.00")
    assert isinstance(result.score, Decimal)
    assert result.score.as_tuple().exponent == -2
    assert (result.required_covered, result.required_total) == (0, 0)
    assert (result.preferred_covered, result.preferred_total) == (0, 0)
    assert result.covers_all_required_skills is False
    assert tuple(result.requirements) == ()


def test_empty_requirements_ignore_any_evidence():
    # CA-F3-01-09, CA-F3-01-04
    result = run([], [*strong(FASTAPI), dec(DOCKER)])
    assert result.score == Decimal("0.00")
    assert result.covers_all_required_skills is False
    assert tuple(result.requirements) == ()


def test_score_rounds_half_up_at_the_boundary():
    # CA-F3-01-01, plan 004 P-05: 8 preferred, one declared = 0.25/8*100 = 3.125 exactly
    skills = [ProfileSkill(f"s{i}", f"S{i}", SkillCategory.TOOL) for i in range(8)]
    result = run([FitRequirementInput(s, PREF) for s in skills], [dec(skills[0])])
    # ROUND_HALF_UP gives 3.13; banker's rounding (ROUND_HALF_EVEN) would give 3.12
    assert result.score == Decimal("3.13")


def test_score_rounds_half_up_at_the_boundary_with_a_partial_value():
    # 16 preferred, one partial = 0.5/16*100 = 3.125 -> 3.13 (not 3.12)
    skills = [ProfileSkill(f"s{i}", f"S{i}", SkillCategory.TOOL) for i in range(16)]
    result = run([FitRequirementInput(s, PREF) for s in skills], weak(skills[0]))
    assert result.score == Decimal("3.13")


def test_score_rounds_to_the_nearest_hundredth_off_the_half():
    # 1/7 * 100 = 14.2857... -> 14.29 (guards against truncation)
    result = run(
        [
            FitRequirementInput(FASTAPI, REQ),
            FitRequirementInput(POSTGRES, REQ),
            FitRequirementInput(DOCKER, PREF),
        ],
        strong(DOCKER),
    )
    assert result.score == Decimal("14.29")
    result = run(DEMO, strong(DOCKER) + strong(FASTAPI))
    assert result.score == Decimal("57.14")
