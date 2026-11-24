"""add verified profile columns

Spec 003 (verified profile): the ownership challenge code, the date the
GitHub account was verified and the analysis attempt counter.

The code has a database default (plan P-09) so the previous version, which
inserts into ``applications`` without naming it, keeps working during the
deploy and in a rollback (H-01). ``gen_random_uuid()`` is evaluated once per
row, so existing rows also get distinct codes. Shape: ``xxxx-xxxx-xx`` in hex.

Revision ID: a3c5e7f19b24
Revises: d968fa97e96f
Create Date: 2026-11-23 19:00:00.000000+00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a3c5e7f19b24"
down_revision: str | Sequence[str] | None = "d968fa97e96f"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OWNERSHIP_CHECK = "github_ownership_requires_username"
CODE_DEFAULT = (
    "regexp_replace(substr(md5(gen_random_uuid()::text), 1, 10),"
    " '^(.{4})(.{4})(.{2})$', '\\1-\\2-\\3')"
)


def upgrade() -> None:
    op.add_column(
        "applications",
        sa.Column(
            "ownership_challenge_code",
            sa.String(length=16),
            server_default=sa.text(CODE_DEFAULT),
            nullable=False,
        ),
    )
    op.add_column(
        "applications",
        sa.Column(
            "github_ownership_verified_at", sa.DateTime(timezone=True), nullable=True
        ),
    )
    op.add_column(
        "applications",
        sa.Column(
            "analysis_attempts",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
    )
    op.create_check_constraint(
        op.f(f"ck_applications_{OWNERSHIP_CHECK}"),
        "applications",
        "github_ownership_verified_at IS NULL OR github_username IS NOT NULL",
    )


def downgrade() -> None:
    op.drop_constraint(op.f(f"ck_applications_{OWNERSHIP_CHECK}"), "applications")
    op.drop_column("applications", "analysis_attempts")
    op.drop_column("applications", "github_ownership_verified_at")
    op.drop_column("applications", "ownership_challenge_code")
