"""Migration and model of the feedback columns (T-BE-00.02, spec 005 §6).

Covers R-05/R-06 (plain varchar columns, no CHECK), the ``rejected_at`` backfill
and RF-F6-05.3 (``feedback_overdue`` needs ``rejected_at``). Same approach as
``test_verified_profile_migration.py``: tests that run ``downgrade`` use a scratch
database (``<name>_mig``); Alembic runs its own loop, so they are synchronous.
"""

from datetime import UTC, datetime

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import String

from app.models import Application
from tests.conftest import BACKEND_DIR
from tests.test_verified_profile_migration import (  # noqa: F401 (fixture)
    OLD_STYLE_INSERT,
    application_columns,
    migrate,
    run_sql,
    scratch_url,
)

PREVIOUS_REVISION = "b7d2f4a68c13"
NEW_COLUMNS = {
    "rejected_at",
    "feedback_source",
    "feedback_fallback_reason",
    "feedback_generated_without_analysis",
    "feedback_learning_path_shortened",
    "feedback_generated_at",
    "feedback_edited",
}
BOOLEANS = {
    "feedback_generated_without_analysis",
    "feedback_learning_path_shortened",
    "feedback_edited",
}
UPDATED_AT = "2026-01-15 10:30:00+00"

ROW = (
    "INSERT INTO applications (job_opening_id, candidate_name, candidate_email,"
    " repo_analysis_consent, preferred_language, tracking_token_hash,"
    " analysis_status, stage, rejection_reasons, updated_at)"
    " VALUES (gen_random_uuid(), 'n', '{email}', false, 'es', repeat('{h}', 64),"
    " 'not_applicable', '{stage}', {reasons}, '" + UPDATED_AT + "')"
)


def insert_row(url, stage):
    reasons = "ARRAY['other']::varchar[]" if stage == "rejected" else "'{}'"
    run_sql(
        url,
        ROW.format(
            email=f"{stage}@example.com",
            h="a" if stage == "rejected" else "b",
            stage=stage,
            reasons=reasons,
        ),
    )


def check_constraints(url):
    rows = run_sql(
        url,
        "SELECT conname FROM pg_constraint"
        " WHERE conrelid = 'applications'::regclass AND contype = 'c'",
    )
    return {row[0] for row in rows}


def test_upgrade_adds_the_seven_columns_with_their_types(scratch_url):  # noqa: F811
    # spec 005 §6; plan §7.1
    migrate("upgrade", PREVIOUS_REVISION)
    assert not NEW_COLUMNS & application_columns(scratch_url)

    migrate("upgrade", "head")

    rows = run_sql(
        scratch_url,
        "SELECT column_name, data_type, is_nullable, column_default"
        " FROM information_schema.columns"
        " WHERE table_name = 'applications' AND column_name = ANY(:names)",
        names=sorted(NEW_COLUMNS),
    )
    columns = {row[0]: row[1:] for row in rows}
    assert set(columns) == NEW_COLUMNS
    for name in ("rejected_at", "feedback_generated_at"):
        assert columns[name][:2] == ("timestamp with time zone", "YES")
        assert columns[name][2] is None
    for name in ("feedback_source", "feedback_fallback_reason"):
        assert columns[name][:2] == ("character varying", "YES")
        assert columns[name][2] is None
    for name in BOOLEANS:
        assert columns[name][:2] == ("boolean", "NO")
        assert columns[name][2] == "false"


def test_upgrade_adds_no_check_constraint_to_applications(scratch_url):  # noqa: F811
    # spec 005 §6 (R-05, R-06: no CHECK); plan P-27
    migrate("upgrade", PREVIOUS_REVISION)
    before = check_constraints(scratch_url)

    migrate("upgrade", "head")

    assert check_constraints(scratch_url) == before


def test_free_text_values_are_accepted_in_source_and_reason(scratch_url):  # noqa: F811
    # spec 005 §6 (R-05, R-06): without CHECK a future value needs no migration
    migrate("upgrade", "head")
    run_sql(scratch_url, OLD_STYLE_INSERT.format(n=1))

    run_sql(
        scratch_url,
        "UPDATE applications SET feedback_source = 'future_source',"
        " feedback_fallback_reason = 'future_reason'",
    )

    assert run_sql(
        scratch_url,
        "SELECT feedback_source, feedback_fallback_reason FROM applications",
    ) == [("future_source", "future_reason")]


