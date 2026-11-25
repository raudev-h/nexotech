"""Applications: input validation of the candidate form (spec 002 §10.1) and
the output shapes: create response, tracking (§9.1), recruiter list and detail
(§9.2).

Text rules reuse the pieces of the job opening schemas (``Title``,
``Location``). Rules that need the database or an external call (skills that
exist, accounts that exist, job opening status) live in
``services/applications.py``.
"""

import uuid
from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
)
from pydantic_core import PydanticCustomError

from app.models import Application, JobOpening
from app.models.enums import (
    AnalysisError,
    AnalysisStatus,
    ApplicationStage,
    EvidenceLevel,
    EvidenceSource,
    FeedbackFallbackReason,
    FeedbackSource,
    JobOpeningStatus,
    MatchExplanation,
    OwnershipCheckResult,
    OwnershipStatus,
    PreferredLanguage,
    RejectionReason,
    RequirementType,
    SkillCategory,
)
from app.schemas.common import (
    NoNullCharacter,
    blank_to_none,
    name_sort_key,
    reject_html,
)
from app.services.feedback import MAX_FEEDBACK_LENGTH

CANDIDATE_NAME_MAX_LENGTH = 100
CANDIDATE_EMAIL_MAX_LENGTH = 254
GITHUB_USERNAME_MAX_LENGTH = 39
INTERNAL_NOTE_MAX_LENGTH = 2000
DUPLICATE_VALUE_ERROR_TYPE = "duplicate_value"


class CandidateVisibleStage(StrEnum):
    """Stage as the candidate sees it (spec 002 §8.1). Derived, never stored."""

    RECEIVED = "received"
    IN_REVIEW = "in_review"
    REJECTED = "rejected"


def _empty_string_to_none(value: object) -> object:
    # Unlike ``common.blank_to_none`` (``value or None``), this runs before the
    # type check, so False, 0 or [] must not be turned into None: only "" is.
    return None if value == "" else value


def _normalize_email(value: object) -> object:
    # Lowercasing before EmailStr gives the same result as trim -> EmailStr -> lower.
    return value.strip().lower() if isinstance(value, str) else value


# Same pieces as ``Title`` in job_openings.py, with the 1-100 length of the form.
CandidateName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=CANDIDATE_NAME_MAX_LENGTH
    ),
    NoNullCharacter,
    AfterValidator(reject_html),
]
CandidateEmail = Annotated[
    EmailStr,
    BeforeValidator(_normalize_email),
    Field(max_length=CANDIDATE_EMAIL_MAX_LENGTH),
]
# Like ``Location``, an empty username is None; the BeforeValidator makes that
# happen before the pattern and length checks. Usernames are not trimmed: a
# space is rejected by the pattern.
GitHubUsername = Annotated[
    Annotated[
        str,
        StringConstraints(
            min_length=1,
            max_length=GITHUB_USERNAME_MAX_LENGTH,
            pattern=r"^[A-Za-z0-9-]+$",
        ),
    ]
    | None,
    BeforeValidator(_empty_string_to_none),
]


class ApplicationCreate(BaseModel):
    """Candidate application form. Unknown fields are rejected."""

    # Since spec 002 v0.5 that includes ``gitlab_username``: GitLab left the MVP.

    model_config = ConfigDict(extra="forbid")

    candidate_name: CandidateName
    candidate_email: CandidateEmail
    github_username: GitHubUsername = None
    declared_skill_ids: list[uuid.UUID] = []
    preferred_language: PreferredLanguage
    repo_analysis_consent: bool = False


class StageChangeRequest(BaseModel):
    """Recruiter moves an application forward (spec 002 §9.2). ``rejected`` is
    not a valid target: rejecting has its own flow."""

    model_config = ConfigDict(extra="forbid")

    stage: Literal["in_review", "interview", "offer"]


def _reject_duplicate_reasons(
    reasons: list[RejectionReason],
) -> list[RejectionReason]:
    if len(set(reasons)) != len(reasons):
        raise PydanticCustomError(
            DUPLICATE_VALUE_ERROR_TYPE, "Repeated values are not allowed"
        )
    return reasons


