"""Template prose, assembly and shortening of the feedback draft.

Spec 005 §5, §6.1, RF-F6-02, RF-F6-03, RF-F6-T.4; plan 005 P-08, P-09, P-10, P-12.
Covers T-BE-01.04 and T-BE-01.05. Pure functions: no database, network or env.
Wording lives in ``TEXTS``; the tests reference its fields, never literal sentences.
"""

import inspect
import re
from dataclasses import replace
from datetime import UTC, datetime
from itertools import combinations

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
    MAX_FEEDBACK_LENGTH,
    FeedbackParts,
    FeedbackProse,
    LearningPath,
    LearningPathItem,
    LearningResource,
    RenderedFeedback,
    assemble_feedback,
    build_feedback_parts,
    build_learning_path,
    render_feedback,
    template_prose,
)
from app.services.feedback_texts import TEXTS
from app.services.fit import RequirementFit
from app.services.verified_profile import ProfileSkill

MET = MatchExplanation.MET
PARTIAL = MatchExplanation.PARTIAL
DECLARED = MatchExplanation.DECLARED
NO_EVIDENCE = MatchExplanation.NO_EVIDENCE
REQ = RequirementType.REQUIRED
PREF = RequirementType.PREFERRED
ES = PreferredLanguage.ES
EN = PreferredLanguage.EN
ES_TEXTS = TEXTS[ES]
EN_TEXTS = TEXTS[EN]
COMPLETED = AnalysisStatus.COMPLETED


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

CATALOG = {
    "req-nev": [
        {
            "title": "Req NoEv EN",
            "url": "https://c.example/req-nev/en",
            "language": "en",
        },
        {
            "title": "Req NoEv ES",
            "url": "https://c.example/req-nev/es",
            "language": "es",
        },
    ],
    "req-part": [
        {
            "title": "Req Partial ES",
            "url": "https://c.example/req-part/es",
            "language": "es",
        },
    ],
    "pref-nev": [
        {
            "title": "Pref NoEv ES",
            "url": "https://c.example/pref-nev/es",
            "language": "es",
        },
    ],
    "pref-part": [
        {
            "title": "Pref Partial ES",
            "url": "https://c.example/pref-part/es",
            "language": "es",
        },
    ],
    "req-met": [
        {
            "title": "Req Met ES",
            "url": "https://c.example/req-met/es",
            "language": "es",
        },
    ],
    "req-decl": [
        {
            "title": "Req Decl ES",
            "url": "https://c.example/req-decl/es",
            "language": "es",
        },
    ],
}

ALL_REASONS = tuple(RejectionReason)
REASON_COMBINATIONS = [
    combo for size in range(1, 5) for combo in combinations(ALL_REASONS, size)
]


def render_all(
    requirements=MIXED,
    reasons=(),
    status=COMPLETED,
    language=ES,
    catalog=CATALOG,
):
    texts = TEXTS[language]
    parts = build_feedback_parts(requirements, reasons, status)
    path = build_learning_path(parts, catalog, language)
    prose = template_prose(parts, texts)
    return parts, path, prose, texts


def assembled(**kwargs) -> str:
    language = kwargs.get("language", ES)
    parts, path, prose, texts = render_all(**kwargs)
    return assemble_feedback(parts, path, prose, texts, language)


def block(text: str, title: str) -> list[str]:
    """Lines of the block that starts at ``title`` (until the next blank line)."""
    lines = text.split("\n")
    start = lines.index(title)
    out = []
    for line in lines[start:]:
        if line == "" and out:
            break
        out.append(line)
    return out


def reason_text(texts, reason: RejectionReason) -> str:
    return getattr(texts, f"reason_{reason.value}")


# ---------------------------------------------------------------- order


