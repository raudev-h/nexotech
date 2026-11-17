"""Idempotent seed data (RF-B-02, RNF-BE-27).

Running the seed twice leaves the database unchanged: rows are upserted by
their natural key and nothing is ever deleted.
"""

import logging
from collections.abc import Mapping
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Recruiter
from app.models.enums import RequirementType, SeniorityLevel, WorkMode
from app.repositories import job_openings as job_openings_repository
from app.repositories import skills as skills_repository
from app.schemas.auth import RecruiterAccount
from app.schemas.job_openings import JobOpeningCreate, RequirementIn
from app.schemas.skills import SkillCatalogSeed, SkillSeed
from app.services import job_openings as job_openings_service
from app.services import recruiters as recruiters_service

logger = logging.getLogger("app.seed")

CATALOG_PATH = Path(__file__).with_name("skills.json")
SEED_RECRUITER_EMAIL = "SEED_RECRUITER_EMAIL"
SEED_RECRUITER_PASSWORD = "SEED_RECRUITER_PASSWORD"
DEMO_RECRUITER_FULL_NAME = "Demo Recruiter"


def load_catalog(path: Path = CATALOG_PATH) -> list[SkillSeed]:
    """Parse and validate the whole file before anything touches the database."""
    return SkillCatalogSeed.model_validate_json(path.read_text(encoding="utf-8")).root


async def seed_catalog(session: AsyncSession, catalog: list[SkillSeed]) -> int:
    await skills_repository.upsert_by_slug(session, catalog)
    await session.commit()
    return len(catalog)


async def seed_recruiter(
    session: AsyncSession, environ: Mapping[str, str]
) -> Recruiter | None:
    """Demo recruiter from SEED_RECRUITER_* (never from the repo, RNF-BE-01)."""
    email = environ.get(SEED_RECRUITER_EMAIL)
    password = environ.get(SEED_RECRUITER_PASSWORD)
    if not email or not password:
        logger.warning(
            "%s or %s is not set: the demo recruiter was not created",
            SEED_RECRUITER_EMAIL,
            SEED_RECRUITER_PASSWORD,
        )
        return None
    try:
        account = RecruiterAccount(
            email=email, full_name=DEMO_RECRUITER_FULL_NAME, password=password
        )
    except ValidationError as error:
        # Only the field names: the values may include the password.
        invalid = sorted({str(item["loc"][0]) for item in error.errors()})
        logger.error(
            "Invalid %s in SEED_RECRUITER_*: the demo recruiter was not created",
            ", ".join(invalid),
        )
        return None
    return await recruiters_service.create_or_update(
        session,
        email=account.email,
        full_name=account.full_name,
        password=account.password,
    )


DEMO_JOB_OPENING_TITLE = "Backend Python semi-senior"
DEMO_JOB_OPENING_DESCRIPTION = (
    "Buscamos una persona backend para construir y mantener APIs con FastAPI "
    "y PostgreSQL. Trabajo remoto en un equipo pequeño, con revisiones de "
    "código y despliegue continuo."
)
DEMO_JOB_OPENING_REQUIREMENTS = (
    ("fastapi", RequirementType.REQUIRED),
    ("postgresql", RequirementType.REQUIRED),
    ("docker", RequirementType.PREFERRED),
)


async def seed_demo_job_opening(
    session: AsyncSession, recruiter: Recruiter | None
) -> bool:
    """Published demo opening (demo step 2). Created once; never duplicated.

    Returns whether it was created in this run.
    """
    if recruiter is None:
        logger.warning("No demo recruiter: the demo job opening was not created")
        return False
    if await job_openings_repository.get_id_by_title(session, DEMO_JOB_OPENING_TITLE):
        return False
    skills = await skills_repository.get_by_slugs(
        session, [slug for slug, _ in DEMO_JOB_OPENING_REQUIREMENTS]
    )
    data = JobOpeningCreate(
        title=DEMO_JOB_OPENING_TITLE,
        description=DEMO_JOB_OPENING_DESCRIPTION,
        seniority_level=SeniorityLevel.SEMI_SENIOR,
        work_mode=WorkMode.REMOTE,
        requirements=[
            RequirementIn(skill_id=skills[slug].id, requirement_type=requirement_type)
            for slug, requirement_type in DEMO_JOB_OPENING_REQUIREMENTS
        ],
    )
    job_opening = await job_openings_service.create(session, data, recruiter)
    await job_openings_service.publish(session, str(job_opening.id))
    return True
