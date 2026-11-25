"""Pure feedback parts and learning path (spec 005 §5, §6.1; plan 005 P-02, P-03, P-08, P-12).

Covers T-BE-01.02 (parts of the draft) and T-BE-01.03 (learning path). No database,
no network, no env (RNF-BE-20).
"""

from datetime import UTC, datetime
from itertools import combinations, permutations

import pytest

from app.models.enums import (
    AnalysisStatus,
    MatchExplanation,
    PreferredLanguage,
    RejectionReason,
    RequirementType,
    SkillCategory,
)
from app.services.feedback import (
    FeedbackParts,
    LearningPath,
    LearningPathItem,
    LearningResource,
    build_feedback_parts,
    build_learning_path,
)
from app.services.fit import RequirementFit
from app.services.verified_profile import ProfileSkill

MET = MatchExplanation.MET
PARTIAL = MatchExplanation.PARTIAL
DECLARED = MatchExplanation.DECLARED
NO_EVIDENCE = MatchExplanation.NO_EVIDENCE
REQ = RequirementType.REQUIRED
PREF = RequirementType.PREFERRED

ALL_REASONS = tuple(RejectionReason)


def fit(
    slug: str,
    name: str,
    status: MatchExplanation,
    requirement_type: RequirementType = REQ,
) -> RequirementFit:
    detected = status in (MET, PARTIAL)
    return RequirementFit(
        skill=ProfileSkill(slug=slug, name=name, category=SkillCategory.TOOL),
        requirement_type=requirement_type,
        status=status,
        repository_count=2 if detected else 0,
        latest_activity_at=datetime(2026, 1, 1, tzinfo=UTC) if detected else None,
        evidence_count=2 if detected else 0,
        evidence=(),
    )


def slugs(items) -> list[str]:
    return [item.skill.slug for item in items]


MIXED = [
    fit("pref-met", "Pref Met", MET, PREF),
    fit("req-nev", "Req NoEv", NO_EVIDENCE, REQ),
    fit("pref-decl", "Pref Declared", DECLARED, PREF),
    fit("req-part", "Req Partial", PARTIAL, REQ),
    fit("req-met", "Req Met", MET, REQ),
    fit("pref-nev", "Pref NoEv", NO_EVIDENCE, PREF),
    fit("req-decl", "Req Declared", DECLARED, REQ),
    fit("pref-part", "Pref Partial", PARTIAL, PREF),
]


# ---------------------------------------------------------------- parts


def test_parts_classify_requirements_by_status():
    # spec 005 CA-F6-02-04, §5 definitions
    parts = build_feedback_parts(MIXED, [], AnalysisStatus.COMPLETED)

    assert isinstance(parts, FeedbackParts)
    assert slugs(parts.strengths) == ["req-met", "pref-met"]
    assert slugs(parts.gaps) == ["req-nev", "req-part", "pref-nev", "pref-part"]
    assert slugs(parts.declared) == ["req-decl", "pref-decl"]
    assert parts.generated_without_analysis is False


def test_parts_required_holds_every_required_requirement():
    # spec 005 §5 "sin datos de F1"
    parts = build_feedback_parts(MIXED, [], AnalysisStatus.COMPLETED)

    assert slugs(parts.required) == ["req-decl", "req-met", "req-nev", "req-part"]
    assert all(r.requirement_type == REQ for r in parts.required)


def test_parts_only_contain_input_skills():
    # Sanity check only: the real guarantee (skills the opening does not require
    # never appear) is that the caller passes only its requirements (T-BE-03.02).
    subset = [fit("a", "A", MET), fit("b", "B", NO_EVIDENCE)]
    parts = build_feedback_parts(subset, [], AnalysisStatus.COMPLETED)

    every = {
        r.skill.slug
        for group in (parts.strengths, parts.gaps, parts.declared, parts.required)
        for r in group
    }
    assert every <= {"a", "b"}


def test_parts_order_is_independent_of_input_order():
    # spec 005 §5 order, CA-F6-02-04 (shuffled input)
    forward = build_feedback_parts(MIXED, [], AnalysisStatus.COMPLETED)
    backward = build_feedback_parts(list(reversed(MIXED)), [], AnalysisStatus.COMPLETED)

    assert forward == backward


