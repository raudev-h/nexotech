"""Pure logic of the feedback draft (spec 005 §5, §6.1, RF-F6-02, RF-F6-03).

No database, network, LLM or environment (RNF-BE-20, RF-F6-T.2): it receives
the F3 explanation of each requirement and the skill catalog resources, and
returns data. The session-bound orchestration lives in ``feedback_drafts``.
"""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace

from app.models.enums import (
    AnalysisStatus,
    MatchExplanation,
    PreferredLanguage,
    RejectionReason,
    RequirementType,
)
from app.schemas.common import name_sort_key
from app.services.feedback_texts import FeedbackTexts
from app.services.fit import RequirementFit

# Spec 005 §5: the analysis has not produced usable F1 data. ``not_applicable``
# (no accounts) is not here: its gaps are real (R-14).
_WITHOUT_ANALYSIS_STATUSES = frozenset(
    {AnalysisStatus.PENDING, AnalysisStatus.RUNNING, AnalysisStatus.FAILED}
)
_GAP_STATUSES = frozenset({MatchExplanation.PARTIAL, MatchExplanation.NO_EVIDENCE})


@dataclass(frozen=True)
class FeedbackParts:
    """Lists of the draft, built by the system (spec 005 §6.1, R-09)."""

    strengths: tuple[RequirementFit, ...]
    gaps: tuple[RequirementFit, ...]
    declared: tuple[RequirementFit, ...]
    # Every required requirement: the learning path without F1 data (RF-F6-02.19).
    required: tuple[RequirementFit, ...]
    reasons: tuple[RejectionReason, ...]
    generated_without_analysis: bool


@dataclass(frozen=True)
class LearningResource:
    title: str
    url: str
    language: str


@dataclass(frozen=True)
class LearningPathItem:
    skill_name: str
    requirement_type: RequirementType
    resources: tuple[LearningResource, ...]


@dataclass(frozen=True)
class LearningPath:
    # One item per gap or, without F1 data, per required requirement.
    items: tuple[LearningPathItem, ...]
    # Declared-only skills: suggest publishing evidence, no link (RF-F6-02.5).
    declared_suggestions: tuple[str, ...]
    # The items are resources of the role, not gaps of the candidate (RF-F6-02.19).
    role_resources: bool


def _order_key(requirement: RequirementFit) -> tuple[bool, str]:
    """Spec 005 §5: required first, then the 001 API order (skill name)."""
    return (
        requirement.requirement_type != RequirementType.REQUIRED,
        name_sort_key(requirement.skill),
    )


def build_feedback_parts(
    requirements: Iterable[RequirementFit],
    reasons: Iterable[RejectionReason | str],
    analysis_status: AnalysisStatus,
) -> FeedbackParts:
    """Maps the F3 states to the lists of the draft (spec 005 §5, D-12).

    ``met`` is a strength, ``partial`` and ``no_evidence`` are gaps and
    ``declared`` is neither (RF-F6-02.5). Without F1 data there are no
    strengths nor gaps: the draft says the code could not be analysed.
    """
    ordered = sorted(requirements, key=_order_key)
    without_analysis = analysis_status in _WITHOUT_ANALYSIS_STATUSES
    chosen = {RejectionReason(reason) for reason in reasons}

    strengths = tuple(item for item in ordered if item.status == MatchExplanation.MET)
    gaps = tuple(item for item in ordered if item.status in _GAP_STATUSES)
    if without_analysis:
        strengths = gaps = ()

    return FeedbackParts(
        strengths=strengths,
        gaps=gaps,
        declared=tuple(
            item for item in ordered if item.status == MatchExplanation.DECLARED
        ),
        required=tuple(
            item
            for item in ordered
            if item.requirement_type == RequirementType.REQUIRED
        ),
        # Enum declaration order (spec 005 §6.1, part 4).
        reasons=tuple(reason for reason in RejectionReason if reason in chosen),
        generated_without_analysis=without_analysis,
    )


