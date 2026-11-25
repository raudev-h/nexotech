"""LLM input whitelist and prose validation (spec 005 §6.1, RF-F6-02.9, .16, RNF-BE-08).

Covers T-BE-01.06 (whitelist of the LLM input, CA-F6-02-08) and T-BE-01.07
(validation of the LLM prose, CA-F6-02-13; plan P-04..P-07, P-16). Pure
functions: no database, network or env.
"""

import inspect
import json
from dataclasses import asdict, fields, is_dataclass
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from app.core.ports import FeedbackPromptInput, PromptRequirement
from app.models.enums import (
    AnalysisStatus,
    MatchExplanation,
    PreferredLanguage,
    RejectionReason,
    RequirementType,
    SkillCategory,
)
from app.services.feedback import (
    CatalogTerm,
    FeedbackProse,
    ProseRejection,
    build_feedback_parts,
    build_prompt_input,
    validate_llm_prose,
)
from app.services.fit import RequirementFit
from app.services.verified_profile import EvidenceLink, ProfileSkill

REQ = RequirementType.REQUIRED
PREF = RequirementType.PREFERRED

SENTINELS = [
    "Candidata Secreta Ruiz",
    "secreta@example.com",
    "gh-secret-user",
    "gh-secret-user/private-repo",
    "src/secret_dir/hidden_file.py",
    "https://github.com/gh-secret-user/private-repo/blob/main/src/secret_dir/hidden_file.py",
    "https://github.com/gh-secret-user/private-repo",
    "67.86",
    "descripcion confidencial de la vacante",
    "nota interna reservada",
]


def fit(
    name: str,
    status: MatchExplanation,
    requirement_type: RequirementType = REQ,
    latest: datetime | None = None,
) -> RequirementFit:
    detected = status in (MatchExplanation.MET, MatchExplanation.PARTIAL)
    evidence = (
        (
            EvidenceLink(
                repository_full_name="gh-secret-user/private-repo",
                repository_url="https://github.com/gh-secret-user/private-repo",
                file_path="src/secret_dir/hidden_file.py",
                evidence_url=(
                    "https://github.com/gh-secret-user/private-repo/blob/main/"
                    "src/secret_dir/hidden_file.py"
                ),
            ),
        )
        if detected
        else ()
    )
    return RequirementFit(
        skill=ProfileSkill(
            slug=name.lower().replace(" ", "-"),
            name=name,
            category=SkillCategory.LANGUAGE,
        ),
        requirement_type=requirement_type,
        status=status,
        repository_count=3 if detected else 0,
        latest_activity_at=latest,
        evidence_count=len(evidence),
        evidence=evidence,
    )


MIXED = [
    fit("zeta", MatchExplanation.NO_EVIDENCE, PREF),
    fit("Beta", MatchExplanation.MET, REQ, datetime(2026, 3, 4, 15, 30, tzinfo=UTC)),
    fit("alpha", MatchExplanation.DECLARED, PREF),
    fit(
        "Charlie",
        MatchExplanation.PARTIAL,
        REQ,
        datetime(2025, 12, 31, 23, 59, tzinfo=UTC),
    ),
    fit("alfa", MatchExplanation.MET, REQ, datetime(2026, 1, 2, 8, 0, tzinfo=UTC)),
]


def prompt_input(
    reasons=(),
    status=AnalysisStatus.COMPLETED,
    requirements=MIXED,
    language=PreferredLanguage.ES,
) -> FeedbackPromptInput:
    parts = build_feedback_parts(requirements, reasons, status)
    return build_prompt_input(
        requirements, parts, language, "Backend Developer", "junior"
    )


def simple_input(*names: str) -> FeedbackPromptInput:
    return FeedbackPromptInput(
        language="es",
        job_title="Backend Developer",
        seniority_level="junior",
        requirements=tuple(
            PromptRequirement(
                skill_name=name,
                requirement_type="required",
                status="met",
                repository_count=1,
                last_activity_at=None,
            )
            for name in names
        ),
        rejection_reasons=(),
        generated_without_analysis=False,
    )


