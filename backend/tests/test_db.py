import asyncio
import logging
import traceback
from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import inspect, text
from sqlalchemy.exc import DBAPIError, IntegrityError

from app import models
from app.db.base import Base
from app.db.session import build_engine, dispose_engine, get_database_url, get_engine
from app.main import app as fastapi_app
from tests.helpers import asgi_client

BACKEND_DIR = Path(__file__).resolve().parent.parent

MVP_TABLES = {
    "recruiters",
    "skills",
    "job_openings",
    "job_opening_requirements",
    "applications",
    "skill_evidence",
    "recruiter_sessions",
}


@pytest.fixture
def clean_engine():
    get_engine.cache_clear()
    yield
    get_engine.cache_clear()


@pytest.mark.parametrize(
    "raw_url",
    ["postgresql://u:p@db:5432/n", "postgres://u:p@db:5432/n"],
)
def test_database_url_forces_asyncpg(monkeypatch, raw_url):
    monkeypatch.setenv("DATABASE_URL", raw_url)
    assert get_database_url() == "postgresql+asyncpg://u:p@db:5432/n"


def test_database_url_keeps_explicit_driver(monkeypatch):
    url = "postgresql+asyncpg://u:p@host:5432/n?ssl=require"
    monkeypatch.setenv("DATABASE_URL", url)
    assert get_database_url() == url