# Like ``Location`` (trim, blank -> None) plus the HTML rule, which only runs on
# text: the note is shown to other recruiters.
InternalNote = Annotated[
    Annotated[
        str,
        StringConstraints(strip_whitespace=True, max_length=INTERNAL_NOTE_MAX_LENGTH),
        NoNullCharacter,
        AfterValidator(reject_html),
    ]
    | None,
    AfterValidator(blank_to_none),
]


class RejectRequest(BaseModel):
    """Recruiter rejects an application (spec 002 §10.1). An empty ``reasons``
    list is valid here: the service answers ``rejection_reason_required``."""

    model_config = ConfigDict(extra="forbid")

    reasons: Annotated[list[RejectionReason], AfterValidator(_reject_duplicate_reasons)]
    internal_note: InternalNote = None


def _reject_blank_feedback(value: str) -> str:
    # Kept as-is (no strip), but a text of only whitespace is empty (P-24).
    if not value.strip():
        raise ValueError("The feedback text cannot be empty")
    return value


FeedbackText = Annotated[
    str,
    StringConstraints(min_length=1, max_length=MAX_FEEDBACK_LENGTH),
    NoNullCharacter,
    AfterValidator(reject_html),
    AfterValidator(_reject_blank_feedback),
]


class FeedbackTextRequest(BaseModel):
    """Save or publish the feedback text (spec 005 §10, plan P-24)."""

    model_config = ConfigDict(extra="forbid")

    text: FeedbackText


class FeedbackGenerateRequest(BaseModel):
    """Generate or regenerate the draft (spec 005 §10, plan P-24)."""

    model_config = ConfigDict(extra="forbid")

    discard_edits: bool = False


class JobOpeningRef(BaseModel):
    """The opening an application was sent to."""

    id: uuid.UUID
    title: str


def _visible_ownership_code(application: Application) -> str | None:
    """Spec 003 §11.3: the column always has a value; the API hides it when the
    application has no GitHub account."""
    return application.ownership_challenge_code if application.github_username else None


class ApplicationCreated(BaseModel):
    """Confirmation shown once: the plain tracking token is never stored."""

    application_id: uuid.UUID
    tracking_token: str
    job_opening: JobOpeningRef
    # Spec 003 §11.3: null when the application has no GitHub account.
    ownership_challenge_code: str | None

    @classmethod
    def from_model(cls, application: Application, tracking_token: str) -> Self:
        return cls(
            application_id=application.id,
            tracking_token=tracking_token,
            ownership_challenge_code=_visible_ownership_code(application),
            job_opening=JobOpeningRef(
                id=application.job_opening.id, title=application.job_opening.title
            ),
        )


class TrackedJobOpening(BaseModel):
    """The opening as shown on the tracking page and the recruiter detail (its
    status can change)."""

    id: uuid.UUID
    title: str
    status: JobOpeningStatus

    @classmethod
    def from_model(cls, opening: JobOpening) -> Self:
        return cls(id=opening.id, title=opening.title, status=opening.status)


class DeclaredSkill(BaseModel):
    slug: str
    name: str


def _declared_skills(application: Application) -> list[DeclaredSkill]:
    skills = sorted(
        (
            evidence.skill
            for evidence in application.skill_evidence
            if evidence.source == EvidenceSource.DECLARED
        ),
        key=name_sort_key,
    )
    return [DeclaredSkill(slug=skill.slug, name=skill.name) for skill in skills]


class PublishedFeedback(BaseModel):
    """What the candidate sees once the feedback is published (spec 005 RF-F6-04.10):
    the text and the date, nothing about how it was made."""

    text: str
    published_at: datetime


def _published_feedback(application: Application) -> PublishedFeedback | None:
    if (
        application.stage != ApplicationStage.REJECTED
        or application.feedback_published_at is None
        or application.feedback_text is None
    ):
        return None
    return PublishedFeedback(
        text=application.feedback_text,
        published_at=application.feedback_published_at,
    )