# ---------------------------------------------------------------- whitelist


def _field_names(cls) -> set[str]:
    names: set[str] = set()
    for f in fields(cls):
        names.add(f.name)
    return names


def test_prompt_input_fields_are_exactly_the_whitelist():
    # spec 005 §6.1 "Lista blanca de la entrada del LLM", CA-F6-02-08, T-BE-01.06
    assert _field_names(FeedbackPromptInput) == {
        "language",
        "job_title",
        "seniority_level",
        "requirements",
        "rejection_reasons",
        "generated_without_analysis",
    }
    assert _field_names(PromptRequirement) == {
        "skill_name",
        "requirement_type",
        "status",
        "repository_count",
        "last_activity_at",
    }
    assert is_dataclass(PromptRequirement)


def test_build_prompt_input_does_not_leak_sensitive_values():
    # spec 005 CA-F6-02-08, RF-F6-02.9
    result = prompt_input(reasons=[RejectionReason.OTHER])
    dumped = json.dumps(asdict(result), default=str)
    for sentinel in SENTINELS:
        assert sentinel not in dumped
    assert "gh-secret" not in dumped
    assert "hidden_file" not in dumped


def test_build_prompt_input_signature_has_no_personal_or_internal_parameter():
    # spec 005 CA-F6-02-08: the function cannot receive name, email, notes, description
    params = set(inspect.signature(build_prompt_input).parameters)
    assert params == {
        "requirements",
        "parts",
        "language",
        "job_title",
        "seniority_level",
    }
    for param in params:
        for forbidden in ("note", "email", "description", "candidate", "username"):
            assert forbidden not in param


def test_build_prompt_input_requirements_follow_spec_order():
    # spec 005 §5 order: required first, then name ignoring case
    result = prompt_input()
    assert [(r.skill_name, r.requirement_type) for r in result.requirements] == [
        ("alfa", "required"),
        ("Beta", "required"),
        ("Charlie", "required"),
        ("alpha", "preferred"),
        ("zeta", "preferred"),
    ]


def test_build_prompt_input_copies_status_count_title_seniority_language():
    # spec 005 §6.1 whitelist values
    result = prompt_input(language=PreferredLanguage.EN)
    by_name = {r.skill_name: r for r in result.requirements}
    assert result.language == "en"
    assert result.job_title == "Backend Developer"
    assert result.seniority_level == "junior"
    assert by_name["Beta"].status == "met"
    assert by_name["Charlie"].status == "partial"
    assert by_name["alpha"].status == "declared"
    assert by_name["zeta"].status == "no_evidence"
    assert by_name["Beta"].repository_count == 3
    assert by_name["zeta"].repository_count == 0


def test_build_prompt_input_last_activity_is_a_date_without_time():
    # spec 005 §6.1: "solo fecha, sin hora"
    result = prompt_input()
    by_name = {r.skill_name: r for r in result.requirements}
    value = by_name["Beta"].last_activity_at
    assert type(value) is date
    assert value == date(2026, 3, 4)
    assert by_name["Charlie"].last_activity_at == date(2025, 12, 31)
    assert by_name["zeta"].last_activity_at is None
    assert "15:30" not in json.dumps(asdict(result), default=str)


def test_build_prompt_input_reasons_are_enum_values_in_enum_order():
    # spec 005 §6.1 part 4
    result = prompt_input(
        reasons=[RejectionReason.OTHER, RejectionReason.MISSING_REQUIRED_SKILLS]
    )
    assert result.rejection_reasons == ("missing_required_skills", "other")
    assert all(type(r) is str for r in result.rejection_reasons)
    assert prompt_input().rejection_reasons == ()


