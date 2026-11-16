import uuid
from typing import Any

from sqlalchemy import CheckConstraint, String, text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin
from app.models.enums import SkillCategory, string_enum


class Skill(TimestampMixin, Base):
    """Closed skill catalog, loaded from seed data (RF-B-02).

    ``detection_aliases`` are the lowercase tokens F1 looks for in languages,
    dependency files and config files (e.g. ``fastapi``, ``fastapi[standard]``).

    ``learning_resources`` is a JSON array of 1-3 objects used by F6:
    ``{"title": str, "url": str, "language": "es" | "en"}``.
    Its shape is validated by Pydantic; the database only checks the length.
    """

    __tablename__ = "skills"
    __table_args__ = (
        CheckConstraint("slug ~ '^[a-z0-9][a-z0-9-]*$'", name="slug_format"),
        CheckConstraint(
            "jsonb_typeof(learning_resources) = 'array' "
            "AND jsonb_array_length(learning_resources) BETWEEN 1 AND 3",
            name="learning_resources_has_1_to_3_items",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, server_default=text("gen_random_uuid()")
    )
    slug: Mapped[str] = mapped_column(String(60), unique=True)
    name: Mapped[str] = mapped_column(String(60), unique=True)
    category: Mapped[SkillCategory] = mapped_column(
        string_enum(SkillCategory, "category")
    )
    detection_aliases: Mapped[list[str]] = mapped_column(
        ARRAY(String(80)), server_default=text("'{}'")
    )
    learning_resources: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
