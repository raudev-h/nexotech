"""Closed value sets of the domain.

Stored as VARCHAR + CHECK constraint (not native PostgreSQL ENUM types):
adding a value later is a plain constraint swap in a migration, with no
ALTER TYPE and no surprises in Alembic autogenerate.

Values are stable codes in English. User-facing labels live in the
frontend translation files (es/en), never here.
"""

from enum import StrEnum

from sqlalchemy import Enum as SAEnum


class SkillCategory(StrEnum):
    LANGUAGE = "language"
    FRAMEWORK = "framework"
    DATABASE = "database"
    TOOL = "tool"
    CLOUD = "cloud"


class SeniorityLevel(StrEnum):
    JUNIOR = "junior"
    SEMI_SENIOR = "semi_senior"
    SENIOR = "senior"


class WorkMode(StrEnum):
    REMOTE = "remote"
    ONSITE = "onsite"
    HYBRID = "hybrid"


class JobOpeningStatus(StrEnum):
    DRAFT = "draft"
    PUBLISHED = "published"
    CLOSED = "closed"


class RequirementType(StrEnum):
    REQUIRED = "required"
    PREFERRED = "preferred"


class ApplicationStage(StrEnum):
    RECEIVED = "received"
    IN_REVIEW = "in_review"
    INTERVIEW = "interview"
    OFFER = "offer"
    REJECTED = "rejected"


class AnalysisStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    NOT_APPLICABLE = "not_applicable"


class AnalysisError(StrEnum):
    NO_PUBLIC_REPOS = "no_public_repos"
    RATE_LIMITED = "rate_limited"
    NETWORK_ERROR = "network_error"
    UNEXPECTED_ERROR = "unexpected_error"


class RejectionReason(StrEnum):
    MISSING_REQUIRED_SKILLS = "missing_required_skills"
    SENIORITY_MISMATCH = "seniority_mismatch"
    POSITION_FILLED = "position_filled"
    OTHER = "other"


class PreferredLanguage(StrEnum):
    ES = "es"
    EN = "en"


class EvidenceSource(StrEnum):
    DETECTED = "detected"
    DECLARED = "declared"


class CodeHostingProvider(StrEnum):
    GITHUB = "github"


class EvidenceLevel(StrEnum):
    STRONG = "strong"
    WEAK = "weak"


class ApplicationSort(StrEnum):
    NEWEST = "newest"
    BEST_FIT = "best_fit"


class MatchExplanation(StrEnum):
    MET = "met"
    PARTIAL = "partial"
    DECLARED = "declared"
    NO_EVIDENCE = "no_evidence"


class FeedbackSource(StrEnum):
    """Who wrote the prose of the feedback draft (spec 005 §6, RF-F6-02.14)."""

    LLM = "llm"
    TEMPLATE = "template"


class FeedbackFallbackReason(StrEnum):
    """Why the draft came from the template instead of the LLM (RF-F6-02.17).

    ``output_rejected`` does not say which rule failed: that only goes to the log.
    """

    NO_LLM_CONFIGURED = "no_llm_configured"
    LLM_ERROR = "llm_error"
    LLM_TIMEOUT = "llm_timeout"
    OUTPUT_REJECTED = "output_rejected"


class OwnershipStatus(StrEnum):
    VERIFIED = "verified"
    NOT_VERIFIED = "not_verified"


class OwnershipCheckResult(StrEnum):
    VERIFIED = "verified"
    CODE_NOT_FOUND = "code_not_found"
    USER_NOT_FOUND = "user_not_found"
    UNAVAILABLE = "unavailable"


def string_enum(enum_class: type[StrEnum], name: str) -> SAEnum:
    """VARCHAR column restricted by a CHECK constraint named ``ck_<table>_<name>``."""
    return SAEnum(
        enum_class,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=max(len(member.value) for member in enum_class),
        values_callable=lambda members: [member.value for member in members],
        validate_strings=True,
    )