@pytest.mark.parametrize(
    "status,expected",
    [
        (AnalysisStatus.COMPLETED, False),
        (AnalysisStatus.NOT_APPLICABLE, False),
        (AnalysisStatus.PENDING, True),
        (AnalysisStatus.RUNNING, True),
        (AnalysisStatus.FAILED, True),
    ],
)
def test_build_prompt_input_flag_mirrors_parts(status, expected):
    # spec 005 §5, RF-F6-02.19
    assert prompt_input(status=status).generated_without_analysis is expected


# ---------------------------------------------------------------- validation

OK_ES = {
    "thanks": "Gracias por postularte a la vacante y por el tiempo que dedicaste al proceso.",
    "strengths_intro": "Estos son los puntos donde tu perfil mostró evidencia sólida.",
    "gaps_intro": "Estas son las áreas donde todavía no encontramos evidencia suficiente.",
    "learning_path_intro": "Te dejamos recursos para seguir creciendo en esas áreas.",
}
OK_EN = {
    "thanks": "Thank you for applying to this role and for the time you invested.",
    "strengths_intro": "These are the areas where your profile showed solid evidence.",
    "gaps_intro": "These are the areas where we could not find enough evidence yet.",
    "learning_path_intro": "Below are resources to keep growing in those areas.",
}
INPUT = simple_input("Python", "Node.js", "Vue.js")


def raw(**overrides) -> str:
    data = {**OK_ES, **overrides}
    return json.dumps({k: v for k, v in data.items() if v is not ...})


def test_valid_spanish_prose_returns_feedback_prose():
    # spec 005 §6.1 "Salida del LLM", CA-F6-02-13
    result = validate_llm_prose(raw(), INPUT, [])
    assert result == FeedbackProse(**OK_ES)


def test_valid_english_prose_returns_feedback_prose():
    # spec 005 §6.1
    result = validate_llm_prose(json.dumps(OK_EN), INPUT, [])
    assert result == FeedbackProse(**OK_EN)


def test_prose_parts_are_stripped():
    # spec 005 §6.1
    padded = {k: f"  \n{v}\t " for k, v in OK_ES.items()}
    assert validate_llm_prose(json.dumps(padded), INPUT, []) == FeedbackProse(**OK_ES)


def test_raw_with_surrounding_whitespace_is_accepted():
    assert validate_llm_prose(f"\n  {raw()}  \n\n", INPUT, []) == FeedbackProse(**OK_ES)


@pytest.mark.parametrize("fence", ["```json", "```"])
def test_code_fence_is_removed_before_parsing(fence):
    # plan P-16 code-fence tolerance
    wrapped = f"{fence}\n{raw()}\n```"
    assert validate_llm_prose(wrapped, INPUT, []) == FeedbackProse(**OK_ES)


def test_extra_keys_are_ignored():
    # spec 005 §6.1
    extra = json.dumps({**OK_ES, "learning_path": "https://evil.com", "x": 1})
    assert validate_llm_prose(extra, INPUT, []) == FeedbackProse(**OK_ES)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "   \n",
        "no es json",
        "{'thanks': 'x'}",
        '{"thanks": "x"',
        "```json\nnope\n```",
    ],
)
def test_text_that_is_not_json_is_invalid_json(text):
    # spec 005 RF-F6-02.16
    assert validate_llm_prose(text, INPUT, []) is ProseRejection.INVALID_JSON


@pytest.mark.parametrize(
    "text", ["[]", '["a", "b"]', '"solo texto"', "42", "null", "true", "0"]
)
def test_json_that_is_not_an_object_is_invalid_json(text):
    # spec 005 RF-F6-02.16
    assert validate_llm_prose(text, INPUT, []) is ProseRejection.INVALID_JSON


@pytest.mark.parametrize(
    "key", ["thanks", "strengths_intro", "gaps_intro", "learning_path_intro"]
)
def test_missing_part_is_rejected(key):
    # spec 005 RF-F6-02.16
    assert (
        validate_llm_prose(raw(**{key: ...}), INPUT, []) is ProseRejection.MISSING_PART
    )


