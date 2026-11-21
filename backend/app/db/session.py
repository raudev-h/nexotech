"""Single async engine for the whole backend (API and Alembic).

The database URL comes only from DATABASE_URL (RNF-BE-01, RNF-BE-28), so the
same code talks to the local Docker Postgres, the CI database and Supabase.
For Supabase use the session pooler (port 5432) with ``?ssl=require``: the
transaction pooler (port 6543) does not support prepared statements.

``pool_pre_ping`` stays on, with a one round trip ping: asyncpg's own ping is
BEGIN + ``;`` + ROLLBACK (three round trips, ~180 ms against Supabase).
"""

import os
from collections.abc import AsyncIterator
from functools import lru_cache
from typing import Any

from sqlalchemy import event
from sqlalchemy.engine import ExceptionContext, make_url
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.util import await_

from app.core.db_timing import instrument

CONNECT_TIMEOUT_SECONDS = 5
TRANSACTION_POOLER_PORT = 6543


def get_database_url() -> str:
    """DATABASE_URL with the asyncpg driver forced.

    Plain ``postgresql://`` / ``postgres://`` URLs (Docker Compose, providers)
    are accepted and rewritten to ``postgresql+asyncpg://``.
    """
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL is not set")
    for prefix in ("postgresql://", "postgres://"):
        if database_url.startswith(prefix):
            return "postgresql+asyncpg://" + database_url.removeprefix(prefix)
    return database_url


def build_engine(**engine_options: Any) -> AsyncEngine:
    """Create an engine with the project settings; options override them."""
    options: dict[str, Any] = {
        "pool_pre_ping": True,
        # Error traces show the SQL but not the bound values, so candidate
        # email and name never reach the logs (RNF-BE-29).
        "hide_parameters": True,
        "connect_args": {"timeout": CONNECT_TIMEOUT_SECONDS},
    }
    options.update(engine_options)
    database_url = get_database_url()
    engine = create_async_engine(database_url, **options)
    if make_url(database_url).port != TRANSACTION_POOLER_PORT:
        _use_single_round_trip_ping(engine)
    event.listen(engine.sync_engine, "handle_error", _strip_error_detail)
    instrument(engine)
    return engine


def _strip_error_detail(context: ExceptionContext) -> None:
    """Clear the Postgres DETAIL of the driver error (RNF-BE-29).

    ``hide_parameters`` is not enough: for CHECK / NOT NULL violations
    Postgres puts the whole failing row (name, email, usernames) in DETAIL,
    and asyncpg's ``str()`` appends it, so any logged traceback would leak it.
    The primary message and ``constraint_name`` are kept.
    """
    # Two copies: the adapter copies ``detail`` when it translates the error.
    adapter_error = context.original_exception
    driver_error = getattr(adapter_error, "orig", None)
    for error in (adapter_error, driver_error):
        if getattr(error, "detail", None) is not None:
            error.detail = None


def _use_single_round_trip_ping(engine: AsyncEngine) -> None:
    """Replace asyncpg's pre-ping (three round trips) with a bare ``SELECT 1``.

    asyncpg wraps its ping in BEGIN/ROLLBACK only so it works behind a
    transaction pooler, where a statement outside a transaction may reach a
    different server (SQLAlchemy #10226). With a direct connection or the
    session pooler the connection is ours, so the bare statement is enough.
    That is why the transaction pooler port keeps the original ping.

    ``execute`` without arguments uses the simple query protocol: one round
    trip, no prepare. Not ``;`` as asyncpg uses with ``fetchrow``: through the
    simple protocol an empty query has no command status and asyncpg's
    ``execute`` raises AttributeError, which the pool would not treat as a
    disconnect. Errors go through the adapter's own translation, as in
    asyncpg's ``ping()``, so a dead connection becomes a DBAPI disconnect and
    the pool replaces it instead of failing the request.
    """
    if engine.dialect.driver != "asyncpg":
        return

    def ping(dbapi_connection: Any) -> bool:
        try:
            await_(dbapi_connection.driver_connection.execute("SELECT 1"))
        # Not swallowed: _handle_exception always re-raises, translated.
        except Exception as error:  # noqa: BLE001
            dbapi_connection._handle_exception(error)
        return True

    engine.sync_engine.dialect.do_ping = ping  # type: ignore[method-assign]


@lru_cache(maxsize=1)
def get_engine() -> AsyncEngine:
    """Process-wide engine, created on first use (not at import time)."""
    return build_engine()


@lru_cache(maxsize=1)
def get_sessionmaker() -> async_sessionmaker[AsyncSession]:
    # expire_on_commit=False: attributes stay readable after commit without
    # an implicit (and, in async, forbidden) lazy reload.
    return async_sessionmaker(get_engine(), expire_on_commit=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency: one session per request."""
    async with get_sessionmaker()() as session:
        yield session


async def dispose_engine() -> None:
    """Close the pool on shutdown, only if the engine was ever created."""
    if get_engine.cache_info().currsize:
        await get_engine().dispose()
        get_engine.cache_clear()
        get_sessionmaker.cache_clear()