@pytest.mark.parametrize("reasons", REASON_COMBINATIONS)
def test_five_titles_appear_in_order_for_every_reason_combination(reasons):
    # spec 005 CA-F6-02-03, §6.1
    text = assembled(reasons=reasons)
    lines = text.split("\n")
    titles = [
        ES_TEXTS.thanks_title,
        ES_TEXTS.strengths_title,
        ES_TEXTS.gaps_title,
        ES_TEXTS.reasons_title,
        ES_TEXTS.learning_path_title,
    ]
    positions = [lines.index(title) for title in titles]

    assert positions == sorted(positions)
    assert len(set(positions)) == 5
    assert lines[0] == ES_TEXTS.thanks_title


def test_reasons_block_lists_one_neutral_line_per_reason_in_enum_order():
    # spec 005 RF-F6-02.13, §6.1 part 4
    chosen = (RejectionReason.OTHER, RejectionReason.MISSING_REQUIRED_SKILLS)
    text = assembled(reasons=chosen)

    lines = block(text, ES_TEXTS.reasons_title)
    expected = [
        reason_text(ES_TEXTS, reason) for reason in ALL_REASONS if reason in chosen
    ]
    assert lines == [ES_TEXTS.reasons_title, *expected]


def test_blocks_are_separated_by_one_blank_line_without_trailing_newline():
    # spec 005 plan P-09 layout
    text = assembled(reasons=(RejectionReason.OTHER,))

    assert not text.endswith("\n")
    assert "\n\n\n" not in text
    assert len(text.split("\n\n")) == 5


def test_text_is_plain_without_markdown():
    # spec 005 plan P-09
    text = assembled(reasons=(RejectionReason.OTHER,))

    assert "**" not in text
    assert "#" not in text
    assert "```" not in text


# ------------------------------------------------- strengths and gaps


def test_strengths_lines_carry_label_and_keep_required_first_order():
    # spec 005 CA-F6-02-04, RF-F6-02.2, §5 order
    lines = block(assembled(), ES_TEXTS.strengths_title)

    assert lines[2:] == [
        f"- Req Met ({ES_TEXTS.required_label})",
        f"- Pref Met ({ES_TEXTS.preferred_label})",
    ]


def test_gaps_lines_carry_label_detail_and_keep_required_first_order():
    # spec 005 RF-F6-02.3, §5 order
    lines = block(assembled(), ES_TEXTS.gaps_title)
    partial = ES_TEXTS.partial_evidence.format(
        repository_count=2, last_activity="01/2026"
    )

    assert lines[2:] == [
        f"- Req NoEv ({ES_TEXTS.required_label}): {ES_TEXTS.no_evidence}",
        f"- Req Partial ({ES_TEXTS.required_label}): {partial}",
        f"- Pref NoEv ({ES_TEXTS.preferred_label}): {ES_TEXTS.no_evidence}",
        f"- Pref Partial ({ES_TEXTS.preferred_label}): {partial}",
    ]


def test_no_evidence_gap_never_says_the_candidate_does_not_know_the_skill():
    # spec 005 CA-F6-02-05, constitution IV
    text = assembled().lower()
    forbidden = [
        "no sabe",
        "no sabes",
        "no conoce",
        "no conoces",
        "desconoce",
        "does not know",
        "do not know",
        "doesn't know",
        "don't know",
        "lacks",
    ]

    assert ES_TEXTS.no_evidence in text
    assert not [phrase for phrase in forbidden if phrase in text]


def test_no_strengths_uses_the_fixed_phrase():
    # spec 005 RF-F6-02.6, CA-F6-02-06
    reqs = [fit("a", "A", NO_EVIDENCE), fit("b", "B", PARTIAL)]
    lines = block(assembled(requirements=reqs), ES_TEXTS.strengths_title)

    assert lines == [
        ES_TEXTS.strengths_title,
        ES_TEXTS.template_strengths_intro_none,
        ES_TEXTS.no_strengths,
    ]


def test_no_gaps_uses_the_fixed_phrase():
    # spec 005 RF-F6-02.7, CA-F6-02-06
    reqs = [fit("a", "A", MET), fit("b", "B", MET, PREF)]
    lines = block(assembled(requirements=reqs), ES_TEXTS.gaps_title)

    assert lines == [
        ES_TEXTS.gaps_title,
        ES_TEXTS.template_gaps_intro_none,
        ES_TEXTS.no_gaps,
    ]


