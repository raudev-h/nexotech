"""``uv run python -m app.seed [--with-demo-job-openings] [--with-demo-applications]
[--with-demo-pipeline]``.

Loads the skill catalog and, when ``SEED_RECRUITER_EMAIL`` and
``SEED_RECRUITER_PASSWORD`` are set, the demo recruiter. Never run from
migrations or from the production CI.
"""

import argparse
import asyncio
import logging
import os

from app.db.session import dispose_engine, get_sessionmaker
from app.seed.loader import (
    load_catalog,
    seed_catalog,
    seed_demo_applications,
    seed_demo_job_opening,
    seed_demo_pipeline,
    seed_recruiter,
)

logger = logging.getLogger("app.seed")


async def run(
    *,
    with_demo_job_openings: bool,
    with_demo_applications: bool,
    with_demo_pipeline: bool = False,
) -> None:
    catalog = load_catalog()
    async with get_sessionmaker()() as session:
        loaded = await seed_catalog(session, catalog)
        logger.info("Skill catalog: %d skills upserted", loaded)
        recruiter = await seed_recruiter(session, os.environ)
        if recruiter is not None:
            logger.info("Demo recruiter saved")
        if with_demo_job_openings and await seed_demo_job_opening(session, recruiter):
            logger.info("Demo job opening published")
        if with_demo_applications:
            created = await seed_demo_applications(session, os.environ)
            logger.info("Demo applications created: %d", created)
        if with_demo_pipeline:
            created = await seed_demo_pipeline(session, os.environ)
            logger.info("Demo pipeline applications created: %d", created)
    await dispose_engine()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m app.seed")
    parser.add_argument(
        "--with-demo-job-openings",
        action="store_true",
        help="also create the published demo job opening",
    )
    parser.add_argument(
        "--with-demo-applications",
        action="store_true",
        help="also create the demo applications and print their tracking links",
    )
    parser.add_argument(
        "--with-demo-pipeline",
        action="store_true",
        help="also create synthetic applications in every stage of the demo opening",
    )
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    asyncio.run(
        run(
            with_demo_job_openings=args.with_demo_job_openings,
            with_demo_applications=args.with_demo_applications,
            with_demo_pipeline=args.with_demo_pipeline,
        )
    )


if __name__ == "__main__":
    main()
