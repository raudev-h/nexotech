"""Bilingual fixed texts for feedback (T-BE-01.01, CA-F6-T-01).

Spec 005 §5, §6.1, RF-F6-02.5/.6/.7/.12/.13/.19, RF-F6-03.3/.4, RF-F6-T.1.
"""

import dataclasses
import string

import pytest

from app.models.enums import PreferredLanguage, RejectionReason
from app.services.feedback_texts import TEXTS, FeedbackTexts

REQUIRED_FIELDS = {
    "thanks_title",
    "strengths_title",
    "gaps_title",
    "reasons_title",
    "learning_path_title",
    "no_strengths",
    "no_gaps",
    "not_analyzed",
    "no_evidence",
    "partial_evidence",
    "partial_evidence_no_date",
    "required_label",
    "preferred_label",
    "publish_evidence_suggestion",
    "declared_label",
    "role_resources_intro",
    "no_gaps_learning_path",
    "resource_language_mark",
    "reason_missing_required_skills",
    "reason_seniority_mismatch",
    "reason_position_filled",
    "reason_other",
    "template_thanks",
    "template_strengths_intro",
    "template_strengths_intro_none",
    "template_gaps_intro",
    "template_gaps_intro_none",
    "template_learning_path_intro",
    "template_without_analysis_intro",
}

PLACEHOLDERS = {
    "partial_evidence": {"repository_count", "last_activity"},
    "partial_evidence_no_date": {"repository_count"},
    "publish_evidence_suggestion": {"skill"},
    "resource_language_mark": {"language"},
}

FORBIDDEN = [
    "no sabe",
    "no conoce",
    "no domina",
    "doesn't know",
    "does not know",
    "don't know",
    "lack",
    "don't have",
    "do not have",
    "no tiene la habilidad",
    "no tienes",
    "te falta",
    "careces",
    "unable to",
    "<",
    "http",
    "www.",
    "{name}",
    "{candidate",
    "{email}",
]

LANGS = list(PreferredLanguage)


def _fields():
    return [f.name for f in dataclasses.fields(FeedbackTexts)]


def _placeholders(text: str) -> set[str]:
    return {
        name for _, name, _, _ in string.Formatter().parse(text) if name is not None
    }


def test_texts_has_exactly_es_and_en():
    # T-BE-01.01 / CA-F6-T-01
    assert set(TEXTS) == {PreferredLanguage.ES, PreferredLanguage.EN}
    assert all(isinstance(v, FeedbackTexts) for v in TEXTS.values())


def test_feedback_texts_declares_required_fields():
    # T-BE-01.01
    assert set(_fields()) >= REQUIRED_FIELDS


@pytest.mark.parametrize("lang", LANGS)
def test_every_field_is_a_non_blank_string(lang):
    # CA-F6-T-01
    texts = TEXTS[lang]
    for name in _fields():
        value = getattr(texts, name)
        assert isinstance(value, str), name
        assert value.strip(), name


def test_placeholders_match_between_languages():
    # RF-F6-T.1: same placeholders in ES and EN
    for name in _fields():
        assert _placeholders(
            getattr(TEXTS[PreferredLanguage.ES], name)
        ) == _placeholders(getattr(TEXTS[PreferredLanguage.EN], name)), name


@pytest.mark.parametrize("lang", LANGS)
def test_placeholder_fields_have_exactly_the_expected_placeholders(lang):
    # T-BE-01.01
    texts = TEXTS[lang]
    for name in _fields():
        expected = PLACEHOLDERS.get(name, set())
        assert _placeholders(getattr(texts, name)) == expected, name


@pytest.mark.parametrize("lang", LANGS)
def test_one_reason_text_per_rejection_reason(lang):
    # RF-F6-02.12 / .13: a new RejectionReason must break this test
    names = set(_fields())
    for reason in RejectionReason:
        field = f"reason_{reason.value}"
        assert field in names, field
        assert getattr(TEXTS[lang], field).strip()
    assert {n for n in names if n.startswith("reason_")} == {
        f"reason_{r.value}" for r in RejectionReason
    }


@pytest.mark.parametrize("lang", LANGS)
def test_no_forbidden_phrasing_html_links_or_candidate_data(lang):
    # RF-F6-02.6 / constitution IV, RF-F6-03.2
    texts = TEXTS[lang]
    for name in _fields():
        value = getattr(texts, name).lower()
        for bad in FORBIDDEN:
            assert bad not in value, f"{name} contains {bad!r}"


def test_feedback_texts_is_frozen():
    # T-BE-01.01
    texts = TEXTS[PreferredLanguage.ES]
    with pytest.raises(dataclasses.FrozenInstanceError):
        texts.thanks_title = "x"  # type: ignore[misc]


@pytest.mark.parametrize("lang", LANGS)
def test_placeholder_fields_format_with_sample_values(lang):
    # RF-F6-02.7 / .19
    t = TEXTS[lang]
    out = t.partial_evidence.format(repository_count=97, last_activity="03/2026")
    assert "97" in out and "03/2026" in out
    assert "97" in t.partial_evidence_no_date.format(repository_count=97)
    assert "Python" in t.publish_evidence_suggestion.format(skill="Python")
    assert "XLANG" in t.resource_language_mark.format(language="XLANG")


def test_spec_quoted_phrases_are_kept():
    """RF-F6-02.6, .19: the spec quotes these phrases literally."""
    assert TEXTS[PreferredLanguage.ES].no_evidence == "sin evidencia"
    assert TEXTS[PreferredLanguage.EN].no_evidence == "no evidence"
    assert (
        "no se pudo analizar el código"
        in TEXTS[PreferredLanguage.ES].not_analyzed.lower()
    )