@pytest.mark.parametrize("blank", ["", "   ", "\n\t "])
def test_blank_part_is_missing_part(blank):
    assert (
        validate_llm_prose(raw(gaps_intro=blank), INPUT, [])
        is ProseRejection.MISSING_PART
    )


@pytest.mark.parametrize("value", [0, 12, False, None, [], {}, ["a"], {"a": "b"}])
def test_non_string_part_is_missing_part(value):
    # falsy and non-string values
    assert (
        validate_llm_prose(raw(thanks=value), INPUT, []) is ProseRejection.MISSING_PART
    )


def test_empty_object_is_missing_part():
    assert validate_llm_prose("{}", INPUT, []) is ProseRejection.MISSING_PART


@pytest.mark.parametrize(
    "text",
    [
        "Mira https://example.org/guia para practicar.",
        "Mira http://example.org/guia para practicar.",
        "Mira HTTPS://EXAMPLE.ORG para practicar.",
        "Mira www.ejemplo para practicar.",
        "Mira WWW.ejemplo para practicar.",
        "Para practicar visita docs.python.org y sigue la guía.",
        "Escríbenos a ejemplo.com para más detalles.",
        "Visit example.io for details.",
        "See learn.dev, it helps.",
        "Check tutorials.EDU today.",
        "Ve a mi.app ahora.",
        "Prueba ejemplo.es mañana.",
        "Try example.ai now.",
        "Go to example.net or example.co now.",
        "Go to example.org.",
    ],
)
def test_url_like_text_is_rejected_in_any_part(text):
    # spec 005 RF-F6-02.9 / §6.1: the LLM cannot write links
    for key in OK_ES:
        assert (
            validate_llm_prose(raw(**{key: text}), INPUT, [])
            is ProseRejection.CONTAINS_URL
        )


@pytest.mark.parametrize(
    "text",
    [
        "Tu experiencia con Node.js y Vue.js destaca bastante.",
        "Your Node.js and Vue.js work stands out.",
        "Practica con herramientas de testing, p. ej. unitarias y de integración.",
    ],
)
def test_node_js_vue_js_and_abbreviations_are_not_urls(text):
    # spec 005 §6.1: "Node.js", "Vue.js", "p. ej." must not count as URLs
    result = validate_llm_prose(raw(strengths_intro=text), INPUT, [])
    assert result == FeedbackProse(**{**OK_ES, "strengths_intro": text})


def test_url_check_comes_before_foreign_skill_check():
    # order: url first
    catalog = [CatalogTerm("Django", ("django",))]
    text = "Visita https://django.example.org con Django."
    assert (
        validate_llm_prose(raw(thanks=text), INPUT, catalog)
        is ProseRejection.CONTAINS_URL
    )


def test_missing_part_check_comes_before_url_check():
    result = validate_llm_prose(raw(thanks="https://x.org", gaps_intro=""), INPUT, [])
    assert result is ProseRejection.MISSING_PART


CATALOG = [
    CatalogTerm("Django", ("django",)),
    CatalogTerm("Go", ("go", "golang", "go.mod")),
    CatalogTerm("Git", ("git",)),
    CatalogTerm("AWS", ("aws", "boto3", "aws-sdk")),
    CatalogTerm("C#", ("c#", "csharp")),
    CatalogTerm("Node.js", ("node", "nodejs", "package.json")),
    CatalogTerm("Python", ("python", "requirements.txt")),
    CatalogTerm("Kubernetes", ("kubernetes", "k8s", "kubectl")),
]


def foreign(text: str, prompt: FeedbackPromptInput = INPUT, catalog=CATALOG):
    return validate_llm_prose(raw(strengths_intro=text), prompt, catalog)


