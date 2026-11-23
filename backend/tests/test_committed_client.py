"""``committed_client`` fixture (T-BE-06.01, plan 002 P-11, RNF-BE-19).

What the fixtures guarantee, for the concurrency tests of 06.02 and 06.03:

* ``committed_session_factory`` gives independent sessions, each on its own
  connection, that really commit.
* ``committed_client`` serves each request with its own session, as the
  production ``get_session`` does (the session closes and rolls back what was not
  committed). A row written by one request is seen by the next one.
* ``committed_auth_headers`` is a recruiter committed and logged in.
* At teardown every data table is truncated (no migration seeds rows; the
  ``skills`` catalog is loaded by ``seed_catalog``), ``alembic_version`` is kept
  and the ``get_session`` override is removed. The usual ``client`` fixture keeps
  its savepoint isolation.
"""

import asyncio
import uuid
from collections.abc import Iterator
from contextlib import contextmanager

import pytest
from fastapi import HTTPException
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.api.dependencies import SessionDep
from app.db.base import Base
from app.db.session import get_session
from app.main import app
from app.models import Recruiter, Skill
from app.seed.loader import load_catalog, seed_catalog
from app.services import recruiters as recruiters_service
from tests.conftest import RECRUITER_PASSWORD
from tests.helpers import add_application, published_opening

DATA_TABLES = [
    "skill_evidence",
    "applications",
    "job_opening_requirements",
    "job_openings",
    "recruiter_sessions",
    "recruiters",
    "skills",
]

# Guard for the ordered tests at the end: the first one adds "first"; the others
# skip (instead of passing vacuously) when they run alone.
_ran: set[str] = set()


def test_data_tables_list_matches_the_models():
    # A new table must be added to DATA_TABLES (and so to the emptiness check).
    assert set(DATA_TABLES) == set(Base.metadata.tables) - {"alembic_version"}


@contextmanager
def temporary_route(path: str, endpoint, *, methods=("GET",)) -> Iterator[None]:
    """Mount a test-only route and remove it (and the cached schema) after."""
    before = len(app.router.routes)
    app.add_api_route(path, endpoint, methods=list(methods))
    try:
        yield
    finally:
        del app.router.routes[before:]
        app.openapi_schema = None


