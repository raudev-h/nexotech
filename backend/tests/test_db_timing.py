"""Database phases in ``Server-Timing``: connect, ping and query (RNF-BE-09)."""

from sqlalchemy import text

from app.core.db_timing import DbTimings, measure
from app.db.session import build_engine


async def test_first_checkout_connects_and_second_reuses_the_pool(migrated_database):
    engine = build_engine()
    try:
        with measure() as first:
            async with engine.connect() as connection:
                await connection.execute(text("SELECT 1"))
        with measure() as second:
            async with engine.connect() as connection:
                await connection.execute(text("SELECT 1"))
                await connection.execute(text("SELECT 2"))
    finally:
        await engine.dispose()

    assert (first.connects, first.pings) == (1, 0)
    assert first.connect_ms > 0
    assert (second.connects, second.pings, second.queries) == (0, 1, 2)
    assert second.ping_ms > 0 and second.query_ms > 0


async def test_nothing_is_recorded_outside_a_measured_block(migrated_database):
    engine = build_engine()
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
    finally:
        await engine.dispose()
    # No error and no shared state: the hooks are no-ops without measure().


def test_no_database_work_adds_no_entries():
    assert DbTimings().server_timing() == []


def test_entries_report_duration_and_count_per_phase():
    timings = DbTimings(
        connect_ms=0.0, connects=0, ping_ms=91.24, pings=1, query_ms=402.0, queries=4
    )
    entries = timings.server_timing()
    assert any(e.startswith("db-ping;dur=91.2") for e in entries)
    assert any(e.startswith("db-query;dur=402.0") for e in entries)
    assert any(e.startswith("db-connect;dur=0.0") for e in entries)
