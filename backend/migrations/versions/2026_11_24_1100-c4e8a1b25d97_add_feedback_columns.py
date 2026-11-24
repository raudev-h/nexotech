"""add feedback columns

Spec 005 section 6 (feedback): rejection date, how the feedback draft was
produced and its quality flags. ``feedback_source`` and
``feedback_fallback_reason`` are plain varchar with no CHECK (R-05, R-06) so a
future value needs no migration. The three flags default to false at database
level so code that inserts without naming them keeps working.

``rejected_at`` is backfilled from ``updated_at`` for rows already rejected
(raw SQL: no ``onupdate``, ``updated_at`` is not touched).

Revision ID: c4e8a1b25d97
Revises: b7d2f4a68c13
Create Date: 2026-11-24 11:00:00.000000+00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c4e8a1b25d97"
down_revision: str | Sequence[str] | None = "b7d2f4a68c13"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

BOOLEAN_FLAGS = (
    "feedback_generated_without_analysis",
    "feedback_learning_path_shortened",
    "feedback_edited",
)


def upgrade() -> None:
    op.add_column(
        "applications",
        sa.Column("rejected_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "applications",
        sa.Column("feedback_source", sa.String(length=20), nullable=True),
    )
    op.add_column(
        "applications",
        sa.Column("feedback_fallback_reason", sa.String(length=30), nullable=True),
    )
    for name in BOOLEAN_FLAGS:
        op.add_column(
            "applications",
            sa.Column(
                name, sa.Boolean(), server_default=sa.text("false"), nullable=False
            ),
        )
    op.add_column(
        "applications",
        sa.Column("feedback_generated_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.execute(
        "UPDATE applications SET rejected_at = updated_at WHERE stage = 'rejected'"
    )


def downgrade() -> None:
    op.drop_column("applications", "feedback_generated_at")
    for name in reversed(BOOLEAN_FLAGS):
        op.drop_column("applications", name)
    op.drop_column("applications", "feedback_fallback_reason")
    op.drop_column("applications", "feedback_source")
    op.drop_column("applications", "rejected_at")
