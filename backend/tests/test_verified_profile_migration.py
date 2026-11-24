"""Migration and model of the verified-profile columns (T-BE-00.01).

Tests that run ``downgrade`` use a scratch database created next to the test
one (``<name>_mig``) and dropped afterwards: the session database
(``migrated_database``) is shared by every other test and never leaves ``head``.
Alembic runs its own event loop, so those tests are synchronous and query the
scratch database with ``asyncio.run``.
"""

import asyncio
import re

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect as sa_inspect
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.models import Application
from tests.conftest import BACKEND_DIR
from tests.helpers import add_application, published_opening

PREVIOUS_REVISION = "d968fa97e96f"
CODE_FORMAT = re.compile(r"^[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{2}$")
NEW_COLUMNS = {
    "ownership_challenge_code",
    "github_ownership_verified_at",
    "analysis_attempts",
}
CHECK_NAME = "ck_applications_github_ownership_requires_username"

# Like the INSERT of spec 002: it does not name the new columns.
OLD_STYLE_INSERT = (
    "INSERT INTO applications (job_opening_id, candidate_name, candidate_email,"
    " repo_analysis_consent, preferred_language, tracking_token_hash,"
    " analysis_status) SELECT gen_random_uuid(), 'n', 'n' || g || '@example.com',"
    " false, 'es', md5(random()::text) || md5(random()::text), 'not_applicable' FROM generate_series(1, {n}) g"
)


def run_sql(url, statement, **params):
    """Run one statement in its own transaction (FKs off); return the rows."""

    async def go():
        engine = create_async_engine(url, poolclass=NullPool)
        try:
            async with engine.begin() as connection:
                await connection.execute(
                    text("SET LOCAL session_replication_role = replica")
                )
                result = await connection.execute(text(statement), params)
                return result.all() if result.returns_rows else []
        finally:
            await engine.dispose()

    return asyncio.run(go())


def admin_sql(url, statement):
    async def go():
        engine = create_async_engine(
            make_url(url).set(database="postgres"),
            poolclass=NullPool,
            isolation_level="AUTOCOMMIT",
        )
        try:
            async with engine.connect() as connection:
                await connection.execute(text(statement))
        finally:
            await engine.dispose()

    asyncio.run(go())


