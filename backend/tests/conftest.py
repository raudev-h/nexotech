"""Shared fixtures.

Database tests run against ``TEST_DATABASE_URL`` (or ``DATABASE_URL`` when it
is not set, as in CI). The database name must end in ``_test``: the schema is
dropped and recreated once per test session. Each test runs inside a
transaction that is rolled back at the end; ``commit()`` inside services only
releases a savepoint. The exception are the ``committed_*`` fixtures: they make
real commits (one connection per session), truncate the data tables at
teardown and cannot be combined with ``db_session`` (or the fixtures built on
it: ``client``, ``recruiter``, ``skills``, ``auth_headers``).

Locally, put ``TEST_DATABASE_URL`` in the root ``.env`` (see ``.env.example``).
When the environment does not set it, this file reads only that variable from
the root ``.env`` (nothing else, so a developer's settings never leak into the
tests). From a terminal::

    uv run pytest            # whole suite, one process
    uv run pytest -n auto    # whole suite in parallel (pytest-xdist)

With ``-n``, each worker uses its own database, created when missing: the name
gets the worker id before the suffix (``nexotech_test`` -> ``nexotech_gw0_test``).
The role needs ``CREATEDB`` for that.
"""

import asyncio
import logging
import os
import uuid
from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import httpx
import pytest
from alembic import command
from alembic.config import Config
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from app.api.dependencies import get_code_host_verifier
from app.core.rate_limit import get_ownership_rate_limiter, login_rate_limiter
from app.db.base import Base
from app.db.session import build_engine, get_database_url, get_session
from app.main import app
from app.models import Recruiter, Skill
from app.repositories import applications as applications_repository
from app.repositories import skills as skills_repository
from app.seed.loader import load_catalog, seed_catalog
from app.services import analysis_launcher
from app.services import recruiters as recruiters_service
from tests.fakes import FakeCodeHostVerifier, RecordingLauncher
from tests.helpers import (
    SQLALCHEMY_LOGGERS,
    T0,
    USERNAME,
    add_application,
    published_opening,
    seed_published_opening,
)

BACKEND_DIR = Path(__file__).resolve().parent.parent
TEST_DATABASE_SUFFIX = "_test"
TEST_DATABASE_URL_VAR = "TEST_DATABASE_URL"

ROOT_ENV_FILE = BACKEND_DIR.parent / ".env"


def _test_database_url_from_root_env() -> str | None:
    """``TEST_DATABASE_URL`` from the root ``.env``; the rest of it is ignored."""
    if not ROOT_ENV_FILE.is_file():
        return None
    for line in ROOT_ENV_FILE.read_text(encoding="utf-8").splitlines():
        name, sep, value = line.strip().partition("=")
        if sep and name.strip() == TEST_DATABASE_URL_VAR:
            return value.strip().strip("'\"") or None
    return None


def _worker_database_url(url: str, worker: str) -> str:
    """``.../nexotech_test`` -> ``.../nexotech_gw0_test`` for xdist worker gw0."""
    parsed = make_url(url)
    name = (parsed.database or "").removesuffix(TEST_DATABASE_SUFFIX)
    return parsed.set(
        database=f"{name}_{worker}{TEST_DATABASE_SUFFIX}"
    ).render_as_string(hide_password=False)


if not os.environ.get(TEST_DATABASE_URL_VAR):
    _from_file = _test_database_url_from_root_env()
    if _from_file:
        os.environ[TEST_DATABASE_URL_VAR] = _from_file

XDIST_WORKER = os.environ.get("PYTEST_XDIST_WORKER")

# The app and Alembic read DATABASE_URL; point it to the test database before
# any engine is created, so a dev DATABASE_URL in the environment is ignored.
if os.environ.get(TEST_DATABASE_URL_VAR):
    os.environ["DATABASE_URL"] = os.environ[TEST_DATABASE_URL_VAR]
if XDIST_WORKER and os.environ.get("DATABASE_URL"):
    os.environ["DATABASE_URL"] = _worker_database_url(
        os.environ["DATABASE_URL"], XDIST_WORKER
    )


