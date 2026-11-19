"""Pool pre-ping in one round trip, still replacing dead connections."""

import asyncpg
from sqlalchemy import text
from sqlalchemy.pool import NullPool

from app.core.db_timing import measure
from app.db.session import build_engine


async def test_the_ping_is_one_statement_outside_any_transaction(
    migrated_database, monkeypatch
):
    engine = build_engine()
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))

        calls = []
        original_execute = asyncpg.Connection.execute
        original_transaction = asyncpg.Connection.transaction

        async def spy_execute(self, query, *args, **kwargs):
            calls.append(("execute", query))
            return await original_execute(self, query, *args, **kwargs)

        def spy_transaction(self, *args, **kwargs):
            calls.append(("transaction",))
            return original_transaction(self, *args, **kwargs)

        monkeypatch.setattr(asyncpg.Connection, "execute", spy_execute)
        monkeypatch.setattr(asyncpg.Connection, "transaction", spy_transaction)
        with measure() as timings:
            async with engine.connect():  # checkout = ping, nothing else
                pass
    finally:
        await engine.dispose()

    assert timings.pings == 1
    assert calls == [("execute", "SELECT 1")]


async def test_a_dead_pooled_connection_is_replaced_without_failing(
    migrated_database,
):
    engine = build_engine()
    killer = build_engine(poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            pid = await connection.scalar(text("SELECT pg_backend_pid()"))
        async with killer.connect() as connection:
            # The timeout makes it wait until the backend has really exited.
            await connection.execute(
                text("SELECT pg_terminate_backend(:pid, 5000)"), {"pid": pid}
            )

        with measure() as timings:
            async with engine.connect() as connection:
                assert await connection.scalar(text("SELECT 1")) == 1
    finally:
        await killer.dispose()
        await engine.dispose()

    # The ping found it dead and the pool opened a new one transparently.
    assert (timings.pings, timings.connects) == (1, 1)


def test_the_transaction_pooler_keeps_the_original_ping(monkeypatch):
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql://user:secret@pooler.example.com:6543/app"
    )
    dialect = build_engine().sync_engine.dialect
    # Only the timing wrapper, around asyncpg's own (transaction-safe) ping.
    assert dialect.do_ping.__wrapped__.__func__ is type(dialect).do_ping
