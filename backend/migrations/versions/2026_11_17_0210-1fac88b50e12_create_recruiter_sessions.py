"""create recruiter sessions

Open recruiter sessions (RF-B-01, CA-B-01-04, CA-B-01-06): only the SHA-256
of the opaque session token is stored; logging out deletes the row.

Follows the rule of data-model.md §4: the new table gets Row Level Security
with no policies, and the Supabase Data API roles lose any privilege on it
(only if those roles exist, so it also runs on Docker and in CI).

Revision ID: 1fac88b50e12
Revises: 64185226bddd
Create Date: 2026-11-17 02:10:10.073641+00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "1fac88b50e12"
down_revision: str | Sequence[str] | None = "64185226bddd"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_SUPABASE_ROLES_EXIST = (
    "EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') "
    "AND EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated')"
)


def upgrade() -> None:
    op.create_table(
        "recruiter_sessions",
        sa.Column(
            "id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("recruiter_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "token_hash ~ '^[0-9a-f]{64}$'",
            name=op.f("ck_recruiter_sessions_token_hash_format"),
        ),
        sa.ForeignKeyConstraint(
            ["recruiter_id"],
            ["recruiters.id"],
            name=op.f("fk_recruiter_sessions_recruiter_id_recruiters"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_recruiter_sessions")),
        sa.UniqueConstraint(
            "token_hash", name=op.f("uq_recruiter_sessions_token_hash")
        ),
    )
    op.create_index(
        op.f("ix_recruiter_sessions_recruiter_id"),
        "recruiter_sessions",
        ["recruiter_id"],
        unique=False,
    )

    op.execute("ALTER TABLE public.recruiter_sessions ENABLE ROW LEVEL SECURITY")
    op.execute(
        f"""
        DO $$
        BEGIN
            IF {_SUPABASE_ROLES_EXIST} THEN
                REVOKE ALL ON public.recruiter_sessions FROM anon, authenticated;
            END IF;
        END
        $$;
        """
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_recruiter_sessions_recruiter_id"), table_name="recruiter_sessions"
    )
    op.drop_table("recruiter_sessions")