async def _create_database_if_missing(url: str) -> None:
    """Creates the worker's database through the ``postgres`` maintenance one."""
    import asyncpg  # the app's driver; only xdist runs need it here

    parsed = make_url(url)
    connection = await asyncpg.connect(
        user=parsed.username,
        password=parsed.password,
        host=parsed.host,
        port=parsed.port,
        database="postgres",
    )
    try:
        exists = await connection.fetchval(
            "SELECT 1 FROM pg_database WHERE datname = $1", parsed.database
        )
        if not exists:
            # Identifiers cannot be bound; the name was checked to end in _test
            # and is the configured one plus the xdist worker id.
            await connection.execute(f'CREATE DATABASE "{parsed.database}"')
    finally:
        await connection.close()


@pytest.fixture(scope="session")
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(scope="session")
def test_database_url() -> str:
    if not os.environ.get("DATABASE_URL"):
        pytest.fail(
            f"Set {TEST_DATABASE_URL_VAR} (or DATABASE_URL) to run database tests: "
            "see the docstring of tests/conftest.py"
        )
    url = get_database_url()
    database_name = make_url(url).database or ""
    if not database_name.endswith(TEST_DATABASE_SUFFIX):
        pytest.fail(
            f"Refusing to run database tests against '{database_name}': "
            f"the database name must end in '{TEST_DATABASE_SUFFIX}'"
        )
    if XDIST_WORKER:
        asyncio.run(_create_database_if_missing(url))
    return url


@pytest.fixture(scope="session")
def migrated_database(test_database_url: str) -> Iterator[str]:
    """Fresh schema for the whole test session."""
    config = Config(BACKEND_DIR / "alembic.ini")
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    yield test_database_url


@pytest.fixture
async def db_session(migrated_database: str) -> AsyncIterator[AsyncSession]:
    engine = create_async_engine(migrated_database, poolclass=NullPool)
    async with engine.connect() as connection:
        transaction = await connection.begin()
        session = AsyncSession(
            bind=connection,
            join_transaction_mode="create_savepoint",
            expire_on_commit=False,
        )
        try:
            yield session
        finally:
            await session.close()
            await transaction.rollback()
    await engine.dispose()


@pytest.fixture
async def client(db_session: AsyncSession) -> AsyncIterator[AsyncClient]:
    """HTTP client bound to the app, sharing the test's database session."""

    async def override_get_session() -> AsyncIterator[AsyncSession]:
        # Like a real request: a failed request leaves nothing pending in the
        # session shared by the test (only the savepoint is rolled back).
        try:
            yield db_session
        except Exception:
            await db_session.rollback()
            raise

    app.dependency_overrides[get_session] = override_get_session
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    try:
        async with AsyncClient(transport=transport, base_url="http://test") as http:
            yield http
    finally:
        app.dependency_overrides.pop(get_session, None)


