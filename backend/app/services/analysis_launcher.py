"""Launches analyses in the background, at most three at a time (spec 003 §6.2).

One launcher per process (``get_analysis_launcher``). The task claims the
analysis in a short committed session, then runs it with no session open.
"""

import asyncio
import logging
import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from functools import lru_cache
from typing import Literal, get_args

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.ports import GitHubReader
from app.db.session import get_sessionmaker
from app.integrations.github import new_github_reader
from app.repositories import applications as applications_repository

logger = logging.getLogger(__name__)

# "relaunch" always comes with the started_at the endpoint already claimed.
LaunchMode = Literal["created", "sweep", "relaunch"]

MAX_CONCURRENT_ANALYSES = 3

RunAnalysis = Callable[
    [uuid.UUID, datetime, GitHubReader, "async_sessionmaker[AsyncSession]"],
    Awaitable[None],
]


class AnalysisLauncher:
    def __init__(
        self,
        *,
        session_factory: "async_sessionmaker[AsyncSession] | None" = None,
        reader_factory: Callable[[], GitHubReader] | None = None,
        run: RunAnalysis | None = None,
    ) -> None:
        # Defaults are resolved on first use: building the launcher needs
        # neither a running loop nor a database.
        self._session_factory = session_factory
        self._reader_factory = reader_factory
        self._run = run
        self._semaphore = asyncio.Semaphore(MAX_CONCURRENT_ANALYSES)
        self._tasks: set[asyncio.Task[None]] = set()
        # One live task per application id (waiting for the semaphore or running).
        self._live: dict[uuid.UUID, asyncio.Task[None]] = {}

    def launch(
        self,
        application_id: uuid.UUID,
        mode: LaunchMode,
        started_at: datetime | None = None,
    ) -> None:
        if mode not in get_args(LaunchMode):
            raise ValueError(f"unknown launch mode: {mode!r}")
        if mode == "relaunch" and started_at is None:
            raise ValueError("a relaunch needs the started_at it already claimed")
        # A relaunch was already claimed by the endpoint: never drop it.
        if mode != "relaunch" and application_id in self._live:
            return
        task = asyncio.create_task(self._execute(application_id, mode, started_at))
        self._tasks.add(task)
        self._live[application_id] = task
        task.add_done_callback(lambda done: self._release(application_id, done))

    def _release(self, application_id: uuid.UUID, task: asyncio.Task[None]) -> None:
        self._tasks.discard(task)
        if self._live.get(application_id) is task:
            del self._live[application_id]

    async def shutdown(self) -> None:
        while self._tasks:
            tasks = list(self._tasks)
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    async def _execute(
        self,
        application_id: uuid.UUID,
        mode: LaunchMode,
        started_at: datetime | None,
    ) -> None:
        try:
            async with self._semaphore:
                session_factory = self._session_factory
                if session_factory is None:
                    session_factory = get_sessionmaker()
                if started_at is None:
                    async with session_factory() as session:
                        started_at = await applications_repository.claim_for_analysis(
                            session, application_id, mode, datetime.now(UTC)
                        )
                        await session.commit()
                    if started_at is None:
                        return
                reader_factory = self._reader_factory
                if reader_factory is None:
                    reader_factory = new_github_reader
                run = self._run
                if run is None:
                    # Imported here: analysis -> applications -> analysis_launcher
                    # would be a cycle at load time.
                    from app.services.analysis import run_analysis

                    run = run_analysis
                await run(application_id, started_at, reader_factory(), session_factory)
        except Exception:
            # Only the id: no candidate data in logs (spec 003 §14).
            logger.exception(
                "analysis task failed unexpectedly (application=%s)", application_id
            )


@lru_cache(maxsize=1)
def get_analysis_launcher() -> AnalysisLauncher:
    """Process-wide launcher, created on first use (like ``get_engine``)."""
    return AnalysisLauncher()
