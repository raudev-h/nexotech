"""Pure logic of the feedback draft (spec 005 §5, §6.1, RF-F6-02, RF-F6-03).

No database, network, LLM or environment (RNF-BE-20, RF-F6-T.2): it receives
the F3 explanation of each requirement and the skill catalog resources, and
returns data. The session-bound orchestration lives in ``feedback_drafts``.
"""

import json
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from enum import StrEnum

from pydantic_core import PydanticCustomError

from app.core.ports import FeedbackPromptInput, PromptRequirement
from app.models.enums import (
    AnalysisStatus,
    MatchExplanation,
    PreferredLanguage,
    RejectionReason,
    RequirementType,
)
from app.schemas.common import name_sort_key, reject_html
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
    # With the template prose and at most 20 requirements (spec 001) the second
    # step always fits. LLM prose that does not fit is discarded by the caller
    # before getting here (plan P-09), and it still checks the length.
    return RenderedFeedback(text=text, learning_path_shortened=True)


# ---- LLM input and output (plan P-04 to P-07) ----


def build_prompt_input(
    requirements: Iterable[RequirementFit],
    parts: FeedbackParts,
    language: PreferredLanguage,
    job_title: str,
    seniority_level: str,
) -> FeedbackPromptInput:
    """The whitelist of spec 005 §6.1. There is no parameter for candidate data
    nor the internal note, so they cannot reach the LLM (RF-F6-02.8, .9)."""
    return FeedbackPromptInput(
        language=language.value,
        job_title=job_title,
        seniority_level=seniority_level,
        requirements=tuple(
            PromptRequirement(
                skill_name=item.skill.name,
                requirement_type=item.requirement_type.value,
                status=item.status.value,
                repository_count=item.repository_count,
                last_activity_at=(
                    item.latest_activity_at.date() if item.latest_activity_at else None
                ),
            )
            for item in sorted(requirements, key=_order_key)
        ),
        rejection_reasons=tuple(reason.value for reason in parts.reasons),
        generated_without_analysis=parts.generated_without_analysis,
    )


@dataclass(frozen=True)
class CatalogTerm:
    """A catalog skill as the foreign-skill check needs it (plan P-07)."""

    name: str
    aliases: tuple[str, ...]


class ProseRejection(StrEnum):
    """Why the LLM prose was discarded. Only goes to the log (RF-F6-02.17)."""

    INVALID_JSON = "invalid_json"
    MISSING_PART = "missing_part"
    UNSAFE_TEXT = "unsafe_text"
    CONTAINS_URL = "contains_url"
    FOREIGN_SKILL = "foreign_skill"
    TOO_LONG = "too_long"


_PROSE_KEYS = ("thanks", "strengths_intro", "gaps_intro", "learning_path_intro")
# No ``\s*`` around the group: with a long run of spaces it backtracks for
# minutes; ``json.loads`` already ignores the surrounding whitespace.
_FENCE = re.compile(r"^```(?:json)?(.*)```$", re.DOTALL)
# Any "://" (a scheme, also glued to a word: "_https://"), "www." or a word
# ending in a common top-level domain. "Node.js" and "p. ej." are not URLs. The lookbehind makes
# the domain branch start only at the beginning of a word, so a long chain of
# hyphens does not backtrack.
_URL = re.compile(
    r"://|www\."
    r"|(?<![\w-])[\w-]+\.(?:com|org|net|io|dev|app|es|edu|co|ai|cu|mx|gov|ly)\b",
    re.IGNORECASE,
)
# Lone surrogates (``json.loads`` accepts "\\ud800") cannot be encoded.
_SURROGATE = re.compile("[\ud800-\udfff]")


def _parse_prose(raw: str) -> FeedbackProse | ProseRejection:
    text = raw.strip()
    # Not every model honours ``response_format``: accept a fenced block (P-16).
    fenced = _FENCE.match(text)
    if fenced:
        text = fenced.group(1)
    try:
        data = json.loads(text)
    except (ValueError, RecursionError):
        # RecursionError: deeply nested JSON ("[[[[..."), not a ValueError.
        return ProseRejection.INVALID_JSON
    if not isinstance(data, dict):
        return ProseRejection.INVALID_JSON
    values = [data.get(key) for key in _PROSE_KEYS]
    if not all(isinstance(value, str) and value.strip() for value in values):
        return ProseRejection.MISSING_PART
    return FeedbackProse(*(value.strip() for value in values))


def _is_unsafe(text: str) -> bool:
    """Text the draft could not keep: Postgres rejects NUL, a lone surrogate
    cannot be encoded and the editor rejects HTML (RF-F6-04.2, R-24), so the
    recruiter could not publish the draft unchanged."""
    if "\x00" in text or _SURROGATE.search(text):
        return True
    try:
        reject_html(text)
    except PydanticCustomError:
        return True
    return False


def _foreign_skill_pattern(
    prompt_input: FeedbackPromptInput, catalog: Sequence[CatalogTerm]
) -> re.Pattern[str] | None:
    """One pattern with the terms of the catalog skills that are not in the LLM
    input (plan P-07), or ``None`` if there are none.

    A term is the catalog name, with its exact spelling, plus the aliases that
    contain a non-letter character (``c#``, ``k8s``, ``boto3``, ``go.mod``).
    Letter-only aliases (``next``, ``express``, ``shell``, ``motor``) and other
    spellings of the names (``go``, ``git``, ``react``) are ordinary words: if
    they counted, normal prose would almost always fall back to the template.
    Known cost: an English sentence that starts with "Go", "React", "Express" or
    "Angular" is taken as a skill and the template is used.
    """
    allowed = {item.skill_name for item in prompt_input.requirements}
    terms: list[str] = []
    for skill in catalog:
        if skill.name in allowed:
            continue
        terms.append(skill.name)
        terms.extend(alias for alias in skill.aliases if not alias.isalpha())
    if not terms:
        return None
    # Longest first so "Node.js" wins over a shorter term inside it.
    alternatives = "|".join(
        re.escape(term) for term in sorted(terms, key=len, reverse=True)
    )
    # Whole word, case-sensitive: not inside another word ("Pythonista"), but a
    # hyphen after it still counts ("Django-based").
    return re.compile(rf"(?<![\w.#+-])(?:{alternatives})(?![\w#+])")


def validate_llm_prose(
    raw: str, prompt_input: FeedbackPromptInput, catalog: Sequence[CatalogTerm]
) -> FeedbackProse | ProseRejection:
    """Rules of RF-F6-02.16 (plan P-06). The first rule that fails wins.

    A reply longer than the whole draft can be is ``too_long`` before parsing,
    which also bounds the cost of the regular expressions. The length of the
    assembled draft is checked by the caller (T-BE-03.01, plan P-09).
    """
    if len(raw) > MAX_FEEDBACK_LENGTH:
        return ProseRejection.TOO_LONG
    prose = _parse_prose(raw)
    if isinstance(prose, ProseRejection):
        return prose
    parts = (
        prose.thanks,
        prose.strengths_intro,
        prose.gaps_intro,
        prose.learning_path_intro,
    )
    if any(_is_unsafe(part) for part in parts):
        return ProseRejection.UNSAFE_TEXT
    if any(_URL.search(part) for part in parts):
        return ProseRejection.CONTAINS_URL
    pattern = _foreign_skill_pattern(prompt_input, catalog)
    if pattern and any(pattern.search(part) for part in parts):
        return ProseRejection.FOREIGN_SKILL
    return prose