@pytest.fixture
def scratch_url(test_database_url, monkeypatch):
    """An empty database at ``base``; ``DATABASE_URL`` points to it (Alembic)."""
    url = make_url(test_database_url)
    name = f"{url.database}_mig"
    admin_sql(test_database_url, f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
    admin_sql(test_database_url, f'CREATE DATABASE "{name}"')
    scratch = url.set(database=name).render_as_string(hide_password=False)
    monkeypatch.setenv("DATABASE_URL", scratch)
    yield scratch
    admin_sql(test_database_url, f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')


def migrate(action, revision):
    getattr(command, action)(Config(BACKEND_DIR / "alembic.ini"), revision)


def application_columns(url):
    rows = run_sql(
        url,
        "SELECT column_name FROM information_schema.columns"
        " WHERE table_name = 'applications'",
    )
    return {row[0] for row in rows}


def codes(url):
    return [
        row[0]
        for row in run_sql(
            url, "SELECT ownership_challenge_code FROM applications ORDER BY id"
        )
    ]


def test_rows_created_before_the_upgrade_get_distinct_codes(scratch_url):
    # CA-API-40, CA-F1-06-01 (format); spec 003 §13.1, §8.1
    migrate("upgrade", PREVIOUS_REVISION)
    run_sql(scratch_url, OLD_STYLE_INSERT.format(n=25))

    migrate("upgrade", "head")

    found = codes(scratch_url)
    assert len(found) == 25
    assert all(CODE_FORMAT.match(code) for code in found)
    assert len(set(found)) == 25
    assert not any("nexotech" in code for code in found)
    attempts = run_sql(
        scratch_url, "SELECT DISTINCT analysis_attempts FROM applications"
    )
    assert attempts == [(0,)]
    verified = run_sql(
        scratch_url, "SELECT DISTINCT github_ownership_verified_at FROM applications"
    )
    assert verified == [(None,)]


def test_sql_insert_without_the_new_columns_gets_a_code(scratch_url):
    # CA-API-40 (the code of 002 inserts without knowing the new columns)
    migrate("upgrade", "head")

    run_sql(scratch_url, OLD_STYLE_INSERT.format(n=3))

    found = codes(scratch_url)
    assert len(found) == 3
    assert all(CODE_FORMAT.match(code) for code in found)
    assert len(set(found)) == 3
    attempts = run_sql(
        scratch_url, "SELECT DISTINCT analysis_attempts FROM applications"
    )
    assert attempts == [(0,)]


def test_upgrade_downgrade_upgrade_works(scratch_url):
    # CA-API-40; plan §10 "Migración"
    migrate("upgrade", PREVIOUS_REVISION)
    run_sql(scratch_url, OLD_STYLE_INSERT.format(n=2))
    migrate("upgrade", "head")
    assert NEW_COLUMNS <= application_columns(scratch_url)

    migrate("downgrade", PREVIOUS_REVISION)

    assert not NEW_COLUMNS & application_columns(scratch_url)
    constraints = run_sql(
        scratch_url,
        "SELECT conname FROM pg_constraint WHERE conname = :name",
        name=CHECK_NAME,
    )
    assert constraints == []

    migrate("upgrade", "head")

    assert NEW_COLUMNS <= application_columns(scratch_url)
    found = codes(scratch_url)
    assert len(found) == 2
    assert all(CODE_FORMAT.match(code) for code in found)


def test_new_columns_have_the_declared_types_and_nullability(scratch_url):
    # spec 003 §13.1, plan §7.1
    migrate("upgrade", "head")

    rows = run_sql(
        scratch_url,
        "SELECT column_name, data_type, character_maximum_length, is_nullable,"
        " column_default FROM information_schema.columns"
        " WHERE table_name = 'applications' AND column_name = ANY(:names)",
        names=sorted(NEW_COLUMNS),
    )
    columns = {row[0]: row[1:] for row in rows}
    code = columns["ownership_challenge_code"]
    assert code[:3] == ("character varying", 16, "NO")
    assert code[3] is not None  # server default
    assert columns["github_ownership_verified_at"][:3] == (
        "timestamp with time zone",
        None,
        "YES",
    )
    attempts = columns["analysis_attempts"]
    assert (attempts[0], attempts[2]) == ("integer", "NO")
    assert attempts[3] == "0"


def test_check_rejects_ownership_verified_without_a_github_username(scratch_url):
    # spec 003 §13.1: ck_applications_github_ownership_requires_username
    migrate("upgrade", "head")
    statement = (
        "INSERT INTO applications (job_opening_id, candidate_name, candidate_email,"
        " repo_analysis_consent, preferred_language, tracking_token_hash,"
        " analysis_status, github_username, github_ownership_verified_at)"
        " VALUES (gen_random_uuid(), 'n', 'n@example.com', {consent}, 'es',"
        " repeat('a', 64), '{status}', {username}, now())"
    )

    with pytest.raises(IntegrityError) as error:
        run_sql(
            scratch_url,
            statement.format(consent="false", status="not_applicable", username="NULL"),
        )
    assert error.value.orig.orig.constraint_name == CHECK_NAME
    assert codes(scratch_url) == []

    # with a username the same value is accepted
    run_sql(
        scratch_url,
        statement.format(consent="true", status="pending", username="'octocat'"),
    )
    assert len(codes(scratch_url)) == 1


async def test_orm_application_has_its_code_after_flush(db_session, recruiter, skills):
    # CA-API-40; plan P-09 (eager_defaults: the code comes with the INSERT)
    opening = await published_opening(db_session, recruiter, skills)

    application = await add_application(db_session, opening.id)

    loaded = sa_inspect(application).dict
    assert "ownership_challenge_code" in loaded
    assert "analysis_attempts" in loaded
    assert CODE_FORMAT.match(application.ownership_challenge_code)
    assert application.analysis_attempts == 0
    assert application.github_ownership_verified_at is None


async def test_orm_applications_get_different_codes(db_session, recruiter, skills):
    # CA-API-40
    opening = await published_opening(db_session, recruiter, skills)

    first = await add_application(db_session, opening.id, "a@example.com")
    second = await add_application(db_session, opening.id, "b@example.com")

    assert first.ownership_challenge_code != second.ownership_challenge_code


def test_model_declares_server_defaults_and_eager_defaults():
    # plan P-09: server_default (not a Python default) and eager_defaults
    table = Application.__table__
    for name in NEW_COLUMNS - {"github_ownership_verified_at"}:
        assert table.c[name].server_default is not None
        assert table.c[name].default is None
    assert table.c["github_ownership_verified_at"].nullable is True
    assert Application.__mapper__.eager_defaults is True