def test_database_url_is_required(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(RuntimeError):
        get_database_url()


def test_engine_is_shared(monkeypatch, clean_engine):
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@db:5432/n")
    assert get_engine() is get_engine()
    assert get_engine().dialect.driver == "asyncpg"


def test_dispose_without_engine_does_not_create_one(clean_engine):
    asyncio.run(dispose_engine())
    assert get_engine.cache_info().currsize == 0


def test_metadata_has_every_mvp_table():
    assert set(Base.metadata.tables) == MVP_TABLES


def test_relationships_resolve():
    for model_name in models.__all__:
        inspect(getattr(models, model_name)).relationships  # noqa: B018


def test_migrations_have_a_single_head():
    config = Config(BACKEND_DIR / "alembic.ini")
    script = ScriptDirectory.from_config(config)
    assert script.get_heads() == ["c4e8a1b25d97"]
    assert [rev.revision for rev in script.walk_revisions()] == [
        "c4e8a1b25d97",
        "b7d2f4a68c13",
        "a3c5e7f19b24",
        "d968fa97e96f",
        "1fac88b50e12",
        "64185226bddd",
        "c79478762e23",
    ]


async def test_health_db_returns_503_when_database_is_unreachable(
    monkeypatch, clean_engine, caplog
):
    # Port 1 on localhost refuses connections immediately.
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@127.0.0.1:1/n")
    with caplog.at_level(logging.ERROR):
        async with asgi_client(fastapi_app) as client:
            response = await client.get("/health/db")
    await dispose_engine()
    assert response.status_code == 503
    assert response.json()["code"] == "service_unavailable"
    # Logged once, by the global handler, with the connection error chained.
    assert len(caplog.records) == 1
    assert caplog.records[0].exc_info[1].__cause__ is not None


async def test_database_error_does_not_expose_parameter_values(migrated_database):
    """T-BE-00.04 (spec 002 §12, RNF-BE-29): build_engine hides parameters.

    The failing statement references a column that does not exist, so the
    server error itself never echoes the value: if the marker shows up in the
    exception text it came from SQLAlchemy's "[parameters: ...]" section.
    """
    marker = "secret-marker-1234"
    engine = build_engine()
    try:
        async with engine.connect() as connection:
            with pytest.raises(DBAPIError) as error:
                await connection.execute(
                    text("SELECT id FROM skills WHERE no_such_column = :value"),
                    {"value": marker},
                )
    finally:
        await engine.dispose()
    message = str(error.value)
    assert "no_such_column" in message  # the SQL is still reported
    assert marker not in message


# --- driver error DETAIL (spec 002 §12, RNF-BE-29, T-BE-02.05) --------------------------
#
# asyncpg puts the whole failing row in the DETAIL of a CHECK / NOT NULL violation
# ("Failing row contains (...)"). ``hide_parameters`` does not cover it: it lives in
# the chained driver exception, so any logged traceback would leak it.

PRIVATE_NAME = "Zq Secret Name"
PRIVATE_EMAIL = "ZQ.SECRET@EXAMPLE.COM"  # uppercase: violates email_is_lowercase
PRIVATE_GITHUB = "Zq-Secret-Gh"
PRIVATE_VALUES = (PRIVATE_NAME, PRIVATE_EMAIL, PRIVATE_GITHUB)

INSERT_APPLICATION = text(
    "INSERT INTO applications (job_opening_id, candidate_name, candidate_email,"
    " github_username, repo_analysis_consent, preferred_language,"
    " tracking_token_hash, analysis_status)"
    " VALUES (gen_random_uuid(), :name, :email, :github, true, 'es',"
    " repeat('a', 64), 'pending')"
)


async def provoke_check_violation(name: str = PRIVATE_NAME) -> DBAPIError:
    engine = build_engine()
    try:
        async with engine.connect() as connection:
            with pytest.raises(IntegrityError) as error:
                await connection.execute(
                    INSERT_APPLICATION,
                    {
                        "name": name,
                        "email": PRIVATE_EMAIL,
                        "github": PRIVATE_GITHUB,
                    },
                )
    finally:
        await engine.dispose()
    return error.value


def full_traceback(error: BaseException) -> str:
    return "".join(traceback.format_exception(error))


def assert_no_candidate_data(text_: str, values=PRIVATE_VALUES) -> None:
    for value in values:
        assert value.lower() not in text_.lower(), value


async def test_check_violation_traceback_has_no_candidate_data(migrated_database):
    # spec 002 §12: the whole exception chain, not only str(IntegrityError)
    error = await provoke_check_violation()
    trace = full_traceback(error)
    assert error.orig.detail is None  # SQLAlchemy's adapter copies it on translation
    assert "email_is_lowercase" in trace  # the "what" is still reported
    assert "applications" in trace
    assert_no_candidate_data(trace)


async def test_check_violation_with_multiline_value_leaks_no_continuation_line(
    migrated_database,
):
    # spec 002 §12: a DETAIL that spans several lines must be stripped entirely
    error = await provoke_check_violation(name="Zq Line One\nZq-Line-Two-Secret")
    trace = full_traceback(error)
    assert error.orig.detail is None
    assert "email_is_lowercase" in trace
    assert_no_candidate_data(trace, (*PRIVATE_VALUES, "Zq Line One", "Line-Two-Secret"))


@pytest.mark.parametrize("logger_name", ["uvicorn.error", "app.core.exceptions"])
async def test_logged_check_violation_leaves_no_candidate_data(
    migrated_database, caplog, logger_name
):
    # spec 002 §12: uvicorn logs the traceback of an unhandled error, and
    # app.core.exceptions logs with exc_info
    error = await provoke_check_violation()
    caplog.set_level(logging.DEBUG)
    logging.getLogger(logger_name).error("request failed", exc_info=error)
    assert "email_is_lowercase" in caplog.text
    assert_no_candidate_data(caplog.text)


async def test_unique_violation_keeps_its_constraint_name_for_the_409_path(
    migrated_database,
):
    # plan §7.3 step 10: services.applications._violated_constraint reads
    # ``error.orig.orig.constraint_name``; stripping DETAIL must not remove it.
    statement = text(
        "INSERT INTO skills (slug, name, category, learning_resources)"
        " VALUES ('zq-dup', 'Zq Dup', 'tool',"
        ' \'[{"title": "t", "url": "https://example.com"}]\'::jsonb)'
    )
    engine = build_engine()
    try:
        async with engine.connect() as connection:
            await connection.begin()
            await connection.execute(statement)
            with pytest.raises(IntegrityError) as error:
                await connection.execute(statement)
            await connection.rollback()
    finally:
        await engine.dispose()
    assert error.value.orig.orig.constraint_name == "uq_skills_name"


# --- migration d968fa97e96f · GitLab left the MVP (spec 002 v0.5) -----------------


async def constraint_violated_by(statement: str) -> str:
    """Runs ``statement`` with the job_openings FK switched off for the
    connection, so only the CHECK under test can fail; returns its name."""
    engine = build_engine()
    try:
        async with engine.connect() as connection:
            await connection.begin()
            await connection.execute(
                text("SET LOCAL session_replication_role = replica")
            )
            with pytest.raises(IntegrityError) as error:
                await connection.execute(text(statement))
            await connection.rollback()
    finally:
        await engine.dispose()
    return error.value.orig.orig.constraint_name


async def test_applications_no_longer_have_a_gitlab_username_column(
    migrated_database,
):
    # spec 002 v0.5 §16, plan §16.2
    engine = build_engine()
    try:
        async with engine.connect() as connection:
            columns = await connection.run_sync(
                lambda sync: {
                    c["name"] for c in inspect(sync).get_columns("applications")
                }
            )
    finally:
        await engine.dispose()
    assert "github_username" in columns
    assert "gitlab_username" not in columns


async def test_pending_analysis_without_github_account_violates_not_applicable_check(
    migrated_database,
):
    # plan §16.2: the CHECK now looks only at github_username
    constraint = await constraint_violated_by(
        "INSERT INTO applications (job_opening_id, candidate_name, candidate_email,"
        " repo_analysis_consent, preferred_language, tracking_token_hash,"
        " analysis_status) VALUES (gen_random_uuid(), 'n', 'n@example.com', true,"
        " 'es', repeat('a', 64), 'pending')"
    )
    assert constraint == "ck_applications_analysis_not_applicable_without_accounts"


async def test_gitlab_evidence_provider_is_rejected(migrated_database):
    # plan §16.2: skill_evidence.provider only accepts github
    constraint = await constraint_violated_by(
        "INSERT INTO skill_evidence (application_id, skill_id, source, provider,"
        " repository_full_name, repository_url, evidence_url)"
        " VALUES (gen_random_uuid(), gen_random_uuid(), 'detected', 'gitlab',"
        " 'a/b', 'https://gitlab.com/a/b', 'https://gitlab.com/a/b')"
    )
    assert constraint == "ck_skill_evidence_provider"


# --- models vs migrations (RNF-BE-23, T-BE-07.04) ---------------------------------


def models_vs_database(connection) -> list:
    context = MigrationContext.configure(connection, opts={"compare_type": True})
    return compare_metadata(context, Base.metadata)


async def test_models_match_the_migrated_database(migrated_database):
    # T-BE-07.04 (RNF-BE-23, constitution VII): what `alembic check` does in CI,
    # with the same `compare_type=True` as migrations/env.py, so a model changed
    # without its migration (or the other way round) also fails in local pytest.
    engine = build_engine()
    try:
        async with engine.connect() as connection:
            differences = await connection.run_sync(models_vs_database)
    finally:
        await engine.dispose()
    assert differences == []
