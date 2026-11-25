import uuid
from datetime import datetime
from decimal import Decimal
from typing import ClassVar

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column, query_expression, relationship

from app.db.base import Base, TimestampMixin
from app.models.enums import (
    AnalysisError,
    AnalysisStatus,
    ApplicationStage,
    PreferredLanguage,
    RejectionReason,
    string_enum,
)
from app.models.job_opening import JobOpening

# P-09: one gen_random_uuid() per row, formatted xxxx-xxxx-xx. Must match the
# migration; a database default lets the previous version keep inserting.
_OWNERSHIP_CODE_DEFAULT = (
    "regexp_replace(substr(md5(gen_random_uuid()::text), 1, 10),"
    " '^(.{4})(.{4})(.{2})$', '\\1-\\2-\\3')"
)

UNIQUE_JOB_OPENING_EMAIL_CONSTRAINT = "uq_applications_job_opening_id_candidate_email"
_REJECTION_REASON_VALUES = ", ".join(f"'{reason.value}'" for reason in RejectionReason)


class Application(TimestampMixin, Base):
    """A candidate's application to one job opening.

    Candidates have no account (D2): the application holds the candidate data,
    the F1 analysis state, the cached F3 score and the F6 feedback, following
    the "one per parent -> columns of the parent" rule of rf-mvp.md section 8.
    Only the current stage is stored; there is no stage history.
    """

    __tablename__ = "applications"
    # Plan P-09. The INSERT already returns the server defaults; True also
    # returns updated_at (onupdate) after each UPDATE, so it is never stale and
    # reading it in async does not raise MissingGreenlet.
    __mapper_args__: ClassVar[dict[str, bool]] = {"eager_defaults": True}
    __table_args__ = (
        UniqueConstraint(
            "job_opening_id",
            "candidate_email",
            name=UNIQUE_JOB_OPENING_EMAIL_CONSTRAINT,
        ),
        CheckConstraint(
            "candidate_email = lower(candidate_email)", name="email_is_lowercase"
        ),
        # RNF-BE-05: only the SHA-256 hex digest of the tracking token is stored.
        CheckConstraint(
            "tracking_token_hash ~ '^[0-9a-f]{64}$'", name="tracking_token_hash_format"
        ),
        # RF-B-07: analysing public repos requires explicit consent.
        CheckConstraint(
            "github_username IS NULL OR repo_analysis_consent",
            name="accounts_require_consent",
        ),
        # RF-F1-01: "not applicable" exactly when no account was given.
        CheckConstraint(
            "(github_username IS NULL) = (analysis_status = 'not_applicable')",
            name="analysis_not_applicable_without_accounts",
        ),
        CheckConstraint(
            "(analysis_status = 'failed') = (analysis_error IS NOT NULL)",
            name="analysis_error_only_when_failed",
        ),
        CheckConstraint(
            "fit_score IS NULL OR fit_score BETWEEN 0 AND 100", name="fit_score_range"
        ),
        # RF-F6-01: a rejection needs at least one reason from the closed list.
        CheckConstraint(
            f"rejection_reasons <@ ARRAY[{_REJECTION_REASON_VALUES}]::varchar[]",
            name="rejection_reasons_values",
        ),
        CheckConstraint(
            "(stage = 'rejected') = (cardinality(rejection_reasons) > 0)",
            name="rejected_has_reasons",
        ),
        # RF-F6-04: published feedback belongs to a rejected application.
        CheckConstraint(
            "feedback_published_at IS NULL "
            "OR (stage = 'rejected' AND feedback_text IS NOT NULL)",
            name="published_feedback_requires_text",
        ),
        # Spec 003 §13.1: ownership can only be verified for a given account.
        CheckConstraint(
            "github_ownership_verified_at IS NULL OR github_username IS NOT NULL",
            name="github_ownership_requires_username",
        ),
        # RF-B-09 / RF-F3-03: list by opening, best fit first.
        Index(
            "ix_applications_job_opening_id_fit_score",
            "job_opening_id",
            text("fit_score DESC NULLS LAST"),
        ),
        # Spec 004 §15 (M-37): only_covering_required_skills combined with best_fit.
        Index(
            "ix_applications_job_opening_id_covers_fit",
            "job_opening_id",
            "covers_all_required_skills",
            text("fit_score DESC NULLS LAST"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, server_default=text("gen_random_uuid()")
    )
    job_opening_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("job_openings.id", ondelete="RESTRICT")
    )

    # Candidate data (never sent to the LLM, never logged: RNF-BE-08, RNF-BE-29).
    candidate_name: Mapped[str] = mapped_column(String(100))
    candidate_email: Mapped[str] = mapped_column(String(254))
    github_username: Mapped[str | None] = mapped_column(String(39))
    repo_analysis_consent: Mapped[bool] = mapped_column(
        Boolean, server_default=text("false")
    )
    preferred_language: Mapped[PreferredLanguage] = mapped_column(
        string_enum(PreferredLanguage, "preferred_language")
    )

    stage: Mapped[ApplicationStage] = mapped_column(
        string_enum(ApplicationStage, "stage"),
        server_default=ApplicationStage.RECEIVED.value,
    )
    tracking_token_hash: Mapped[str] = mapped_column(String(64), unique=True)

    # F1 analysis.
    analysis_status: Mapped[AnalysisStatus] = mapped_column(
        string_enum(AnalysisStatus, "analysis_status")
    )
    analysis_error: Mapped[AnalysisError | None] = mapped_column(
        string_enum(AnalysisError, "analysis_error")
    )
    analysis_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    analysis_finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    analysis_attempts: Mapped[int] = mapped_column(
        server_default=text("0")
    )  # spec 003 §6.2
    profile_summary: Mapped[str | None] = mapped_column(Text)  # RF-F1-05 (D)

    # Spec 003: proof that the candidate owns the GitHub account (RF-F1-06).
    ownership_challenge_code: Mapped[str] = mapped_column(
        String(16), server_default=text(_OWNERSHIP_CODE_DEFAULT)
    )
    github_ownership_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    # F3 cache: recomputed from requirements + evidence (RF-F3-01).
    fit_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    covers_all_required_skills: Mapped[bool | None] = mapped_column(Boolean)
    fit_computed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # F6 rejection and feedback.
    rejection_reasons: Mapped[list[str]] = mapped_column(
        ARRAY(String(40)), server_default=text("'{}'")
    )
    rejection_internal_note: Mapped[str | None] = mapped_column(String(2000))
    feedback_text: Mapped[str | None] = mapped_column(Text)
    feedback_published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    # Spec 005 section 6. Plain strings, no CHECK (R-05, R-06): a new value
    # needs no migration.
    rejected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    feedback_source: Mapped[str | None] = mapped_column(String(20))
    feedback_fallback_reason: Mapped[str | None] = mapped_column(String(30))
    feedback_generated_without_analysis: Mapped[bool] = mapped_column(
        Boolean, server_default=text("false")
    )
    feedback_learning_path_shortened: Mapped[bool] = mapped_column(
        Boolean, server_default=text("false")
    )
    feedback_edited: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    feedback_generated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    # Spec 005 plan P-25: the database clock, loaded with ``func.now()`` in the
    # same statement as the row (``with_expression``). Not a column.
    database_now: Mapped[datetime | None] = query_expression()

    job_opening: Mapped[JobOpening] = relationship(lazy="raise")
    skill_evidence: Mapped[list["SkillEvidence"]] = relationship(  # noqa: F821
        back_populates="application",
        cascade="all, delete-orphan",
        lazy="raise",
    )