def _resources(
    raw: Sequence[Mapping[str, str]], language: PreferredLanguage
) -> tuple[LearningResource, ...]:
    """Candidate's language first, then the other one, keeping the catalog
    order inside each group (RF-F6-03.3)."""
    resources = [
        LearningResource(
            title=item["title"], url=item["url"], language=item["language"]
        )
        for item in raw
    ]
    # ``sorted`` is stable, so the catalog order is kept inside each group.
    return tuple(sorted(resources, key=lambda item: item.language != language))


def build_learning_path(
    parts: FeedbackParts,
    resources_by_slug: Mapping[str, Sequence[Mapping[str, str]]],
    language: PreferredLanguage,
) -> LearningPath:
    """Learning path from the catalog only: no other link can appear
    (RF-F6-03.1, .2)."""
    source = parts.required if parts.generated_without_analysis else parts.gaps
    return LearningPath(
        items=tuple(
            LearningPathItem(
                skill_name=item.skill.name,
                requirement_type=item.requirement_type,
                resources=_resources(
                    resources_by_slug.get(item.skill.slug, ()), language
                ),
            )
            for item in source
        ),
        declared_suggestions=tuple(item.skill.name for item in parts.declared),
        role_resources=parts.generated_without_analysis,
    )


# ---- Text of the draft (plan P-08, P-09, P-10) ----

# Spec 005 RF-F6-04.2, RF-F6-03.5: counted in code points, like ``len`` and the
# frontend counter (D-FE-60).
MAX_FEEDBACK_LENGTH = 8000


@dataclass(frozen=True)
class FeedbackProse:
    """The only parts written by the LLM or the template (spec 005 §6.1)."""

    thanks: str
    strengths_intro: str
    gaps_intro: str
    learning_path_intro: str


@dataclass(frozen=True)
class RenderedFeedback:
    text: str
    learning_path_shortened: bool


def template_prose(parts: FeedbackParts, texts: FeedbackTexts) -> FeedbackProse:
    """``TemplateProvider`` (plan P-10): deterministic, no randomness nor date
    (RF-F6-T.4)."""
    if parts.generated_without_analysis:
        learning_path_intro = texts.template_without_analysis_intro
    elif parts.gaps:
        learning_path_intro = texts.template_learning_path_intro
    else:
        learning_path_intro = texts.template_learning_path_intro_none
    return FeedbackProse(
        thanks=texts.template_thanks,
        strengths_intro=(
            texts.template_strengths_intro
            if parts.strengths
            else texts.template_strengths_intro_none
        ),
        gaps_intro=(
            texts.template_gaps_intro if parts.gaps else texts.template_gaps_intro_none
        ),
        learning_path_intro=learning_path_intro,
    )


def _label(requirement_type: RequirementType, texts: FeedbackTexts) -> str:
    if requirement_type == RequirementType.REQUIRED:
        return texts.required_label
    return texts.preferred_label


def _gap_detail(gap: RequirementFit, texts: FeedbackTexts) -> str:
    # RF-F6-02.6: "sin evidencia", never that the candidate lacks the skill.
    if gap.status == MatchExplanation.NO_EVIDENCE:
        return texts.no_evidence
    if gap.latest_activity_at is None:
        return texts.partial_evidence_no_date.format(
            repository_count=gap.repository_count
        )
    # Month and year as numbers: no month names to translate (plan P-08).
    return texts.partial_evidence.format(
        repository_count=gap.repository_count,
        last_activity=gap.latest_activity_at.strftime("%m/%Y"),
    )


def _strengths_lines(parts: FeedbackParts, texts: FeedbackTexts) -> list[str]:
    if parts.generated_without_analysis:
        return [texts.not_analyzed]
    if not parts.strengths:
        return [texts.no_strengths]
    return [
        f"- {item.skill.name} ({_label(item.requirement_type, texts)})"
        for item in parts.strengths
    ]