def test_parts_order_by_name_not_by_slug_inside_each_group():
    # spec 005 §5: 001 API order is name, not slug
    reqs = [
        fit("bash", "Zeta Shell", MET),
        fit("csharp", "C#", MET),
        fit("fastapi", "Mango", MET),
        fit("postgresql", "Alpha SQL", MET),
    ]
    parts = build_feedback_parts(reqs, [], AnalysisStatus.COMPLETED)

    assert [r.skill.name for r in parts.strengths] == [
        "Alpha SQL",
        "C#",
        "Mango",
        "Zeta Shell",
    ]
    assert slugs(parts.strengths) != sorted(slugs(parts.strengths))


def test_parts_name_order_ignores_case():
    # spec 005 §5: name_sort_key lowercases
    reqs = [fit("zsh", "Zsh", MET), fit("apache", "apache", MET)]
    parts = build_feedback_parts(reqs, [], AnalysisStatus.COMPLETED)

    assert [r.skill.name for r in parts.strengths] == ["apache", "Zsh"]


def test_parts_required_before_preferred_even_when_name_sorts_later():
    # spec 005 §5
    reqs = [fit("a", "Aaa", MET, PREF), fit("z", "Zzz", MET, REQ)]
    parts = build_feedback_parts(reqs, [], AnalysisStatus.COMPLETED)

    assert slugs(parts.strengths) == ["z", "a"]


def test_parts_required_order_uses_name_not_slug():
    # spec 005 §5 (no-F1 path order)
    reqs = [fit("bash", "Zeta", DECLARED), fit("csharp", "Alpha", NO_EVIDENCE)]
    parts = build_feedback_parts(reqs, [], AnalysisStatus.COMPLETED)

    assert slugs(parts.required) == ["csharp", "bash"]


def test_parts_with_no_requirements_are_empty():
    parts = build_feedback_parts([], [], AnalysisStatus.COMPLETED)

    assert parts.strengths == parts.gaps == parts.declared == parts.required == ()
    assert parts.reasons == ()


def test_parts_accept_any_iterable_of_requirements():
    parts = build_feedback_parts((r for r in MIXED), [], AnalysisStatus.COMPLETED)

    assert len(parts.required) == 4


# -------------------------------------------------------------- reasons


def _reason_combinations():
    for size in range(1, len(ALL_REASONS) + 1):
        yield from combinations(ALL_REASONS, size)


@pytest.mark.parametrize("combo", list(_reason_combinations()), ids="+".join)
def test_parts_reasons_follow_enum_order_for_every_combination(combo):
    # spec 005 CA-F6-02-03 (all 15 non-empty combinations, any input order)
    for shuffled in permutations(combo):
        parts = build_feedback_parts(MIXED, shuffled, AnalysisStatus.COMPLETED)
        assert parts.reasons == combo


def test_parts_reasons_accept_plain_strings():
    # spec 005 CA-F6-02-03
    parts = build_feedback_parts(
        [], ["other", "missing_required_skills"], AnalysisStatus.COMPLETED
    )

    assert parts.reasons == (
        RejectionReason.MISSING_REQUIRED_SKILLS,
        RejectionReason.OTHER,
    )
    assert all(isinstance(r, RejectionReason) for r in parts.reasons)


def test_parts_reasons_are_deduplicated():
    parts = build_feedback_parts(
        [],
        [RejectionReason.OTHER, "other", RejectionReason.OTHER],
        AnalysisStatus.COMPLETED,
    )

    assert parts.reasons == (RejectionReason.OTHER,)


def test_parts_reasons_empty_input_gives_empty_tuple():
    assert build_feedback_parts([], [], AnalysisStatus.COMPLETED).reasons == ()


def test_parts_reasons_accept_a_generator():
    parts = build_feedback_parts(
        [], (r for r in ("other", "position_filled")), AnalysisStatus.COMPLETED
    )

    assert parts.reasons == (RejectionReason.POSITION_FILLED, RejectionReason.OTHER)


# ------------------------------------------------ analysis status flag


@pytest.mark.parametrize(
    "status",
    [AnalysisStatus.PENDING, AnalysisStatus.RUNNING, AnalysisStatus.FAILED],
)
def test_parts_without_analysis_flag_and_empty_strengths_and_gaps(status):
    # spec 005 CA-F6-02-14, RF-F6-02.18
    parts = build_feedback_parts(MIXED, [RejectionReason.OTHER], status)

    assert parts.generated_without_analysis is True
    assert parts.strengths == ()
    assert parts.gaps == ()
    assert slugs(parts.declared) == ["req-decl", "pref-decl"]
    assert slugs(parts.required) == ["req-decl", "req-met", "req-nev", "req-part"]
    assert parts.reasons == (RejectionReason.OTHER,)