def test_partial_gap_with_date_shows_month_and_year():
    # spec 005 RF-F6-02.3
    reqs = [
        replace(
            fit("a", "A", PARTIAL),
            repository_count=3,
            latest_activity_at=datetime(2025, 11, 30, tzinfo=UTC),
        )
    ]
    lines = block(assembled(requirements=reqs), ES_TEXTS.gaps_title)

    detail = ES_TEXTS.partial_evidence.format(
        repository_count=3, last_activity="11/2025"
    )
    assert lines[-1] == f"- A ({ES_TEXTS.required_label}): {detail}"


def test_partial_gap_without_date_omits_the_activity():
    # spec 005 RF-F6-02.3
    reqs = [
        replace(fit("a", "A", PARTIAL), repository_count=3, latest_activity_at=None)
    ]
    lines = block(assembled(requirements=reqs), ES_TEXTS.gaps_title)

    detail = ES_TEXTS.partial_evidence_no_date.format(repository_count=3)
    assert lines[-1] == f"- A ({ES_TEXTS.required_label}): {detail}"


def test_declared_only_skills_are_neither_strength_nor_gap_in_the_text():
    # spec 005 RF-F6-02.5
    text = assembled()

    assert "Req Declared" not in "\n".join(block(text, ES_TEXTS.strengths_title))
    assert "Req Declared" not in "\n".join(block(text, ES_TEXTS.gaps_title))


# --------------------------------------------------- without analysis


def test_without_analysis_says_not_analyzed_twice_and_cites_declared_in_path():
    # spec 005 RF-F6-02.19, CA-F6-02-14 (text part)
    text = assembled(status=AnalysisStatus.FAILED)

    assert text.count(ES_TEXTS.not_analyzed) == 2
    strengths = block(text, ES_TEXTS.strengths_title)
    assert strengths == [
        ES_TEXTS.strengths_title,
        ES_TEXTS.template_strengths_intro_none,
        ES_TEXTS.not_analyzed,
    ]
    # plan P-12: declared-only skills go at the end of the path, not as strengths
    path_lines = block(text, ES_TEXTS.learning_path_title)
    assert path_lines[-2:] == [
        f"- Req Declared ({ES_TEXTS.declared_label})",
        f"- Pref Declared ({ES_TEXTS.declared_label})",
    ]
    gaps = block(text, ES_TEXTS.gaps_title)
    assert gaps == [
        ES_TEXTS.gaps_title,
        ES_TEXTS.template_gaps_intro_none,
        ES_TEXTS.not_analyzed,
    ]


@pytest.mark.parametrize("status", [AnalysisStatus.PENDING, AnalysisStatus.RUNNING])
def test_without_analysis_also_applies_to_pending_and_running(status):
    # spec 005 §5
    text = assembled(status=status)

    assert text.count(ES_TEXTS.not_analyzed) == 2


def test_without_analysis_learning_path_is_role_resources_of_required_only():
    # spec 005 RF-F6-02.19, CA-F6-02-14
    text = assembled(status=AnalysisStatus.FAILED)
    lines = block(text, ES_TEXTS.learning_path_title)

    assert lines[1] == ES_TEXTS.template_without_analysis_intro
    assert lines[2] == ES_TEXTS.role_resources_intro
    skill_lines = [line for line in lines if line.startswith("- ")]
    assert skill_lines == [
        f"- Req Declared ({ES_TEXTS.required_label})",
        f"- Req Met ({ES_TEXTS.required_label})",
        f"- Req NoEv ({ES_TEXTS.required_label})",
        f"- Req Partial ({ES_TEXTS.required_label})",
        # declared-only skills cited at the end (plan P-12)
        f"- Req Declared ({ES_TEXTS.declared_label})",
        f"- Pref Declared ({ES_TEXTS.declared_label})",
    ]


