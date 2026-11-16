"""lock down supabase api roles

RNF-BE-07: only the backend touches the database. On Supabase the Data API
roles ``anon`` and ``authenticated`` get privileges on every new table in
``public`` by default, so this migration:

1. Enables Row Level Security on every MVP table, with no policies. The
   backend connects as the table owner, which bypasses RLS; any other role
   sees nothing. This also clears the "RLS disabled" security advisor.
2. Revokes the privileges of ``anon`` and ``authenticated`` on those tables
   and removes the default privileges for tables created in the future.

Steps that name Supabase roles run only if those roles exist, so the same
migration works on the local Docker Postgres and in CI.

Revision ID: 64185226bddd
Revises: c79478762e23
Create Date: 2026-11-16 20:41:52.912016+00:00

"""

from collections.abc import Sequence

from alembic import op

revision: str = "64185226bddd"
down_revision: str | Sequence[str] | None = "c79478762e23"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

MVP_TABLES = (
    "recruiters",
    "skills",
    "job_openings",
    "job_opening_requirements",
    "applications",
    "skill_evidence",
    # Created by Alembic itself before this migration, so it may have
    # inherited the Supabase default grants.
    "alembic_version",
)

_SUPABASE_ROLES_EXIST = (
    "EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') "
    "AND EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated')"
)


def upgrade() -> None:
    for table_name in MVP_TABLES:
        op.execute(f"ALTER TABLE public.{table_name} ENABLE ROW LEVEL SECURITY")

    table_list = ", ".join(f"public.{table_name}" for table_name in MVP_TABLES)
    op.execute(
        f"""
        DO $$
        BEGIN
            IF {_SUPABASE_ROLES_EXIST} THEN
                REVOKE ALL ON {table_list} FROM anon, authenticated;
                ALTER DEFAULT PRIVILEGES IN SCHEMA public
                    REVOKE ALL ON TABLES FROM anon, authenticated;
                ALTER DEFAULT PRIVILEGES IN SCHEMA public
                    REVOKE ALL ON SEQUENCES FROM anon, authenticated;
                ALTER DEFAULT PRIVILEGES IN SCHEMA public
                    REVOKE ALL ON FUNCTIONS FROM anon, authenticated;
            END IF;
        END
        $$;
        """
    )


def downgrade() -> None:
    table_list = ", ".join(f"public.{table_name}" for table_name in MVP_TABLES)
    op.execute(
        f"""
        DO $$
        BEGIN
            IF {_SUPABASE_ROLES_EXIST} THEN
                ALTER DEFAULT PRIVILEGES IN SCHEMA public
                    GRANT ALL ON TABLES TO anon, authenticated;
                ALTER DEFAULT PRIVILEGES IN SCHEMA public
                    GRANT ALL ON SEQUENCES TO anon, authenticated;
                ALTER DEFAULT PRIVILEGES IN SCHEMA public
                    GRANT ALL ON FUNCTIONS TO anon, authenticated;
                GRANT ALL ON {table_list} TO anon, authenticated;
            END IF;
        END
        $$;
        """
    )

    for table_name in MVP_TABLES:
        op.execute(f"ALTER TABLE public.{table_name} DISABLE ROW LEVEL SECURITY")
