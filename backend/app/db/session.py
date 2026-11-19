"""Single async engine for the whole backend (API and Alembic).

The database URL comes only from DATABASE_URL (RNF-BE-01, RNF-BE-28), so the
same code talks to the local Docker Postgres, the CI database and Supabase.
For Supabase use the session pooler (port 5432) with ``?ssl=require``: the
transaction pooler (port 6543) does not support prepared statements.
"""

import os
from collections.abc import AsyncIterator
from functools import lru_cache
from typing import Any

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.db_timing import instrument

CONNECT_TIMEOUT_SECONDS = 5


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
        "connect_args": {"timeout": CONNECT_TIMEOUT_SECONDS},
    }
    options.update(engine_options)
    engine = create_async_engine(get_database_url(), **options)
    instrument(engine)
    return engine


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