def test_without_analysis_has_no_publish_evidence_suggestions():
    # spec 005 RF-F6-02.5, .19
    text = assembled(status=AnalysisStatus.FAILED)

    for name in ("Req Declared", "Pref Declared"):
        assert ES_TEXTS.publish_evidence_suggestion.format(skill=name) not in text


def test_with_analysis_has_no_role_resources_intro():
    # spec 005 RF-F6-02.19
    assert ES_TEXTS.role_resources_intro not in assembled()


# ------------------------------------------------------ learning path


def test_declared_suggestions_follow_the_items_without_links():
    # spec 005 RF-F6-02.5
    lines = block(assembled(), ES_TEXTS.learning_path_title)

    suggestions = [
        "- " + ES_TEXTS.publish_evidence_suggestion.format(skill=name)
        for name in ("Req Declared", "Pref Declared")
    ]
    assert lines[-2:] == suggestions
    assert all("http" not in line for line in suggestions)


def test_resource_line_format_and_candidate_language_first():
    # spec 005 RF-F6-03.3
    lines = block(assembled(), ES_TEXTS.learning_path_title)

    start = lines.index(f"- Req NoEv ({ES_TEXTS.required_label})")
    assert lines[start + 1] == "  · Req NoEv ES: https://c.example/req-nev/es"


def test_other_language_resource_is_marked_for_es_candidate():
    # spec 005 RF-F6-03.3, CA-F6-03-02 (text)
    lines = block(assembled(), ES_TEXTS.learning_path_title)

    mark = ES_TEXTS.resource_language_mark.format(language="EN")
    assert mark == " (EN)"
    assert f"  · Req NoEv EN{mark}: https://c.example/req-nev/en" in lines
    assert not [ln for ln in lines if "Req NoEv ES (" in ln]


def test_other_language_resource_is_marked_with_es_for_en_candidate():
    # spec 005 RF-F6-03.3
    text = assembled(language=EN)
    lines = block(text, EN_TEXTS.learning_path_title)

    mark = EN_TEXTS.resource_language_mark.format(language="ES")
    assert f"  · Req NoEv ES{mark}: https://c.example/req-nev/es" in lines
    assert "  · Req NoEv EN: https://c.example/req-nev/en" in lines


def test_no_gaps_learning_path_has_fixed_phrase_and_no_links():
    # spec 005 RF-F6-03.4, CA-F6-03-03
    reqs = [fit("a", "A", MET), fit("b", "B", MET, PREF)]
    lines = block(assembled(requirements=reqs), ES_TEXTS.learning_path_title)

    assert lines == [
        ES_TEXTS.learning_path_title,
        ES_TEXTS.template_learning_path_intro_none,
        ES_TEXTS.no_gaps_learning_path,
    ]


def test_every_url_in_the_text_comes_from_the_catalog():
    # spec 005 RF-F6-03.2, CA-F6-03-03
    catalog_urls = {item["url"] for items in CATALOG.values() for item in items}
    for status in (COMPLETED, AnalysisStatus.FAILED):
        text = assembled(status=status)
        found = set(re.findall(r"https?://\S+", text))

        assert found
        assert found <= catalog_urls


# ------------------------------------------------------------ language


def test_same_input_rendered_in_each_language_uses_that_languages_titles():
    # spec 005 RF-F6-02.12, CA-F6-02-02 (pure)
    es_text = assembled(language=ES)
    en_text = assembled(language=EN)
    es_lines = es_text.split("\n")
    en_lines = en_text.split("\n")

    for field in (
        "thanks_title",
        "strengths_title",
        "gaps_title",
        "reasons_title",
        "learning_path_title",
    ):
        assert getattr(ES_TEXTS, field) in es_lines
        assert getattr(EN_TEXTS, field) in en_lines
        assert getattr(ES_TEXTS, field) not in en_lines
        assert getattr(EN_TEXTS, field) not in es_lines
    assert EN_TEXTS.template_thanks in en_text
    assert ES_TEXTS.template_thanks not in en_text


