"""Fixed sentences and template prose of the feedback draft, in both languages
(spec 005 RF-F6-T.1, RF-F6-02.12, RF-F6-02.13; plan P-11).

The backend has no language files: a frozen dataclass per language keeps both
in step, because a missing field is a ``TypeError`` at import time. The texts
never carry the candidate's name or data outside the LLM whitelist, never say
the candidate "does not know" a skill (constitution IV) and never contain links:
links only come from the skill catalog (RF-F6-03.2).

Placeholders: ``partial_evidence`` takes ``{repository_count}`` and
``{last_activity}``; ``partial_evidence_no_date`` takes ``{repository_count}``;
``publish_evidence_suggestion`` takes ``{skill}``; ``resource_language_mark``
takes ``{language}``.
"""

from dataclasses import dataclass

from app.models.enums import PreferredLanguage


@dataclass(frozen=True)
class FeedbackTexts:
    # Titles of the five parts (spec 005 §6.1).
    thanks_title: str
    strengths_title: str
    gaps_title: str
    reasons_title: str
    learning_path_title: str
    # Fixed sentences (RF-F6-02.6, .7, .19; RF-F6-03.3, .4).
    no_strengths: str
    no_gaps: str
    not_analyzed: str
    no_evidence: str
    partial_evidence: str
    partial_evidence_no_date: str
    required_label: str
    preferred_label: str
    publish_evidence_suggestion: str
    declared_label: str
    role_resources_intro: str
    no_gaps_learning_path: str
    resource_language_mark: str
    # One neutral sentence per rejection reason (RF-F6-02.13).
    reason_missing_required_skills: str
    reason_seniority_mismatch: str
    reason_position_filled: str
    reason_other: str
    # Prose of the template, used when the LLM is not (plan P-10).
    template_thanks: str
    template_strengths_intro: str
    template_strengths_intro_none: str
    template_gaps_intro: str
    template_gaps_intro_none: str
    template_learning_path_intro: str
    template_learning_path_intro_none: str
    # Learning-path intro when there is no F1 data (RF-F6-02.19).
    template_without_analysis_intro: str


_ES = FeedbackTexts(
    thanks_title="Gracias por tu postulación",
    strengths_title="Tus fortalezas",
    gaps_title="Requisitos por demostrar",
    reasons_title="Motivos de la decisión",
    learning_path_title="Ruta de aprendizaje",
    no_strengths="No hemos encontrado código que cubra del todo ninguno de los requisitos de este puesto.",
    no_gaps="Ningún requisito del puesto queda con evidencia parcial o sin evidencia.",
    not_analyzed="No se pudo analizar el código de tus repositorios, así que esta parte no se valora con evidencia.",
    no_evidence="sin evidencia",
    partial_evidence="evidencia parcial (repositorios: {repository_count}; última actividad: {last_activity})",
    partial_evidence_no_date="evidencia parcial (repositorios: {repository_count})",
    required_label="obligatorio",
    preferred_label="deseable",
    publish_evidence_suggestion="{skill}: indicaste esta habilidad, pero no hemos encontrado código público que la muestre. Publicar un proyecto que la use te ayudará a demostrarla.",
    declared_label="declarada",
    role_resources_intro="Recursos sobre los requisitos obligatorios del puesto:",
    no_gaps_learning_path="Ningún requisito del puesto necesita recursos de aprendizaje.",
    resource_language_mark=" ({language})",
    reason_missing_required_skills="No se ha podido comprobar con evidencia alguno de los requisitos obligatorios del puesto.",
    reason_seniority_mismatch="La experiencia que busca este puesto no encaja con tu perfil actual.",
    reason_position_filled="El puesto ya se ha cubierto.",
    reason_other="La decisión responde a otros criterios del proceso de selección.",
    template_thanks="Gracias por tu interés en el puesto y por el tiempo que dedicaste a postularte. Hemos revisado tu perfil y queremos explicarte la decisión.",
    template_strengths_intro="Estos requisitos del puesto quedan demostrados con el código de tus repositorios:",
    template_strengths_intro_none="Aquí mostramos los requisitos que el código público demuestra por completo.",
    template_gaps_intro="Estos requisitos no han quedado demostrados del todo con la evidencia disponible:",
    template_gaps_intro_none="Aquí mostramos los requisitos que la evidencia disponible no demuestra del todo.",
    template_learning_path_intro="Te dejamos recursos para seguir avanzando en cada requisito:",
    template_learning_path_intro_none="Estas son nuestras sugerencias para seguir avanzando.",
    template_without_analysis_intro="No se ha podido analizar tu código, así que esta ruta se basa solo en los requisitos obligatorios del puesto.",
)

_EN = FeedbackTexts(
    thanks_title="Thank you for applying",
    strengths_title="Your strengths",
    gaps_title="Requirements still to demonstrate",
    reasons_title="Reasons for the decision",
    learning_path_title="Learning path",
    no_strengths="We have not found code that fully covers any of the requirements of this role.",
    no_gaps="No requirement of the role is left with partial or no evidence.",
    not_analyzed="The code in your repositories could not be analyzed, so this part is not assessed with evidence.",
    no_evidence="no evidence",
    partial_evidence="partial evidence (repositories: {repository_count}; last activity: {last_activity})",
    partial_evidence_no_date="partial evidence (repositories: {repository_count})",
    required_label="required",
    preferred_label="preferred",
    publish_evidence_suggestion="{skill}: you listed this skill, but we have not found public code that shows it. Publishing a project that uses it will help you demonstrate it.",
    declared_label="declared",
    role_resources_intro="Resources on the required skills of the role:",
    no_gaps_learning_path="No requirement of the role needs learning resources.",
    resource_language_mark=" ({language})",
    reason_missing_required_skills="Some required skills of the role could not be confirmed with evidence.",
    reason_seniority_mismatch="The experience this role looks for does not match your current profile.",
    reason_position_filled="The position has already been filled.",
    reason_other="The decision is based on other criteria of the selection process.",
    template_thanks="Thank you for your interest in the role and for the time you spent applying. We have reviewed your profile and want to explain the decision.",
    template_strengths_intro="These requirements of the role are demonstrated by the code in your repositories:",
    template_strengths_intro_none="This part lists the requirements fully demonstrated by public code.",
    template_gaps_intro="These requirements have not been fully demonstrated by the available evidence:",
    template_gaps_intro_none="This part lists the requirements the available evidence does not fully demonstrate.",
    template_learning_path_intro="Here are some resources to keep progressing on each requirement:",
    template_learning_path_intro_none="Here are our suggestions to keep progressing.",
    template_without_analysis_intro="Your code could not be analyzed, so this path is based only on the required skills of the role.",
)

TEXTS: dict[PreferredLanguage, FeedbackTexts] = {
    PreferredLanguage.ES: _ES,
    PreferredLanguage.EN: _EN,
}
