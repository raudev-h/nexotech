"""Alembic environment (async, asyncpg).

Reuses the backend engine settings and DATABASE_URL handling from
``app.db.session`` (RNF-BE-28), so migrations and the API always connect
the same way to the local Docker Postgres, the CI database and Supabase.
"""

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection

import app.models  # noqa: F401  (registers every table in Base.metadata)
from app.db.base import Base
from app.db.session import build_engine, get_database_url

config = context.config

if config.config_file_name is not None:
    # Keep loggers created before the migrations (the app's, when the test
    # suite migrates the database in-process) instead of silencing them.
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Render SQL without connecting: ``alembic upgrade head --sql``."""
    context.configure(
        url=get_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    # NullPool: a one-shot CLI process does not need a connection pool.
    engine = build_engine(poolclass=pool.NullPool)
    async with engine.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_async_migrations())