# ------------------------------------------------------ template prose


def test_template_prose_with_strengths_and_gaps():
    # spec 005 plan P-10
    _, _, prose, texts = render_all()

    assert isinstance(prose, FeedbackProse)
    assert prose == FeedbackProse(
        thanks=texts.template_thanks,
        strengths_intro=texts.template_strengths_intro,
        gaps_intro=texts.template_gaps_intro,
        learning_path_intro=texts.template_learning_path_intro,
    )


def test_template_prose_without_strengths_or_gaps():
    # spec 005 plan P-10
    parts = build_feedback_parts([fit("a", "A", NO_EVIDENCE)], (), COMPLETED)
    prose = template_prose(parts, ES_TEXTS)
    assert prose.strengths_intro == ES_TEXTS.template_strengths_intro_none
    assert prose.gaps_intro == ES_TEXTS.template_gaps_intro
    assert prose.learning_path_intro == ES_TEXTS.template_learning_path_intro

    parts = build_feedback_parts([fit("a", "A", MET)], (), COMPLETED)
    prose = template_prose(parts, ES_TEXTS)
    assert prose.strengths_intro == ES_TEXTS.template_strengths_intro
    assert prose.gaps_intro == ES_TEXTS.template_gaps_intro_none
    assert prose.learning_path_intro == ES_TEXTS.template_learning_path_intro_none


def test_template_prose_without_analysis():
    # spec 005 plan P-10, RF-F6-02.19
    parts = build_feedback_parts(MIXED, (), AnalysisStatus.RUNNING)
    prose = template_prose(parts, EN_TEXTS)

    assert prose.thanks == EN_TEXTS.template_thanks
    assert prose.strengths_intro == EN_TEXTS.template_strengths_intro_none
    assert prose.gaps_intro == EN_TEXTS.template_gaps_intro_none
    assert prose.learning_path_intro == EN_TEXTS.template_without_analysis_intro


def test_template_prose_and_assembly_are_deterministic():
    # spec 005 RF-F6-T.4, CA-F6-T-04
    parts, path, prose, texts = render_all(reasons=(RejectionReason.OTHER,))

    assert template_prose(parts, texts) == template_prose(parts, texts)
    first = assemble_feedback(parts, path, prose, texts, ES)
    second = assemble_feedback(parts, path, prose, texts, ES)
    assert first == second
    assert render_feedback(parts, path, prose, texts, ES) == render_feedback(
        parts, path, prose, texts, ES
    )


# ------------------------------------------------------ internal note


@pytest.mark.parametrize(
    "function",
    [build_feedback_parts, template_prose, assemble_feedback, render_feedback],
)
def test_pure_functions_have_no_internal_note_parameter(function):
    # spec 005 RF-F6-02.8, CA-F6-02-07 (pure)
    names = inspect.signature(function).parameters

    assert not [name for name in names if "note" in name.lower()]


# ---------------------------------------------------------- shortening


def long_title(tag: str, size: int) -> str:
    return (tag + " ").ljust(size, "x")


def big_case(
    gaps_each: int, resources: int, title_size: int
) -> tuple[FeedbackParts, LearningPath, FeedbackProse]:
    """``gaps_each`` required and ``gaps_each`` preferred gaps, ES candidate.

    The Spanish resource is the last of each catalog list on purpose: the kept
    resource after shortening must still be the candidate's language one.
    """
    reqs = [
        fit(f"r{i:02d}", f"Req {i:02d}", NO_EVIDENCE, REQ) for i in range(gaps_each)
    ] + [fit(f"p{i:02d}", f"Pref {i:02d}", NO_EVIDENCE, PREF) for i in range(gaps_each)]
    catalog = {}
    for requirement in reqs:
        slug = requirement.skill.slug
        items = [
            {
                "title": long_title(f"{slug}-en-{n}", title_size),
                "url": f"https://c.example/{slug}/en/{n}",
                "language": "en",
            }
            for n in range(resources - 1)
        ]
        items.append(
            {
                "title": long_title(f"{slug}-es", title_size),
                "url": f"https://c.example/{slug}/es",
                "language": "es",
            }
        )
        catalog[slug] = items
    parts = build_feedback_parts(reqs, (RejectionReason.OTHER,), COMPLETED)
    path = build_learning_path(parts, catalog, ES)
    return parts, path, template_prose(parts, ES_TEXTS)


