import uuid

from sqlalchemy import Boolean, CheckConstraint, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class Recruiter(TimestampMixin, Base):
    """Avangenio/Yarey staff member. Accounts are created by script or seed (RF-B-01)."""

    __tablename__ = "recruiters"
    __table_args__ = (
        CheckConstraint("email = lower(email)", name="email_is_lowercase"),
        # RNF-BE-03: only slow password hashes are accepted.
        CheckConstraint(
            "password_hash LIKE '$argon2id$%' OR password_hash LIKE '$2b$%'",
            name="password_hash_is_slow_hash",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, server_default=text("gen_random_uuid()")
    )
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(100))
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
