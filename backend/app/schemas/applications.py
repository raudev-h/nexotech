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
    ApplicationStage,
    JobOpeningStatus,
    PreferredLanguage,
    RejectionReason,
)
from app.schemas.common import (
    NoNullCharacter,
    blank_to_none,
    name_sort_key,
    reject_html,
)

CANDIDATE_NAME_MAX_LENGTH = 100
CANDIDATE_EMAIL_MAX_LENGTH = 254
GITHUB_USERNAME_MAX_LENGTH = 39
GITLAB_USERNAME_MIN_LENGTH = 2
GITLAB_USERNAME_MAX_LENGTH = 255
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
GitLabUsername = Annotated[
    Annotated[
        str,
        StringConstraints(
            min_length=GITLAB_USERNAME_MIN_LENGTH,
            max_length=GITLAB_USERNAME_MAX_LENGTH,
            pattern=r"^[A-Za-z0-9_.-]+$",
        ),
    ]
    | None,
    BeforeValidator(_empty_string_to_none),
]


class ApplicationCreate(BaseModel):
    """Candidate application form. Unknown fields are rejected."""

    model_config = ConfigDict(extra="forbid")

    candidate_name: CandidateName
    candidate_email: CandidateEmail
    github_username: GitHubUsername = None
    gitlab_username: GitLabUsername = None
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


class JobOpeningRef(BaseModel):
    """The opening an application was sent to."""

    id: uuid.UUID
    title: str


class ApplicationCreated(BaseModel):
    """Confirmation shown once: the plain tracking token is never stored."""

    application_id: uuid.UUID
    tracking_token: str
    job_opening: JobOpeningRef

    @classmethod
    def from_model(cls, application: Application, tracking_token: str) -> Self:
        return cls(
            application_id=application.id,
            tracking_token=tracking_token,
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
        (evidence.skill for evidence in application.skill_evidence),
        key=name_sort_key,
    )
    return [DeclaredSkill(slug=skill.slug, name=skill.name) for skill in skills]


class ApplicationTracking(BaseModel):
    """What the candidate sees with the tracking token (spec 002 §9.1): no
    personal data, reasons, notes or scores."""

    job_opening: TrackedJobOpening
    applied_at: datetime
    stage: CandidateVisibleStage
    declared_skills: list[DeclaredSkill]

    @classmethod
    def from_model(cls, application: Application, stage: CandidateVisibleStage) -> Self:
        return cls(
            job_opening=TrackedJobOpening.from_model(application.job_opening),
            applied_at=application.created_at,
            stage=stage,
            declared_skills=_declared_skills(application),
        )


class ApplicationSummary(BaseModel):
    """Row of the recruiter list (spec 002 §9.2). No email: it is in the detail."""

    id: uuid.UUID
    candidate_name: str
    created_at: datetime
    stage: ApplicationStage
    github_username: str | None
    gitlab_username: str | None

    @classmethod
    def from_model(cls, application: Application) -> Self:
        return cls(
            id=application.id,
            candidate_name=application.candidate_name,
            created_at=application.created_at,
            stage=application.stage,
            github_username=application.github_username,
            gitlab_username=application.gitlab_username,
        )


class ApplicationDetail(BaseModel):
    """Recruiter detail (spec 002 §9.2): personal data, real stage and rejection
    reasons, unlike what the candidate sees in tracking."""

    id: uuid.UUID
    job_opening: TrackedJobOpening
    candidate_name: str
    candidate_email: str
    github_username: str | None
    gitlab_username: str | None
    repo_analysis_consent: bool
    preferred_language: PreferredLanguage
    stage: ApplicationStage
    declared_skills: list[DeclaredSkill]
    rejection_reasons: list[RejectionReason]
    rejection_internal_note: str | None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_model(cls, application: Application) -> Self:
        return cls(
            id=application.id,
            job_opening=TrackedJobOpening.from_model(application.job_opening),
            candidate_name=application.candidate_name,
            candidate_email=application.candidate_email,
            github_username=application.github_username,
            gitlab_username=application.gitlab_username,
            repo_analysis_consent=application.repo_analysis_consent,
            preferred_language=application.preferred_language,
            stage=application.stage,
            declared_skills=_declared_skills(application),
            rejection_reasons=application.rejection_reasons,
            rejection_internal_note=application.rejection_internal_note,
            created_at=application.created_at,
            updated_at=application.updated_at,
        )
