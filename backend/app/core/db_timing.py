"""Database time per request, split by phase, for ``Server-Timing``.

Three phases, so one request tells where the time goes:

- ``connect``: opening a new physical connection (TCP, TLS, auth, codecs).
  Zero on a request served by a pooled connection: that is the signal that
  the pool is being reused.
- ``ping``: ``pool_pre_ping`` before handing out a pooled connection. With
  asyncpg it is BEGIN + ``;`` + ROLLBACK, three round trips.
- ``query``: statements sent by the application (including the implicit BEGIN
  and, the first time on a connection, the prepare of each statement).

Whatever is left of ``app`` is Python work, serialization and the final
COMMIT/ROLLBACK, which SQLAlchemy does not report as a statement.

The timings live in a ``ContextVar`` opened by the middleware. SQLAlchemy runs
its sync events in a greenlet that shares the request's context, so the
events see the same object. Outside a request (seed, scripts) nothing is
recorded.
"""

import time
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any

from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncEngine

_CONNECT_STARTED = "db_timing_connect_started"
_QUERY_STARTED = "db_timing_query_started"


@dataclass
class DbTimings:
    connect_ms: float = 0.0
    connects: int = 0
    ping_ms: float = 0.0
    pings: int = 0
    query_ms: float = 0.0
    queries: int = 0

    def server_timing(self) -> list[str]:
        """``Server-Timing`` entries for the database phases of a request.

        Nothing when the request did not touch the database. Otherwise all
        three phases, even at zero: ``db-connect;dur=0.0`` is the proof that
        the pooled connection was reused.
        """
        if not (self.connects or self.pings or self.queries):
            return []
        return [
            f'db-connect;dur={self.connect_ms:.1f};desc="{self.connects}"',
            f'db-ping;dur={self.ping_ms:.1f};desc="{self.pings}"',
            f'db-query;dur={self.query_ms:.1f};desc="{self.queries}"',
        ]


_current: ContextVar[DbTimings | None] = ContextVar("db_timings", default=None)


@contextmanager
def measure() -> Iterator[DbTimings]:
    """Collect the database timings of everything run inside the block."""
    timings = DbTimings()
    token = _current.set(timings)
    try:
        yield timings
    finally:
        _current.reset(token)


def _record(phase: str, started: float) -> None:
    timings = _current.get()
    if timings is None:
        return
    elapsed_ms = (time.perf_counter() - started) * 1000
    setattr(timings, f"{phase}_ms", getattr(timings, f"{phase}_ms") + elapsed_ms)
    count_attr = {"connect": "connects", "ping": "pings", "query": "queries"}[phase]
    setattr(timings, count_attr, getattr(timings, count_attr) + 1)


def instrument(engine: AsyncEngine) -> None:
    """Attach the timing hooks to a new engine (call it once per engine)."""
    sync_engine = engine.sync_engine

    @event.listens_for(sync_engine, "do_connect")
    def _before_connect(dialect, connection_record, cargs, cparams) -> None:
        connection_record.info[_CONNECT_STARTED] = time.perf_counter()

    @event.listens_for(sync_engine, "connect")
    def _after_connect(dbapi_connection, connection_record) -> None:
        started = connection_record.info.pop(_CONNECT_STARTED, None)
        if started is not None:
            _record("connect", started)

    @event.listens_for(sync_engine, "before_cursor_execute")
    def _before_query(conn, cursor, statement, parameters, context, many) -> None:
        conn.info.setdefault(_QUERY_STARTED, []).append(time.perf_counter())

    @event.listens_for(sync_engine, "after_cursor_execute")
    def _after_query(conn, cursor, statement, parameters, context, many) -> None:
        _record("query", conn.info[_QUERY_STARTED].pop())

    # The pool has no "before/after ping" event: wrap this engine's dialect
    # instance (each engine has its own, so nothing global is patched).
    dialect = sync_engine.dialect
    original_ping = dialect.do_ping

    def timed_ping(dbapi_connection: Any) -> bool:
        started = time.perf_counter()
        try:
            return original_ping(dbapi_connection)
        finally:
            _record("ping", started)

    timed_ping.__wrapped__ = original_ping  # type: ignore[attr-defined]
    dialect.do_ping = timed_ping  # type: ignore[method-assign]