@pytest.mark.parametrize(
    "status", [AnalysisStatus.NOT_APPLICABLE, AnalysisStatus.COMPLETED]
)
def test_parts_with_usable_status_are_not_flagged(status):
    # spec 005 CA-F6-02-14: not_applicable and completed are normal
    parts = build_feedback_parts(MIXED, [], status)

    assert parts.generated_without_analysis is False
    assert slugs(parts.strengths) == ["req-met", "pref-met"]
    assert len(parts.gaps) == 4


def test_parts_are_frozen():
    parts = build_feedback_parts(MIXED, [], AnalysisStatus.COMPLETED)

    with pytest.raises(AttributeError):
        parts.gaps = ()  # type: ignore[misc]


# ---------------------------------------------------------- learning path


def res(title: str, language: str = "es") -> dict[str, str]:
    return {
        "title": title,
        "url": f"https://learn.example/{title}",
        "language": language,
    }


CATALOG = {
    "req-nev": [res("nev-es-1"), res("nev-en-1", "en"), res("nev-es-2")],
    "req-part": [res("part-en", "en"), res("part-es")],
    "pref-nev": [res("pnev-es")],
    "pref-part": [res("ppart-en", "en")],
    "req-met": [res("met-es")],
    "req-decl": [res("decl-es")],
    "pref-decl": [res("pdecl-es")],
    "pref-met": [res("pmet-es")],
}


def path_for(parts, catalog=CATALOG, language=PreferredLanguage.ES) -> LearningPath:
    return build_learning_path(parts, catalog, language)


def all_urls(path: LearningPath) -> list[str]:
    return [r.url for item in path.items for r in item.resources]


def test_path_has_one_item_per_gap_in_parts_order():
    # spec 005 CA-F6-03-01, RF-F6-03.1
    parts = build_feedback_parts(MIXED, [], AnalysisStatus.COMPLETED)
    path = path_for(parts)

    assert isinstance(path, LearningPath)
    assert all(isinstance(i, LearningPathItem) for i in path.items)
    assert [i.skill_name for i in path.items] == [g.skill.name for g in parts.gaps]
    assert [i.requirement_type for i in path.items] == [
        g.requirement_type for g in parts.gaps
    ]
    assert path.role_resources is False


def test_path_gap_has_exactly_its_catalog_resources():
    # spec 005 CA-F6-03-01
    parts = build_feedback_parts(
        [fit("pref-nev", "Pref NoEv", NO_EVIDENCE, PREF)],
        [],
        AnalysisStatus.COMPLETED,
    )
    path = path_for(parts)

    assert path.items[0].resources == (
        LearningResource("pnev-es", res("pnev-es")["url"], "es"),
    )


def test_path_every_url_comes_from_the_catalog():
    # spec 005 CA-F6-03-01, RNF-F6 (links only from the catalog)
    parts = build_feedback_parts(MIXED, [], AnalysisStatus.COMPLETED)
    path = path_for(parts)
    catalog_urls = {r["url"] for rs in CATALOG.values() for r in rs}

    assert all_urls(path)
    assert set(all_urls(path)) <= catalog_urls


def test_path_never_links_resources_of_non_gap_skills():
    # spec 005 CA-F6-03-01
    parts = build_feedback_parts(MIXED, [], AnalysisStatus.COMPLETED)
    urls = set(all_urls(path_for(parts)))

    for slug in ("req-met", "pref-met", "req-decl", "pref-decl"):
        assert not urls & {r["url"] for r in CATALOG[slug]}


def test_path_candidate_language_first_keeps_catalog_order_inside_group():
    # spec 005 CA-F6-03-02
    parts = build_feedback_parts(
        [fit("req-nev", "Req NoEv", NO_EVIDENCE)], [], AnalysisStatus.COMPLETED
    )

    es = path_for(parts, language=PreferredLanguage.ES).items[0].resources
    en = path_for(parts, language=PreferredLanguage.EN).items[0].resources

    assert [r.title for r in es] == ["nev-es-1", "nev-es-2", "nev-en-1"]
    assert [r.title for r in en] == ["nev-en-1", "nev-es-1", "nev-es-2"]
    assert [r.language for r in es] == ["es", "es", "en"]


