"""Migration and model of the combined fit-filter index (T-BE-00.02).

Same scratch-database approach as ``test_verified_profile_migration``: the
session database stays at ``head``. The "models match the database" check
(``alembic check``) already lives in ``test_db.py`` and fails by itself once the
model and the migration disagree, so it is not duplicated here.
"""

from app.models import Application
from tests.test_verified_profile_migration import (  # noqa: F401  (fixtures)
    admin_sql,
    migrate,
    run_sql,
    scratch_url,
)

PREVIOUS_REVISION = "a3c5e7f19b24"  # last migration of spec 003
INDEX_NAME = "ix_applications_job_opening_id_covers_fit"
OLD_INDEX_NAME = "ix_applications_job_opening_id_fit_score"


def index_definition(url, name=INDEX_NAME):
    rows = run_sql(
        url,
        "SELECT indexdef FROM pg_indexes"
        " WHERE tablename = 'applications' AND indexname = :name",
        name=name,
    )
    return rows[0][0] if rows else None


def test_upgrade_creates_the_combined_filter_index(scratch_url):  # noqa: F811
    # CA-F3-03-08; spec 004 §15 (M-37), plan §7.1
    migrate("upgrade", "head")

    definition = index_definition(scratch_url)
    assert definition is not None
    assert (
        "(job_opening_id, covers_all_required_skills, fit_score DESC NULLS LAST)"
        in definition
    )
    assert "UNIQUE" not in definition
    # the index of spec 002 stays
    assert index_definition(scratch_url, OLD_INDEX_NAME) is not None


def test_upgrade_downgrade_upgrade_drops_and_recreates_the_index(scratch_url):  # noqa: F811
    # CA-F3-03-08; plan §7.1 (downgrade drops it)
    migrate("upgrade", "head")
    assert index_definition(scratch_url) is not None

    migrate("downgrade", PREVIOUS_REVISION)

    assert index_definition(scratch_url) is None
    assert index_definition(scratch_url, OLD_INDEX_NAME) is not None

    migrate("upgrade", "head")

    assert index_definition(scratch_url) is not None


def test_new_migration_revises_the_last_one_of_spec_003():
    # plan §7.1: it hangs from a3c5e7f19b24 (the single head is fixed in
    # test_db.py::test_migrations_have_a_single_head)
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    from tests.conftest import BACKEND_DIR

    script = ScriptDirectory.from_config(Config(BACKEND_DIR / "alembic.ini"))
    revision = script.get_revision("b7d2f4a68c13")
    assert revision.down_revision == PREVIOUS_REVISION
    assert "fit filter index" in revision.doc


def test_model_declares_the_combined_filter_index():
    # CA-F3-03-08; plan §7.1: next to ix_applications_job_opening_id_fit_score
    indexes = {index.name: index for index in Application.__table__.indexes}
    assert OLD_INDEX_NAME in indexes
    assert INDEX_NAME in indexes
    index = indexes[INDEX_NAME]
    assert [str(expression) for expression in index.expressions] == [
        "applications.job_opening_id",
        "applications.covers_all_required_skills",
        "fit_score DESC NULLS LAST",
    ]
    assert index.unique is False
