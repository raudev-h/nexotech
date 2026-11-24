import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.application import Application
from app.models.enums import CodeHostingProvider, EvidenceSource, string_enum
from app.models.skill import Skill


class SkillEvidence(Base):
    """One proof that a candidate has a skill (RF-F1-02, RF-F1-07).

    - ``detected``: found by F1 in one repo; one row per (repo, file).
      ``file_path`` is NULL when the proof is the repo language reported by the API.
    - ``declared``: chosen by the candidate in the form; no repo data.

    The evidence level (strong/weak, RF-F1-03) is not stored: it is a pure
    function of the detected rows (repo count + latest activity).
    """

    __tablename__ = "skill_evidence"
    __table_args__ = (
        CheckConstraint(
            "(source = 'detected') = ("
            "provider IS NOT NULL AND repository_full_name IS NOT NULL "
            "AND repository_url IS NOT NULL AND evidence_url IS NOT NULL)",
            name="detected_has_repository_data",
        ),
        CheckConstraint(
            "source = 'detected' OR (file_path IS NULL AND last_activity_at IS NULL)",
            name="declared_has_no_repository_data",
        ),
        # A skill is declared at most once per application.
        Index(
            "uq_skill_evidence_declared_once",
            "application_id",
            "skill_id",
            unique=True,
            postgresql_where=text("source = 'declared'"),
        ),
        # The same file in the same repo proves a skill only once.
        Index(
            "uq_skill_evidence_detected_once",
            "application_id",
            "skill_id",
            "repository_url",
            "file_path",
            unique=True,
            postgresql_where=text("source = 'detected'"),
            postgresql_nulls_not_distinct=True,
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, server_default=text("gen_random_uuid()")
    )
    application_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), index=True
    )
    skill_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("skills.id", ondelete="RESTRICT"), index=True
    )
    source: Mapped[EvidenceSource] = mapped_column(
        string_enum(EvidenceSource, "source")
    )
    provider: Mapped[CodeHostingProvider | None] = mapped_column(
        string_enum(CodeHostingProvider, "provider")
    )
    repository_full_name: Mapped[str | None] = mapped_column(String(255))
    repository_url: Mapped[str | None] = mapped_column(String(500))
    file_path: Mapped[str | None] = mapped_column(String(500))
    evidence_url: Mapped[str | None] = mapped_column(String(1000))
    last_activity_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()")
    )

    application: Mapped[Application] = relationship(
        back_populates="skill_evidence", lazy="raise"
    )
    skill: Mapped[Skill] = relationship(lazy="raise")
