import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.enums import (
    JobOpeningStatus,
    RequirementType,
    SeniorityLevel,
    WorkMode,
    string_enum,
)
from app.models.skill import Skill


class JobOpening(TimestampMixin, Base):
    """Vacancy. Lifecycle: draft -> published -> closed (RF-B-03, RF-B-04).

    "At least one required skill" is a business rule enforced by the service
    layer when saving; it cannot be expressed as a single-row CHECK.
    """

    __tablename__ = "job_openings"
    __table_args__ = (
        CheckConstraint(
            "status = 'draft' OR published_at IS NOT NULL",
            name="published_or_closed_has_published_at",
        ),
        CheckConstraint(
            "(status = 'closed') = (closed_at IS NOT NULL)",
            name="closed_at_only_when_closed",
        ),
        # Landing: published openings, newest first (RF-B-05).
        Index(
            "ix_job_openings_status_published_at",
            "status",
            text("published_at DESC"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, server_default=text("gen_random_uuid()")
    )
    title: Mapped[str] = mapped_column(String(150))
    description: Mapped[str] = mapped_column(String(5000))
    seniority_level: Mapped[SeniorityLevel] = mapped_column(
        string_enum(SeniorityLevel, "seniority_level")
    )
    work_mode: Mapped[WorkMode] = mapped_column(string_enum(WorkMode, "work_mode"))
    location: Mapped[str | None] = mapped_column(String(120))
    status: Mapped[JobOpeningStatus] = mapped_column(
        string_enum(JobOpeningStatus, "status"),
        server_default=JobOpeningStatus.DRAFT.value,
    )
    created_by_recruiter_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("recruiters.id", ondelete="RESTRICT"), index=True
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # lazy="raise": with async SQLAlchemy an implicit lazy load is a bug;
    # load explicitly with selectinload().
    requirements: Mapped[list["JobOpeningRequirement"]] = relationship(
        back_populates="job_opening",
        cascade="all, delete-orphan",
        lazy="raise",
    )


class JobOpeningRequirement(Base):
    """N:M between job openings and catalog skills, marked required or preferred."""

    __tablename__ = "job_opening_requirements"

    job_opening_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("job_openings.id", ondelete="CASCADE"), primary_key=True
    )
    skill_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("skills.id", ondelete="RESTRICT"), primary_key=True, index=True
    )
    requirement_type: Mapped[RequirementType] = mapped_column(
        string_enum(RequirementType, "requirement_type")
    )

    job_opening: Mapped[JobOpening] = relationship(
        back_populates="requirements", lazy="raise"
    )
    skill: Mapped[Skill] = relationship(lazy="raise")