def test_foreign_skill_by_name_is_rejected():
    # spec 005 RF-F6-02.9, CA-F6-02-13
    assert (
        foreign("Destacas por tu trabajo con Django.") is ProseRejection.FOREIGN_SKILL
    )


def test_foreign_skill_in_every_part_is_rejected():
    for key in OK_ES:
        result = validate_llm_prose(
            raw(**{key: "Aprende Django pronto."}), INPUT, CATALOG
        )
        assert result is ProseRejection.FOREIGN_SKILL


def test_foreign_skill_by_alias_is_rejected():
    assert (
        foreign("Domina boto3 antes de la entrevista.") is ProseRejection.FOREIGN_SKILL
    )
    assert foreign("Revisa tu go.mod.") is ProseRejection.FOREIGN_SKILL
    assert foreign("Usa aws-sdk en un proyecto.") is ProseRejection.FOREIGN_SKILL


@pytest.mark.parametrize("text", ["Learn kubectl first.", "Prueba golang este mes."])
def test_letter_only_aliases_do_not_count(text):
    # plan P-07: letter-only aliases are ordinary words (next, express, shell...)
    assert isinstance(foreign(text), FeedbackProse)


@pytest.mark.parametrize("text", ["Django", "Kubernetes"])
def test_names_match_with_the_catalog_spelling(text):
    assert (
        foreign(f"Experiencia con {text} en producción.")
        is ProseRejection.FOREIGN_SKILL
    )


@pytest.mark.parametrize("text", ["django", "DJANGO", "KUBERNETES"])
def test_other_spellings_of_names_do_not_count(text):
    # plan P-07: case-sensitive, so ordinary words ("express", "react") pass
    assert isinstance(foreign(f"Experiencia con {text}."), FeedbackProse)


def test_skill_present_in_input_may_be_named_freely():
    prompt = simple_input("Python", "Django")
    assert foreign("Tu Django y tu python son sólidos.", prompt) == FeedbackProse(
        **{**OK_ES, "strengths_intro": "Tu Django y tu python son sólidos."}
    )


def test_skill_present_in_input_by_alias_may_be_named_freely():
    prompt = simple_input("Kubernetes")
    assert isinstance(foreign("Dominas k8s y kubectl.", prompt), FeedbackProse)


def test_term_inside_another_word_is_not_a_match():
    # whole-word matching
    assert isinstance(foreign("Un djangoesque estilo de trabajo."), FeedbackProse)
    assert isinstance(foreign("Pythonista de corazón."), FeedbackProse)
    assert isinstance(foreign("Nodemon y otras utilidades."), FeedbackProse)


def test_capitalized_short_name_is_foreign():
    # plan P-07: names count only with the catalog spelling
    assert foreign("Tu experiencia en Go es clara.") is ProseRejection.FOREIGN_SKILL
    assert foreign("Your AWS work is clear.") is ProseRejection.FOREIGN_SKILL
    assert foreign("Tu Git es sólido.") is ProseRejection.FOREIGN_SKILL


@pytest.mark.parametrize(
    "text",
    [
        "Let's go further with your learning.",
        "Vamos a ver qué go hacia adelante.",
        "Usa git para versionar tus cambios.",
        "Tu proyecto en aws no lo vimos.",
    ],
)
def test_lowercase_short_terms_in_ordinary_text_are_allowed(text):
    # plan P-07: other spellings of the names are ordinary words
    assert isinstance(foreign(text), FeedbackProse)


def test_short_names_with_wrong_case_are_allowed():
    # "gO", "GIT" are not the catalog spelling
    assert isinstance(foreign("Un GIT cualquiera y un Aws raro."), FeedbackProse)


def test_special_character_terms_match_as_whole_words():
    # "c#" and "node.js" work with whole-word matching
    assert foreign("Tu experiencia en C# es clara.") is ProseRejection.FOREIGN_SKILL
    assert foreign("Tu experiencia en c# es clara.") is ProseRejection.FOREIGN_SKILL
    assert foreign("Experiencia en (C#), sí.") is ProseRejection.FOREIGN_SKILL
    prompt = simple_input("Python")
    assert foreign("Domina Node.js y NODE.JS.", prompt) is ProseRejection.FOREIGN_SKILL
    assert isinstance(foreign("Domina nodejs.", prompt), FeedbackProse)