def test_path_other_language_only_is_still_included():
    # spec 005 CA-F6-03-02
    parts = build_feedback_parts(
        [fit("pref-part", "Pref Partial", PARTIAL, PREF)], [], AnalysisStatus.COMPLETED
    )
    path = path_for(parts, language=PreferredLanguage.ES)

    assert [r.title for r in path.items[0].resources] == ["ppart-en"]
    assert path.items[0].resources[0].language == "en"


def test_path_without_gaps_has_no_items():
    # spec 005 CA-F6-03-03, RF-F6-03.4
    parts = build_feedback_parts(
        [fit("req-met", "Req Met", MET), fit("pref-met", "Pref Met", MET, PREF)],
        [],
        AnalysisStatus.COMPLETED,
    )
    path = path_for(parts)

    assert path.items == ()
    assert path.role_resources is False


def test_path_declared_become_suggestions_by_name_without_links():
    # spec 005 CA-F6-03-03, RF-F6-02.5, RF-F6-03.4
    parts = build_feedback_parts(MIXED, [], AnalysisStatus.COMPLETED)
    path = path_for(parts)

    assert path.declared_suggestions == ("Req Declared", "Pref Declared")
    declared_urls = {r["url"] for s in ("req-decl", "pref-decl") for r in CATALOG[s]}
    assert not set(all_urls(path)) & declared_urls
    assert "https://" not in " ".join(path.declared_suggestions)


def test_path_declared_suggestions_follow_parts_order_by_name():
    # spec 005 §5
    parts = build_feedback_parts(
        [fit("a", "Zeta", DECLARED), fit("b", "Alpha", DECLARED)],
        [],
        AnalysisStatus.COMPLETED,
    )

    assert path_for(parts, catalog={}).declared_suggestions == ("Alpha", "Zeta")


def test_path_gap_without_catalog_entry_gives_item_with_empty_resources():
    # spec 005 defensive (catalog without entry)
    parts = build_feedback_parts(
        [fit("unknown", "Unknown", NO_EVIDENCE)], [], AnalysisStatus.COMPLETED
    )
    path = path_for(parts, catalog={})

    assert [i.skill_name for i in path.items] == ["Unknown"]
    assert path.items[0].resources == ()


def test_path_gap_with_empty_catalog_list_gives_empty_resources():
    parts = build_feedback_parts(
        [fit("x", "X", NO_EVIDENCE)], [], AnalysisStatus.COMPLETED
    )

    assert path_for(parts, catalog={"x": []}).items[0].resources == ()


@pytest.mark.parametrize(
    "status",
    [AnalysisStatus.PENDING, AnalysisStatus.RUNNING, AnalysisStatus.FAILED],
)
def test_path_without_analysis_uses_required_resources_of_the_role(status):
    # spec 005 CA-F6-02-14, RF-F6-02.19
    parts = build_feedback_parts(MIXED, [], status)
    path = path_for(parts)

    assert path.role_resources is True
    assert [i.skill_name for i in path.items] == [
        "Req Declared",
        "Req Met",
        "Req NoEv",
        "Req Partial",
    ]
    assert all(i.requirement_type == REQ for i in path.items)
    assert path.items[0].resources[0].title == "decl-es"
    # RF-F6-02.19: declared-only skills are still cited (the text says "declaradas")
    assert path.declared_suggestions == ("Req Declared", "Pref Declared")


def test_path_not_applicable_is_a_normal_path():
    # spec 005 CA-F6-02-14
    parts = build_feedback_parts(MIXED, [], AnalysisStatus.NOT_APPLICABLE)
    path = path_for(parts)

    assert path.role_resources is False
    assert len(path.items) == 4


def test_path_is_deterministic_for_same_input():
    parts = build_feedback_parts(MIXED, [], AnalysisStatus.COMPLETED)

    assert path_for(parts) == path_for(parts)


def test_path_does_not_mutate_the_catalog():
    parts = build_feedback_parts(MIXED, [], AnalysisStatus.COMPLETED)
    before = {k: [dict(r) for r in v] for k, v in CATALOG.items()}

    path_for(parts, language=PreferredLanguage.EN)

    assert CATALOG == before
