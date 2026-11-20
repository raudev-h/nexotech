import asyncio
import logging
from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import inspect, text
from sqlalchemy.exc import DBAPIError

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
    assert script.get_heads() == ["1fac88b50e12"]
    assert [rev.revision for rev in script.walk_revisions()] == [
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