def _gaps_lines(parts: FeedbackParts, texts: FeedbackTexts) -> list[str]:
    if parts.generated_without_analysis:
        return [texts.not_analyzed]
    if not parts.gaps:
        return [texts.no_gaps]
    return [
        f"- {gap.skill.name} ({_label(gap.requirement_type, texts)}):"
        f" {_gap_detail(gap, texts)}"
        for gap in parts.gaps
    ]


def _learning_path_lines(
    path: LearningPath, texts: FeedbackTexts, language: PreferredLanguage
) -> list[str]:
    lines = [texts.role_resources_intro] if path.role_resources else []
    for item in path.items:
        lines.append(f"- {item.skill_name} ({_label(item.requirement_type, texts)})")
        for resource in item.resources:
            # RF-F6-03.3: resources in the other language are marked.
            mark = (
                ""
                if resource.language == language
                else texts.resource_language_mark.format(
                    language=resource.language.upper()
                )
            )
            lines.append(f"  · {resource.title}{mark}: {resource.url}")
    if path.role_resources:
        # RF-F6-02.19, plan P-12: without F1 data the declared-only skills are
        # only cited as declared; we cannot claim no public code shows them.
        lines.extend(
            f"- {name} ({texts.declared_label})" for name in path.declared_suggestions
        )
    else:
        if not path.items:
            lines.append(texts.no_gaps_learning_path)
        lines.extend(
            "- " + texts.publish_evidence_suggestion.format(skill=name)
            for name in path.declared_suggestions
        )
    return lines


def assemble_feedback(
    parts: FeedbackParts,
    path: LearningPath,
    prose: FeedbackProse,
    texts: FeedbackTexts,
    language: PreferredLanguage,
) -> str:
    """The five parts in the order of spec 005 §6.1, as plain text (R-24)."""
    blocks = [
        [texts.thanks_title, prose.thanks],
        [texts.strengths_title, prose.strengths_intro, *_strengths_lines(parts, texts)],
        [texts.gaps_title, prose.gaps_intro, *_gaps_lines(parts, texts)],
        [
            texts.reasons_title,
            *(getattr(texts, f"reason_{reason.value}") for reason in parts.reasons),
        ],
        [
            texts.learning_path_title,
            prose.learning_path_intro,
            *_learning_path_lines(path, texts, language),
        ],
    ]
    return "\n\n".join("\n".join(block) for block in blocks)


def _one_resource_per_item(path: LearningPath) -> LearningPath:
    # The first resource is the one in the candidate's language, if any.
    return replace(
        path,
        items=tuple(replace(item, resources=item.resources[:1]) for item in path.items),
    )


def _no_preferred_resources(path: LearningPath) -> LearningPath:
    return replace(
        path,
        items=tuple(
            item
            if item.requirement_type == RequirementType.REQUIRED
            else replace(item, resources=())
            for item in path.items
        ),
    )


def render_feedback(
    parts: FeedbackParts,
    path: LearningPath,
    prose: FeedbackProse,
    texts: FeedbackTexts,
    language: PreferredLanguage,
) -> RenderedFeedback:
    """Assembles the draft and, if it does not fit, shortens the learning path
    in the two steps of RF-F6-03.5."""
    text = assemble_feedback(parts, path, prose, texts, language)
    if len(text) <= MAX_FEEDBACK_LENGTH:
        return RenderedFeedback(text=text, learning_path_shortened=False)
    path = _one_resource_per_item(path)
    text = assemble_feedback(parts, path, prose, texts, language)
    if len(text) > MAX_FEEDBACK_LENGTH:
        path = _no_preferred_resources(path)
        text = assemble_feedback(parts, path, prose, texts, language)
    # With at most 20 requirements (spec 001) the second step always fits; the
    # caller still checks the length before saving.
    return RenderedFeedback(text=text, learning_path_shortened=True)