class RecruiterFeedback(BaseModel):
    """Draft and warnings of a rejected application (spec 005 §6, plan P-26). The
    booleans are ``false`` when there is no draft."""

    text: str | None
    source: FeedbackSource | None
    fallback_reason: FeedbackFallbackReason | None
    generated_without_analysis: bool
    learning_path_shortened: bool
    generated_at: datetime | None
    edited: bool
    published_at: datetime | None

    @classmethod
    def from_model(cls, application: Application) -> Self | None:
        if application.stage != ApplicationStage.REJECTED:
            return None
        return cls(
            text=application.feedback_text,
            source=application.feedback_source,  # type: ignore[arg-type]
            fallback_reason=application.feedback_fallback_reason,  # type: ignore[arg-type]
            generated_without_analysis=bool(
                application.feedback_generated_without_analysis
            ),
            learning_path_shortened=bool(application.feedback_learning_path_shortened),
            generated_at=application.feedback_generated_at,
            edited=bool(application.feedback_edited),
            published_at=application.feedback_published_at,
        )


class ApplicationTracking(BaseModel):
    """What the candidate sees with the tracking token (spec 002 §9.1): no
    personal data, reasons, notes or scores."""

    job_opening: TrackedJobOpening
    applied_at: datetime
    stage: CandidateVisibleStage
    declared_skills: list[DeclaredSkill]
    analysis_status: AnalysisStatus
    analysis_error: AnalysisError | None
    ownership_challenge_code: str | None
    verified_profile: "CandidateVerifiedProfile"
    feedback: PublishedFeedback | None

    @classmethod
    def from_model(
        cls,
        application: Application,
        stage: CandidateVisibleStage,
        verified_profile: "CandidateVerifiedProfile",
    ) -> Self:
        """``verified_profile`` comes built from the service (schemas do not
        import services)."""
        return cls(
            job_opening=TrackedJobOpening.from_model(application.job_opening),
            applied_at=application.created_at,
            stage=stage,
            declared_skills=_declared_skills(application),
            analysis_status=application.analysis_status,
            analysis_error=application.analysis_error,
            ownership_challenge_code=_visible_ownership_code(application),
            verified_profile=verified_profile,
            feedback=_published_feedback(application),
        )


class ApplicationSummary(BaseModel):
    """Row of the recruiter list (spec 002 §9.2). No email: it is in the detail."""

    id: uuid.UUID
    candidate_name: str
    created_at: datetime
    stage: ApplicationStage
    github_username: str | None
    fit_score: float | None
    covers_all_required_skills: bool | None
    analysis_status: AnalysisStatus
    feedback_overdue: bool

    @classmethod
    def from_model(cls, application: Application, feedback_overdue: bool) -> Self:
        return cls(
            id=application.id,
            candidate_name=application.candidate_name,
            created_at=application.created_at,
            stage=application.stage,
            github_username=application.github_username,
            fit_score=(
                None if application.fit_score is None else float(application.fit_score)
            ),
            covers_all_required_skills=application.covers_all_required_skills,
            analysis_status=application.analysis_status,
            feedback_overdue=feedback_overdue,
        )


class ApplicationDetail(BaseModel):
    """Recruiter detail (spec 002 §9.2): personal data, real stage and rejection
    reasons, unlike what the candidate sees in tracking."""

    id: uuid.UUID
    job_opening: TrackedJobOpening
    candidate_name: str
    candidate_email: str
    github_username: str | None
    repo_analysis_consent: bool
    preferred_language: PreferredLanguage
    stage: ApplicationStage
    declared_skills: list[DeclaredSkill]
    rejection_reasons: list[RejectionReason]
    rejection_internal_note: str | None
    created_at: datetime
    updated_at: datetime
    analysis_status: AnalysisStatus
    analysis_error: AnalysisError | None
    analysis_finished_at: datetime | None
    verified_profile: "RecruiterVerifiedProfile"
    fit: "FitDetail | None"
    feedback: RecruiterFeedback | None
    feedback_overdue: bool

    @classmethod
    def from_model(
        cls,
        application: Application,
        verified_profile: "RecruiterVerifiedProfile",
        fit: "FitDetail | None",
        feedback_overdue: bool,
    ) -> Self:
        """``verified_profile``, ``fit`` and ``feedback_overdue`` come built from
        the service (schemas do not import services)."""
        return cls(
            id=application.id,
            job_opening=TrackedJobOpening.from_model(application.job_opening),
            candidate_name=application.candidate_name,
            candidate_email=application.candidate_email,
            github_username=application.github_username,
            repo_analysis_consent=application.repo_analysis_consent,
            preferred_language=application.preferred_language,
            stage=application.stage,
            declared_skills=_declared_skills(application),
            rejection_reasons=application.rejection_reasons,
            rejection_internal_note=application.rejection_internal_note,
            created_at=application.created_at,
            updated_at=application.updated_at,
            analysis_status=application.analysis_status,
            analysis_error=application.analysis_error,
            analysis_finished_at=application.analysis_finished_at,
            verified_profile=verified_profile,
            fit=fit,
            feedback=RecruiterFeedback.from_model(application),
            feedback_overdue=feedback_overdue,
        )