def test_foreign_skill_next_to_punctuation_is_matched():
    assert foreign("Django, Python y más.") is ProseRejection.FOREIGN_SKILL
    assert foreign("(Django)") is ProseRejection.FOREIGN_SKILL
    assert foreign("¿Django?") is ProseRejection.FOREIGN_SKILL


def test_empty_catalog_never_reports_foreign_skill():
    assert isinstance(foreign("Django y Go y AWS.", catalog=[]), FeedbackProse)


# ---------------------------------------------------------------- real catalog

SEED = Path(__file__).resolve().parents[1] / "app" / "seed" / "skills.json"


def real_catalog() -> list[CatalogTerm]:
    return [
        CatalogTerm(name=item["name"], aliases=tuple(item["detection_aliases"]))
        for item in json.loads(SEED.read_text(encoding="utf-8"))
    ]


SAFE_PROSE_ES = {
    "thanks": (
        "Gracias por postularte a esta vacante. Valoramos el tiempo y el esfuerzo "
        "que dedicaste a conocer al equipo, y queremos darte una respuesta clara."
    ),
    "strengths_intro": (
        "En tu perfil verificado encontramos evidencia concreta de varios requisitos "
        "de la vacante. Estos puntos fueron los que más pesaron a tu favor."
    ),
    "gaps_intro": (
        "Por otro lado, en algunos requisitos no encontramos evidencia suficiente, "
        "por ahora. Esto no dice nada sobre tu potencial, solo sobre lo que pudimos ver."
    ),
    "learning_path_intro": (
        "Para ayudarte a seguir adelante, te sugerimos los siguientes recursos. "
        "Con práctica constante, puedes cerrar esa brecha en poco tiempo."
    ),
}
SAFE_PROSE_EN = {
    "thanks": (
        "Thank you for applying to this position. We value the time and effort you "
        "put into getting to know the team, and we want to give you a clear answer."
    ),
    "strengths_intro": (
        "Your verified profile shows concrete evidence for several requirements of "
        "the role. These are the points that weighed most in your favor."
    ),
    "gaps_intro": (
        "On the other hand, for some requirements we could not find enough evidence, "
        "for now. This says nothing about your potential, only about what we could see. "
        "Let's go over what is missing, e.g. practice."
    ),
    "learning_path_intro": (
        "To help you keep moving forward, we suggest the resources below. "
        "With steady practice you can close that gap in a short time."
    ),
}


@pytest.mark.parametrize("prose", [SAFE_PROSE_ES, SAFE_PROSE_EN], ids=["es", "en"])
def test_ordinary_prose_passes_against_the_full_real_catalog(prose):
    # guards false positives (CA-F6-02-13): no tech names in these paragraphs
    catalog = real_catalog()
    assert len(catalog) >= 30
    result = validate_llm_prose(json.dumps(prose), simple_input("Python"), catalog)
    assert result == FeedbackProse(**prose)


def test_real_catalog_rejects_a_foreign_skill_and_a_short_name():
    catalog = real_catalog()
    prompt = simple_input("Python")
    for text in (
        "Dominas Django.",
        "Dominas FastAPI y psycopg2.",
        "Tu Go es bueno.",
        "Tu AWS es bueno.",
    ):
        result = validate_llm_prose(raw(thanks=text), prompt, catalog)
        assert result is ProseRejection.FOREIGN_SKILL


def test_real_catalog_allows_input_skill_named_and_url_free_node_js():
    prompt = simple_input("Node.js", "Vue.js")
    result = validate_llm_prose(
        raw(thanks="Tu trabajo con Node.js y Vue.js destaca."), prompt, real_catalog()
    )
    assert isinstance(result, FeedbackProse)