def resource_lines(text: str) -> list[str]:
    return [line for line in text.split("\n") if line.startswith("  · ")]


def test_render_small_feedback_is_not_shortened_and_keeps_full_path():
    # spec 005 RF-F6-03.5, CA-F6-03-04
    parts, path, prose, texts = render_all()

    rendered = render_feedback(parts, path, prose, texts, ES)

    assert isinstance(rendered, RenderedFeedback)
    assert rendered.learning_path_shortened is False
    assert rendered.text == assemble_feedback(parts, path, prose, texts, ES)
    # only the gaps' resources, all of them
    assert len(resource_lines(rendered.text)) == sum(
        len(item.resources) for item in path.items
    )
    assert len(resource_lines(rendered.text)) == 5


def test_render_step_one_keeps_one_resource_per_item_including_preferred():
    # spec 005 RF-F6-03.5, CA-F6-03-04, plan P-12 step 1
    parts, path, prose = big_case(gaps_each=3, resources=3, title_size=400)
    assert (
        len(assemble_feedback(parts, path, prose, ES_TEXTS, ES)) > MAX_FEEDBACK_LENGTH
    )

    rendered = render_feedback(parts, path, prose, ES_TEXTS, ES)

    assert rendered.learning_path_shortened is True
    assert len(rendered.text) <= MAX_FEEDBACK_LENGTH
    lines = resource_lines(rendered.text)
    assert len(lines) == 6
    for slug in ("r00", "r01", "r02", "p00", "p01", "p02"):
        assert f"https://c.example/{slug}/es" in rendered.text
        assert f"https://c.example/{slug}/en" not in rendered.text


def test_render_step_two_drops_preferred_resources_but_keeps_their_lines():
    # spec 005 RF-F6-03.5, CA-F6-03-04, plan P-12 step 2
    parts, path, prose = big_case(gaps_each=10, resources=3, title_size=450)
    full = assemble_feedback(parts, path, prose, ES_TEXTS, ES)
    assert len(full) > MAX_FEEDBACK_LENGTH

    rendered = render_feedback(parts, path, prose, ES_TEXTS, ES)

    assert rendered.learning_path_shortened is True
    assert len(rendered.text) <= MAX_FEEDBACK_LENGTH
    lines = rendered.text.split("\n")
    for i in range(10):
        assert f"- Pref {i:02d} ({ES_TEXTS.preferred_label})" in lines
        assert f"- Req {i:02d} ({ES_TEXTS.required_label})" in lines
        assert f"https://c.example/p{i:02d}/es" not in rendered.text
        assert f"https://c.example/r{i:02d}/es" in rendered.text
    assert len(resource_lines(rendered.text)) == 10


def test_render_shortening_leaves_the_other_parts_untouched():
    # spec 005 RF-F6-03.5, §6.1
    parts, path, prose = big_case(gaps_each=10, resources=3, title_size=450)

    text = render_feedback(parts, path, prose, ES_TEXTS, ES).text

    for title in (
        ES_TEXTS.thanks_title,
        ES_TEXTS.strengths_title,
        ES_TEXTS.gaps_title,
        ES_TEXTS.reasons_title,
        ES_TEXTS.learning_path_title,
    ):
        assert title in text.split("\n")
    assert reason_text(ES_TEXTS, RejectionReason.OTHER) in text