# ---- Verified profile (spec 003 §11.1, §11.2). Order and the 5-proof limit are
# the service's; these schemas only shape what it returns. ----


class ProfileSkill(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    slug: str
    name: str
    category: SkillCategory


class EvidenceItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    # Only file_path may be null (a language row has no file); spec 003 §7.4.
    repository_full_name: str
    repository_url: str
    file_path: str | None
    evidence_url: str


class RecruiterDetectedSkill(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    skill: ProfileSkill
    evidence_level: EvidenceLevel
    verified_evidence_level: EvidenceLevel | None
    repository_count: int
    last_activity_at: datetime | None
    evidence: list[EvidenceItem]


class CandidateDetectedSkill(BaseModel):
    """No evidence links: the candidate does not see repositories (spec 003 §11.2)."""

    model_config = ConfigDict(from_attributes=True)

    skill: ProfileSkill
    evidence_level: EvidenceLevel
    verified_evidence_level: EvidenceLevel | None
    repository_count: int
    last_activity_at: datetime | None


class RecruiterAccount(BaseModel):
    """GitHub account in the profile; not ``schemas/auth.py:RecruiterAccount``
    (recruiter sign-up)."""

    model_config = ConfigDict(from_attributes=True)

    username: str
    ownership_status: OwnershipStatus
    ownership_verified_at: datetime | None


class CandidateAccount(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    ownership_status: OwnershipStatus


class RecruiterVerifiedProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    account: RecruiterAccount | None
    detected_skills: list[RecruiterDetectedSkill]
    declared_only_skills: list[ProfileSkill]


class CandidateVerifiedProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    account: CandidateAccount | None
    detected_skills: list[CandidateDetectedSkill]
    declared_only_skills: list[ProfileSkill]


class FitCount(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    covered: int
    total: int


class FitRequirement(BaseModel):
    """One requirement of the opening against the candidate (spec 004 §8.2)."""

    model_config = ConfigDict(from_attributes=True)

    skill: ProfileSkill
    requirement_type: RequirementType
    status: MatchExplanation
    repository_count: int
    latest_activity_at: datetime | None
    evidence_count: int
    evidence: list[EvidenceItem]


class FitDetail(BaseModel):
    """Fit of the application (spec 004 §8.2); ``score`` and
    ``covers_all_required_skills`` are the cached ones."""

    model_config = ConfigDict(from_attributes=True)

    score: float
    covers_all_required_skills: bool
    computed_at: datetime
    required: FitCount
    preferred: FitCount
    requirements: list[FitRequirement]


class OwnershipCheck(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    result: OwnershipCheckResult


class OwnershipVerification(ApplicationTracking):
    """The tracking plus the outcome of the check (spec 003 §11.4). ``null`` when
    the account was already verified and GitHub was not called."""

    ownership_check: OwnershipCheck | None

    @classmethod
    def from_tracking(
        cls, tracking: ApplicationTracking, check: OwnershipCheckResult | None
    ) -> Self:
        return cls(
            **dict(tracking),
            ownership_check=None if check is None else OwnershipCheck(result=check),
        )
