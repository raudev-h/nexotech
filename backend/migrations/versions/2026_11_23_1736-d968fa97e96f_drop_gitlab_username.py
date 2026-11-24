"""drop gitlab username

GitLab left the MVP (spec 002 v0.5, plan §16.2): applications only take a
GitHub account. The two CHECKs that named ``gitlab_username`` now look only at
``github_username``, the column is dropped and ``skill_evidence.provider``
only accepts ``github``.

One step is enough (plan §16.2): the previous version in production is
``main``, which maps the column but never reads or writes ``applications``.

Rows with only a GitLab account become ``not_applicable`` and GitLab evidence
is deleted, so the new CHECKs hold. Production has none; local databases may.
``downgrade`` brings the column back empty: that data is not restored.

Revision ID: d968fa97e96f
Revises: 1fac88b50e12
Create Date: 2026-11-23 17:36:55.204958+00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d968fa97e96f"
down_revision: str | Sequence[str] | None = "1fac88b50e12"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CONSENT_CHECK = "accounts_require_consent"
NOT_APPLICABLE_CHECK = "analysis_not_applicable_without_accounts"
PROVIDER_CHECK = "provider"


def _drop_application_checks() -> None:
    op.drop_constraint(op.f(f"ck_applications_{CONSENT_CHECK}"), "applications")
    op.drop_constraint(op.f(f"ck_applications_{NOT_APPLICABLE_CHECK}"), "applications")


def _create_application_checks(
    consent_condition: str, not_applicable_condition: str
) -> None:
    op.create_check_constraint(
        op.f(f"ck_applications_{CONSENT_CHECK}"), "applications", consent_condition
    )
    op.create_check_constraint(
        op.f(f"ck_applications_{NOT_APPLICABLE_CHECK}"),
        "applications",
        not_applicable_condition,
    )


def _replace_provider_check(values: str) -> None:
    op.drop_constraint(op.f(f"ck_skill_evidence_{PROVIDER_CHECK}"), "skill_evidence")
    op.create_check_constraint(
        op.f(f"ck_skill_evidence_{PROVIDER_CHECK}"),
        "skill_evidence",
        f"provider IN ({values})",
    )


def upgrade() -> None:
    # The old CHECKs are dropped first: the rows fixed below violate them.
    _drop_application_checks()
    # Without its GitLab account, an application with only GitLab has no
    # account left: same state as one created without accounts (spec 002 §9.1).
    op.execute(
        "UPDATE applications SET analysis_status = 'not_applicable',"
        " analysis_error = NULL, analysis_started_at = NULL,"
        " analysis_finished_at = NULL, repo_analysis_consent = false"
        " WHERE github_username IS NULL AND gitlab_username IS NOT NULL"
    )
    op.execute("DELETE FROM skill_evidence WHERE provider = 'gitlab'")
    op.drop_column("applications", "gitlab_username")
    _create_application_checks(
        "github_username IS NULL OR repo_analysis_consent",
        "(github_username IS NULL) = (analysis_status = 'not_applicable')",
    )
    _replace_provider_check("'github'")


def downgrade() -> None:
    _drop_application_checks()
    op.add_column(
        "applications",
        sa.Column("gitlab_username", sa.String(length=255), nullable=True),
    )
    _create_application_checks(
        "(github_username IS NULL AND gitlab_username IS NULL) OR repo_analysis_consent",
        "(github_username IS NULL AND gitlab_username IS NULL)"
        " = (analysis_status = 'not_applicable')",
    )
    _replace_provider_check("'github', 'gitlab'")