async def table_counts(database_url: str) -> dict[str, int]:
    """Row counts read with an engine that shares nothing with the fixtures."""
    engine = create_async_engine(database_url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            return {
                table: (
                    await connection.execute(text(f"SELECT count(*) FROM {table}"))
                ).scalar_one()
                for table in DATA_TABLES
            }
    finally:
        await engine.dispose()


# --- visibility between sessions ----------------------------------------------------


async def test_catalog_seeded_with_commit_is_seen_by_a_request(
    committed_client, committed_session_factory
):
    # spec 002 RNF-BE-19: seeding through the factory commits for real
    catalog = load_catalog()
    async with committed_session_factory() as session:
        await seed_catalog(session, catalog)
        await session.commit()

    response = await committed_client.get("/v1/skills")

    assert response.status_code == 200
    assert len(response.json()) == len(catalog)


async def test_seed_with_commit_is_seen_by_a_request(
    committed_client, committed_session_factory
):
    # spec 002 RNF-BE-19: data committed in one session is read by another
    async with committed_session_factory() as session:
        await recruiters_service.create_or_update(
            session,
            email="ana@example.com",
            full_name="Ana Pérez",
            password=RECRUITER_PASSWORD,
        )

    response = await committed_client.post(
        "/v1/auth/login",
        json={"email": "ana@example.com", "password": RECRUITER_PASSWORD},
    )

    assert response.status_code == 200, response.text


async def test_row_written_by_one_request_is_seen_by_another_request(
    committed_client, committed_auth_headers
):
    # spec 002 RNF-BE-19: the login request wrote the session row; this one reads it
    response = await committed_client.get(
        "/v1/recruiter/job-openings", headers=committed_auth_headers
    )

    assert response.status_code == 200, response.text


async def test_row_written_by_a_request_is_committed_for_other_connections(
    committed_client, committed_auth_headers, test_database_url
):
    # spec 002 RNF-BE-19: persistence is real, not a shared transaction. A new
    # engine only sees committed rows (also covers the "missing commit" case).
    counts = await table_counts(test_database_url)

    assert counts["recruiters"] == 1
    assert counts["recruiter_sessions"] == 1


async def test_request_that_fails_leaves_nothing_saved_and_the_next_one_works(
    committed_client, committed_session_factory, test_database_url
):
    # spec 002 RNF-BE-19: a failed request rolls back (as production get_session)
    async def write_then_fail(session: SessionDep):
        session.add(
            Recruiter(
                email="fail@example.com", full_name="X", password_hash="$argon2id$x"
            )
        )
        await session.flush()
        raise HTTPException(status_code=409, detail="boom")

    with temporary_route("/__test_write_then_fail", write_then_fail):
        response = await committed_client.get("/__test_write_then_fail")
    assert response.status_code == 409

    assert (await table_counts(test_database_url))["recruiters"] == 0
    assert (await committed_client.get("/v1/skills")).status_code == 200


# --- one session and connection per request ----------------------------------------


async def test_concurrent_requests_use_different_sessions_and_connections(
    committed_client,
):
    # spec 002 RNF-BE-19 · CA-B-07-09 / CA-B-09-05: the barrier keeps both
    # requests holding their connection at the same time.
    barrier = asyncio.Barrier(2)
    sessions: list[int] = []

    async def backend_pid(session: SessionDep):
        pid = (await session.execute(text("SELECT pg_backend_pid()"))).scalar_one()
        sessions.append(id(session))
        await asyncio.wait_for(barrier.wait(), timeout=5)
        return {"pid": pid}

    with temporary_route("/__test_pid", backend_pid):
        first, second = await asyncio.gather(
            committed_client.get("/__test_pid"), committed_client.get("/__test_pid")
        )

    assert first.status_code == second.status_code == 200
    assert first.json()["pid"] != second.json()["pid"]
    assert len(set(sessions)) == 2


async def test_concurrent_requests_do_not_see_each_others_uncommitted_rows(
    committed_client,
):
    # spec 002 RNF-BE-19: real isolation between two in-flight requests
    barrier = asyncio.Barrier(2)

    async def insert_and_count(session: SessionDep):
        session.add(
            Recruiter(
                email=f"{uuid.uuid4().hex}@example.com",
                full_name="X",
                password_hash="$argon2id$x",
            )
        )
        await session.flush()
        await asyncio.wait_for(barrier.wait(), timeout=5)
        return {
            "n": (await session.execute(select(func.count(Recruiter.id)))).scalar_one()
        }

    with temporary_route("/__test_insert", insert_and_count):
        first, second = await asyncio.gather(
            committed_client.get("/__test_insert"),
            committed_client.get("/__test_insert"),
        )

    assert first.json()["n"] == second.json()["n"] == 1


# --- teardown: the next test starts empty -------------------------------------------
# The three tests below run in this order (pytest keeps definition order).


async def test_committed_data_in_every_table_is_left_for_the_next_test(
    committed_client,
    committed_auth_headers,
    committed_session_factory,
    test_database_url,
):
    # spec 002 RNF-BE-19: fills every data table (also recruiter_sessions through
    # the login) and registers the get_session override.
    async with committed_session_factory() as session:
        recruiter = (await session.scalars(select(Recruiter))).one()
        await seed_catalog(session, load_catalog())
        slugs = {s.slug: s.id for s in (await session.scalars(select(Skill))).all()}
        opening = await published_opening(session, recruiter, slugs)
        await add_application(
            session, opening.id, declared_skill_ids=[slugs["fastapi"]]
        )
        await session.commit()

    counts = await table_counts(test_database_url)
    assert all(counts[table] > 0 for table in DATA_TABLES), counts
    assert get_session in app.dependency_overrides
    _ran.add("first")


async def test_next_test_starts_with_empty_tables_and_no_override(migrated_database):
    # spec 002 RNF-BE-19: TRUNCATE of the data tables seen from another engine,
    # alembic_version kept, get_session override removed.
    if "first" not in _ran:
        pytest.skip("needs the previous test to run just before")

    counts = await table_counts(migrated_database)
    engine = create_async_engine(migrated_database, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            versions = (
                await connection.execute(text("SELECT count(*) FROM alembic_version"))
            ).scalar_one()
    finally:
        await engine.dispose()

    assert counts == dict.fromkeys(DATA_TABLES, 0)
    assert versions == 1
    assert get_session not in app.dependency_overrides


# --- the usual `client` fixture is untouched ----------------------------------------


async def test_client_fixture_still_works_and_rolls_back_after_a_committed_test(
    client, auth_headers, db_session, recruiter, test_database_url
):
    # spec 002 RNF-BE-19: runs after a test that committed data. Another engine
    # seeing 0 rows proves both that nothing was left behind and that this test
    # (login included) stayed inside the savepoint.
    if "first" not in _ran:
        pytest.skip("needs the committed tests before it")

    response = await client.get("/v1/recruiter/job-openings", headers=auth_headers)

    assert response.status_code == 200, response.text
    counts = await table_counts(test_database_url)
    assert counts["recruiters"] == 0
    assert counts["recruiter_sessions"] == 0