# ---------------------------------------------------------------- enum


def test_prose_rejection_values():
    assert {r.name: r.value for r in ProseRejection} == {
        "INVALID_JSON": "invalid_json",
        "MISSING_PART": "missing_part",
        "UNSAFE_TEXT": "unsafe_text",
        "CONTAINS_URL": "contains_url",
        "FOREIGN_SKILL": "foreign_skill",
        "TOO_LONG": "too_long",
    }


@pytest.mark.parametrize(
    "text",
    [
        "Your next steps: express your ideas, react to feedback, use the shell.",
        "El motor de tu aprendizaje: sigue el siguiente paso con calma.",
    ],
)
def test_common_words_that_are_aliases_do_not_count_in_real_catalog(text):
    """Plan P-07: letter-only aliases and lowercase names are ordinary words."""
    assert isinstance(foreign(text, catalog=real_catalog()), FeedbackProse)


# ---------------------------------------------------------------- review fixes


def test_long_whitespace_inside_a_fence_is_fast():
    """A fenced reply with a huge run of spaces must not backtrack (ReDoS)."""
    import time

    text = "```" + " " * 7000 + "x```"
    start = time.perf_counter()
    assert validate_llm_prose(text, INPUT, CATALOG) is ProseRejection.INVALID_JSON
    assert time.perf_counter() - start < 0.5


def test_long_hyphen_chain_is_fast():
    import time

    start = time.perf_counter()
    validate_llm_prose(raw(thanks="a-" * 3900), INPUT, CATALOG)
    assert time.perf_counter() - start < 0.5


def test_reply_longer_than_the_draft_is_too_long():
    """CA-F6-02-13: the reply can never fit; checked before parsing."""
    assert (
        validate_llm_prose(raw(thanks="x" * 8001), INPUT, CATALOG)
        is ProseRejection.TOO_LONG
    )


def test_deeply_nested_json_is_invalid_json():
    assert validate_llm_prose("[" * 5000, INPUT, CATALOG) is ProseRejection.INVALID_JSON
    deep = "[" * 3000 + "]" * 3000
    assert validate_llm_prose(deep, INPUT, CATALOG) is ProseRejection.INVALID_JSON


@pytest.mark.parametrize(
    "text",
    ["Hola\u0000mundo", "Texto \ud800 roto", "Gracias <b>de verdad</b>."],
)
def test_null_surrogate_or_html_is_unsafe_text(text):
    """The draft must be storable and publishable unchanged (RF-F6-04.2, R-24)."""
    payload = json.dumps({**OK_ES, "thanks": "PLACEHOLDER"}).replace(
        '"PLACEHOLDER"', json.dumps(text)
    )
    assert validate_llm_prose(payload, INPUT, CATALOG) is ProseRejection.UNSAFE_TEXT


@pytest.mark.parametrize(
    "text",
    [
        "Mira ftp://ejemplo.org/x",
        "Visita ejemplo.cu",
        "Ve a bit.ly/abc",
        # Glued to a word: the frontend would still turn it into a link.
        "Thanks, see _https://evil.xyz/phish",
        "Mira 1https://evil.xyz",
        "Mira éhttps://evil.xyz",
    ],
)
def test_more_url_forms_are_rejected(text):
    assert foreign(text) is ProseRejection.CONTAINS_URL


def test_hyphen_after_a_foreign_skill_still_counts():
    assert foreign("Un proyecto Django-based.") is ProseRejection.FOREIGN_SKILL


@pytest.mark.parametrize(
    "text",
    ["Go ahead with your plans.", "React to feedback with calm."],
)
def test_sentence_start_false_positives_are_known(text):
    """Plan P-07: known cost of case-sensitive names; the template is used."""
    assert foreign(text, catalog=real_catalog()) is ProseRejection.FOREIGN_SKILL
