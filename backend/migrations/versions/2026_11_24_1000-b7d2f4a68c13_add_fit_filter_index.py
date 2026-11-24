"""add fit filter index

Spec 004 (explainable matching) §15 (M-37): composite index for the filter
``only_covering_required_skills`` combined with the best_fit order
(CA-F3-03-08). It does not replace ``ix_applications_job_opening_id_fit_score``,
which still serves the list without the filter.

No column changes, so the deploy rule of data-model §5 is not affected. Not
created CONCURRENTLY: the table is small, same as the existing fit_score index.

Revision ID: b7d2f4a68c13
Revises: a3c5e7f19b24
Create Date: 2026-11-24 10:00:00.000000+00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b7d2f4a68c13"
down_revision: str | Sequence[str] | None = "a3c5e7f19b24"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

INDEX_NAME = "ix_applications_job_opening_id_covers_fit"


def upgrade() -> None:
    op.create_index(
        INDEX_NAME,
        "applications",
        [
            "job_opening_id",
            "covers_all_required_skills",
            sa.literal_column("fit_score DESC NULLS LAST"),
        ],
    )


def downgrade() -> None:
    op.drop_index(INDEX_NAME, table_name="applications")
