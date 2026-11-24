"""Recompute the fit cache of every application (spec 004 §7.3, §7.4).

    uv run --env-file ../.env python -m app.scripts.recompute_fit_scores

Run from ``backend/``, by hand: after deploying 004 (the cache starts empty),
before the demo, and whenever the evidence thresholds change. One transaction
per job opening: an opening that fails is rolled back and reported, and the
rest continue. The exit code is 1 if any opening failed, 0 otherwise. If an
opening fails (e.g. a deadlock with the exhausted-analysis sweep, which updates
several rows in no fixed order), just run the command again.

Logs carry only opening ids, the error class name and counts, never the error
message (it can carry candidate data).
"""

import argparse
import asyncio
import logging
import sys
import uuid
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.session import dispose_engine, get_sessionmaker
from app.repositories import applications as applications_repository
from app.services import fit_scores

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RecomputeSummary:
    recomputed_applications: int
    recomputed_openings: int
    failed_openings: list[uuid.UUID]


async def recompute_all(
    session_factory: async_sessionmaker[AsyncSession],
) -> RecomputeSummary:
    async with session_factory() as session:
        opening_ids = (
            await applications_repository.list_job_opening_ids_with_applications(
                session
            )
        )

    recomputed_applications = 0
    recomputed_openings = 0
    failed_openings: list[uuid.UUID] = []
    for opening_id in opening_ids:
        async with session_factory() as session:
            try:
                now = (await session.execute(select(func.now()))).scalar_one()
                count = await fit_scores.recompute_job_opening(
                    session, opening_id, now=now
                )
                await session.commit()
            except Exception as error:  # noqa: BLE001 - isolate each opening
                await session.rollback()
                failed_openings.append(opening_id)
                # type name only: the message may carry candidate data
                logger.warning(
                    "Fit recompute failed for opening %s (%s)",
                    opening_id,
                    type(error).__name__,
                )
                continue
        recomputed_openings += 1
        recomputed_applications += count

    logger.info(
        "Fit recompute finished: %d openings recomputed, %d applications, "
        "%d openings failed",
        recomputed_openings,
        recomputed_applications,
        len(failed_openings),
    )
    return RecomputeSummary(
        recomputed_applications, recomputed_openings, failed_openings
    )


async def _run(
    session_factory: async_sessionmaker[AsyncSession],
) -> RecomputeSummary:
    try:
        return await recompute_all(session_factory)
    finally:
        await dispose_engine()


def main(
    argv: list[str] | None = None,
    *,
    session_factory: async_sessionmaker[AsyncSession] | None = None,
) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m app.scripts.recompute_fit_scores",
        description="Recompute the fit cache of every application.",
    )
    parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    summary = asyncio.run(_run(session_factory or get_sessionmaker()))
    return 1 if summary.failed_openings else 0


if __name__ == "__main__":
    sys.exit(main())