@pytest.fixture
async def committed_session_factory(
    request: pytest.FixtureRequest, migrated_database: str
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    """Sessions that really commit, each on its own connection.

    For tests that need several connections at once (concurrency). The tables
    are truncated at the end, so the next test starts empty.
    """
    if "db_session" in request.fixturenames:
        # Its open transaction would only end after the TRUNCATE below (LIFO
        # teardown), which would wait for it forever.
        pytest.fail(
            "committed_* fixtures cannot be combined with "
            "db_session/client/recruiter/skills"
        )
    engine = build_engine()
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        yield factory
    finally:
        try:
            # Derived from the models so a new table is never forgotten
            # (alembic_version is not part of the metadata).
            tables = ", ".join(
                f'"{table.name}"' for table in Base.metadata.sorted_tables
            )
            async with engine.begin() as connection:
                # An orphan request holding a lock becomes an error, not a hang.
                await connection.execute(text("SET LOCAL lock_timeout = '10s'"))
                await connection.execute(text(f"TRUNCATE {tables} CASCADE"))
        finally:
            await engine.dispose()


@pytest.fixture
async def committed_client(
    committed_session_factory: async_sessionmaker[AsyncSession],
) -> AsyncIterator[AsyncClient]:
    """HTTP client whose requests each get their own committing session.

    Same as the production ``get_session``: no extra rollback, the session
    closes (and rolls back what was not committed) when the request ends.
    """

    async def override_get_session() -> AsyncIterator[AsyncSession]:
        async with committed_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = override_get_session
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    try:
        async with AsyncClient(transport=transport, base_url="http://test") as http:
            yield http
    finally:
        app.dependency_overrides.pop(get_session, None)


@pytest.fixture
async def committed_auth_headers(
    committed_client: AsyncClient,
    committed_session_factory: async_sessionmaker[AsyncSession],
) -> dict[str, str]:
    async with committed_session_factory() as session:
        await recruiters_service.create_or_update(
            session,
            email="ana@example.com",
            full_name="Ana Pérez",
            password=RECRUITER_PASSWORD,
        )
        await session.commit()
    response = await committed_client.post(
        "/v1/auth/login",
        json={"email": "ana@example.com", "password": RECRUITER_PASSWORD},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['token']}"}


@pytest.fixture
async def committed_opening(
    committed_auth_headers: dict[str, str],
    committed_session_factory: async_sessionmaker[AsyncSession],
) -> dict:
    """Committed catalog and published opening: its applications URL, a declared
    skill id and the recruiter's headers."""
    async with committed_session_factory() as session:
        opening, slugs = await seed_published_opening(session)
        await session.commit()
    return {
        "url": f"/v1/job-openings/{opening.id}/applications",
        "skill_id": str(slugs["fastapi"]),
        "headers": committed_auth_headers,
    }


@pytest.fixture
def verifier() -> Iterator[FakeCodeHostVerifier]:
    """The double behind ``get_code_host_verifier``; override removed afterwards."""
    fake = FakeCodeHostVerifier()
    app.dependency_overrides[get_code_host_verifier] = lambda: fake
    try:
        yield fake
    finally:
        app.dependency_overrides.pop(get_code_host_verifier, None)


@pytest.fixture
def debug_logging(caplog) -> dict[str, int]:
    """Root and capture handler at DEBUG, SQLAlchemy statements lifted to INFO.

    Returns the SQLAlchemy loggers' effective levels before the lift.
    """
    caplog.set_level(logging.DEBUG)
    defaults = {
        name: logging.getLogger(name).getEffectiveLevel() for name in SQLALCHEMY_LOGGERS
    }
    # SQLAlchemy pins its loggers to WARNING, so a root DEBUG alone hides its
    # statements. INFO shows each statement and its (hidden) parameters, which
    # is what ``hide_parameters`` protects. Result rows are DEBUG: see the
    # guard test ``test_sqlalchemy_loggers_stay_above_debug...``.
    # httpx/httpcore are NOT lifted: their level is under test.
    caplog.set_level(logging.DEBUG, logger="sqlalchemy")
    caplog.set_level(logging.INFO, logger="sqlalchemy.engine.Engine")
    # ``set_level(..., logger=...)`` also sets the capture handler level: put it
    # back to DEBUG or the app's own DEBUG records would never reach caplog.
    caplog.handler.setLevel(logging.DEBUG)
    return defaults


class NetworkBlockedError(httpx.ConnectError):
    """A test tried to open a real HTTP connection (plan 005 §8, CA-F6-T-02)."""


@pytest.fixture(scope="session", autouse=True)
def network_attempts() -> Iterator[list[str]]:
    """Makes any real ``httpx`` connection fail, for the whole suite.

    Only ``httpx.MockTransport`` (and ``ASGITransport``, which never leaves the
    process) can answer; the two real transports raise ``NetworkBlockedError``.
    The error is an ``httpx.ConnectError`` so code that handles network failures
    behaves as in production, which would also hide the attempt: that is why every
    attempt is recorded here and ``fail_on_network_attempt`` fails the test.
    Database connections use asyncpg and are not affected.
    """
    attempts: list[str] = []

    def blocked(request: httpx.Request) -> NetworkBlockedError:
        attempts.append(f"{request.method} {request.url.host}")
        return NetworkBlockedError(
            "real network access is blocked in tests: use httpx.MockTransport",
            request=request,
        )

    async def handle_async_request(self, request):
        raise blocked(request)

    def handle_request(self, request):
        raise blocked(request)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(
            httpx.AsyncHTTPTransport, "handle_async_request", handle_async_request
        )
        patch.setattr(httpx.HTTPTransport, "handle_request", handle_request)
        yield attempts


@pytest.fixture(autouse=True)
def fail_on_network_attempt(network_attempts: list[str]) -> Iterator[None]:
    """A test that reached for the network fails, even if the code swallowed the
    error. A test that provokes the block on purpose clears the list itself."""
    network_attempts.clear()
    yield
    attempts = list(network_attempts)
    network_attempts.clear()
    assert not attempts, f"real network access attempted: {attempts}"


@pytest.fixture(autouse=True)
def reset_login_rate_limiter() -> Iterator[None]:
    yield
    login_rate_limiter.clear()


@pytest.fixture(autouse=True)
def reset_ownership_rate_limiter() -> Iterator[None]:
    """Plan 003 P-10: the ownership limiter is process-wide, like the login one."""
    yield
    get_ownership_rate_limiter().clear()


@pytest.fixture(autouse=True)
def recording_launcher() -> Iterator[RecordingLauncher]:
    """No test starts a real analysis task (plan 003 P-05): the code under test
    must get the launcher through ``analysis_launcher.get_analysis_launcher()``.

    Uses its own ``MonkeyPatch`` and not the ``monkeypatch`` fixture: an autouse
    fixture requesting that one would make every test's patches live until after
    the fixtures that set up earlier than the test's own (teardown order).
    """
    launcher = RecordingLauncher()
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(analysis_launcher, "get_analysis_launcher", lambda: launcher)
        yield launcher


RECRUITER_PASSWORD = "correct-horse-battery"


@pytest.fixture
async def recruiter(db_session: AsyncSession) -> Recruiter:
    return await recruiters_service.create_or_update(
        db_session,
        email="ana@example.com",
        full_name="Ana Pérez",
        password=RECRUITER_PASSWORD,
    )


@pytest.fixture
async def auth_headers(client: AsyncClient, recruiter: Recruiter) -> dict[str, str]:
    response = await client.post(
        "/v1/auth/login",
        json={"email": recruiter.email, "password": RECRUITER_PASSWORD},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['token']}"}


@pytest.fixture
async def skills(db_session: AsyncSession) -> dict[str, uuid.UUID]:
    """The real seed catalog, as ``{slug: id}``."""
    catalog = load_catalog()
    await seed_catalog(db_session, catalog)
    found = await skills_repository.get_by_slugs(
        db_session, [skill.slug for skill in catalog]
    )
    return {slug: skill.id for slug, skill in found.items()}


@pytest.fixture(autouse=True)
def clean_analysis_settings() -> Iterator[None]:
    """Analysis settings come from the environment: a developer's ``.env`` must
    not change the expectations. Autouse: any API test (tracking builds the profile
    from these thresholds) reads them. Tests that set a value with
    ``monkeypatch.setenv`` run after this fixture, so they still win.

    Own ``MonkeyPatch``, not the ``monkeypatch`` fixture, for the teardown-order
    reason given in ``recording_launcher``.
    """
    with pytest.MonkeyPatch.context() as patch:
        for name in (
            "ANALYSIS_MAX_REPOSITORIES",
            "EVIDENCE_STRONG_MIN_REPOSITORIES",
            "EVIDENCE_RECENT_ACTIVITY_MONTHS",
            "EVIDENCE_LANGUAGE_MIN_SHARE",
            "GITHUB_RATE_LIMIT_RESERVE",
        ):
            patch.delenv(name, raising=False)
        yield


@pytest.fixture
async def claimed_application(committed_session_factory):
    """Committed application with a GitHub account, claimed for real."""
    async with committed_session_factory() as session:
        recruiter = await recruiters_service.create_or_update(
            session,
            email="ana@example.com",
            full_name="Ana Pérez",
            password=RECRUITER_PASSWORD,
        )
        await seed_catalog(session, load_catalog())
        ids = {s.slug: s.id for s in (await session.scalars(select(Skill))).all()}
        opening = await published_opening(session, recruiter, ids)
        application = await add_application(
            session,
            opening.id,
            github_username=USERNAME,
            declared_skill_ids=[ids["fastapi"]],
        )
        started = await applications_repository.claim_for_analysis(
            session, application.id, "created", T0
        )
        await session.commit()
    return {
        "id": application.id,
        "started": started,
        "factory": committed_session_factory,
    }


@pytest.fixture(autouse=True)
def no_llm_from_the_environment() -> Iterator[None]:
    """A developer's exported ``LLM_*`` must not turn the suite into real calls.

    Tests that need an LLM override ``get_llm_provider`` or set the variables
    themselves with ``monkeypatch``. It restores ``os.environ`` by hand instead
    of taking ``monkeypatch``: requesting it here would create it before the
    test's own fixtures and change their teardown order.
    """
    names = ("LLM_API_KEY", "LLM_MODEL", "LLM_BASE_URL")
    saved = {name: os.environ.pop(name) for name in names if name in os.environ}
    yield
    for name in names:
        os.environ.pop(name, None)
    os.environ.update(saved)