def single_gap_case(title_size: int, extra_title_size: int | None = None):
    parts = build_feedback_parts([fit("a", "A", NO_EVIDENCE)], (), COMPLETED)
    resources = [
        LearningResource(
            title=long_title("one", title_size), url="https://c/1", language="es"
        )
    ]
    if extra_title_size is not None:
        resources.append(
            LearningResource(
                title=long_title("two", extra_title_size),
                url="https://c/2",
                language="es",
            )
        )
    path = LearningPath(
        items=(LearningPathItem("A", REQ, tuple(resources)),),
        declared_suggestions=(),
        role_resources=False,
    )
    return parts, path, template_prose(parts, ES_TEXTS)


def test_text_of_exactly_the_limit_is_not_shortened():
    # spec 005 RF-F6-03.5 boundary (8000 characters)
    parts, path, prose = single_gap_case(title_size=0 + 10, extra_title_size=10)
    base = len(assemble_feedback(parts, path, prose, ES_TEXTS, ES))
    parts, path, prose = single_gap_case(
        title_size=10 + (MAX_FEEDBACK_LENGTH - base), extra_title_size=10
    )
    full = assemble_feedback(parts, path, prose, ES_TEXTS, ES)
    assert len(full) == MAX_FEEDBACK_LENGTH

    rendered = render_feedback(parts, path, prose, ES_TEXTS, ES)

    assert rendered.learning_path_shortened is False
    assert rendered.text == full
    assert len(resource_lines(rendered.text)) == 2


def test_text_one_over_the_limit_is_shortened():
    # spec 005 RF-F6-03.5 boundary (8001 characters)
    parts, path, prose = single_gap_case(title_size=10, extra_title_size=10)
    base = len(assemble_feedback(parts, path, prose, ES_TEXTS, ES))
    parts, path, prose = single_gap_case(
        title_size=10 + (MAX_FEEDBACK_LENGTH + 1 - base), extra_title_size=10
    )
    assert len(assemble_feedback(parts, path, prose, ES_TEXTS, ES)) == 8001

    rendered = render_feedback(parts, path, prose, ES_TEXTS, ES)

    assert rendered.learning_path_shortened is True
    assert len(rendered.text) <= MAX_FEEDBACK_LENGTH
    assert len(resource_lines(rendered.text)) == 1


def test_limit_counts_code_points_not_bytes():
    # spec 005 RF-F6-03.5: len() of the string, accents are one character
    parts, path, prose = single_gap_case(title_size=10, extra_title_size=10)
    base = len(assemble_feedback(parts, path, prose, ES_TEXTS, ES))
    size = 10 + (MAX_FEEDBACK_LENGTH - base)
    parts, path, prose = single_gap_case(title_size=size, extra_title_size=10)
    accented = replace(
        path.items[0].resources[0], title=long_title("one", size).replace("x", "é")
    )
    path = replace(
        path,
        items=(
            replace(path.items[0], resources=(accented, path.items[0].resources[1])),
        ),
    )
    text = assemble_feedback(parts, path, prose, ES_TEXTS, ES)
    assert len(text) == MAX_FEEDBACK_LENGTH
    assert len(text.encode()) > MAX_FEEDBACK_LENGTH

    assert (
        render_feedback(parts, path, prose, ES_TEXTS, ES).learning_path_shortened
        is False
    )


def test_max_feedback_length_is_8000():
    # spec 005 RF-F6-03.5
    assert MAX_FEEDBACK_LENGTH == 8000


@pytest.mark.parametrize("language", list(PreferredLanguage))
def test_fixed_phrases_in_both_languages(language):
    """CA-F6-02-02, -06, -14: none cases and the no-F1 case in es and en."""
    texts = TEXTS[language]
    empty = assembled(requirements=[], language=language)
    assert texts.no_strengths in empty
    assert texts.no_gaps in empty
    assert texts.no_gaps_learning_path in empty
    failed = assembled(status=AnalysisStatus.FAILED, language=language)
    assert failed.count(texts.not_analyzed) == 2
    assert texts.role_resources_intro in failed