def test_rejected_at_is_backfilled_only_for_rejected_rows(scratch_url):  # noqa: F811
    # spec 005 §6; RF-F6-05.3 (the overdue rule needs rejected_at)
    migrate("upgrade", PREVIOUS_REVISION)
    insert_row(scratch_url, "rejected")
    insert_row(scratch_url, "in_review")

    migrate("upgrade", "head")

    rows = run_sql(
        scratch_url,
        "SELECT stage, rejected_at = updated_at, rejected_at IS NULL,"
        " updated_at = :updated FROM applications ORDER BY stage",
        updated=datetime(2026, 1, 15, 10, 30, tzinfo=UTC),
    )
    # the backfill must not touch updated_at either
    assert rows == [("in_review", None, True, True), ("rejected", True, False, True)]


def test_rows_created_before_the_upgrade_get_the_defaults(scratch_url):  # noqa: F811
    # spec 005 §6; data-model §5 (existing rows stay valid)
    migrate("upgrade", PREVIOUS_REVISION)
    run_sql(scratch_url, OLD_STYLE_INSERT.format(n=3))

    migrate("upgrade", "head")

    rows = run_sql(
        scratch_url,
        "SELECT DISTINCT feedback_source, feedback_fallback_reason,"
        " feedback_generated_at, feedback_generated_without_analysis,"
        " feedback_learning_path_shortened, feedback_edited FROM applications",
    )
    assert rows == [(None, None, None, False, False, False)]


def test_insert_without_the_new_columns_gets_the_defaults(scratch_url):  # noqa: F811
    # spec 005 §6; data-model §5: code of 004 keeps inserting
    migrate("upgrade", "head")

    run_sql(scratch_url, OLD_STYLE_INSERT.format(n=2))

    rows = run_sql(
        scratch_url,
        "SELECT rejected_at, feedback_source, feedback_fallback_reason,"
        " feedback_generated_at, feedback_generated_without_analysis,"
        " feedback_learning_path_shortened, feedback_edited FROM applications",
    )
    assert rows == [(None, None, None, None, False, False, False)] * 2


def test_upgrade_downgrade_upgrade_works(scratch_url):  # noqa: F811
    # spec 005 §6; plan §7.1 (downgrade drops the columns)
    migrate("upgrade", PREVIOUS_REVISION)
    insert_row(scratch_url, "rejected")
    migrate("upgrade", "head")
    assert NEW_COLUMNS <= application_columns(scratch_url)

    migrate("downgrade", PREVIOUS_REVISION)

    assert not NEW_COLUMNS & application_columns(scratch_url)
    assert run_sql(scratch_url, "SELECT count(*) FROM applications") == [(1,)]

    migrate("upgrade", "head")

    assert NEW_COLUMNS <= application_columns(scratch_url)
    rows = run_sql(scratch_url, "SELECT rejected_at = updated_at FROM applications")
    assert rows == [(True,)]


def test_alembic_check_is_clean_after_the_upgrade(scratch_url):  # noqa: F811
    # spec 005 §6; plan §7.1: the model declares what the migration creates
    migrate("upgrade", "head")

    command.check(Config(BACKEND_DIR / "alembic.ini"))  # raises on any difference


def test_model_declares_the_seven_feedback_attributes():
    # plan §7.1, P-27
    table = Application.__table__
    for name in NEW_COLUMNS:
        assert hasattr(Application, name), name
        assert name in table.c, name
    for name in ("rejected_at", "feedback_generated_at"):
        assert table.c[name].nullable is True
        assert table.c[name].type.timezone is True
    for name in BOOLEANS:
        assert table.c[name].nullable is False
        assert table.c[name].server_default is not None
        assert str(table.c[name].server_default.arg) == "false"


@pytest.mark.parametrize("name", ["feedback_source", "feedback_fallback_reason"])
def test_model_source_and_reason_are_plain_strings_without_check(name):
    # plan P-27: String, not string_enum (which would create a CHECK)
    column = Application.__table__.c[name]
    assert type(column.type) is String
    assert column.nullable is True
    assert not [
        constraint
        for constraint in Application.__table__.constraints
        if name in str(getattr(constraint, "sqltext", ""))
    ]
