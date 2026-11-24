"""Idempotent seed data (RF-B-02, RNF-BE-27).

Running the seed twice leaves the database unchanged: rows are upserted by
their natural key and nothing is ever deleted.
"""

import logging
from collections.abc import Mapping
from pathlib import Path

from pydantic import TypeAdapter, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_session_token, new_session_token
from app.models import Application, Recruiter, SkillEvidence
from app.models.enums import (
    AnalysisStatus,
    ApplicationStage,
    EvidenceSource,
    PreferredLanguage,
    RequirementType,
    SeniorityLevel,
    WorkMode,
)
from app.repositories import applications as applications_repository
from app.repositories import job_openings as job_openings_repository
from app.repositories import skills as skills_repository
from app.schemas.applications import GitHubUsername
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


SEED_DEMO_GITHUB_USERNAME = "SEED_DEMO_GITHUB_USERNAME"
SEED_FRONTEND_URL = "SEED_FRONTEND_URL"
DEFAULT_FRONTEND_URL = "https://nexotech-3ii.pages.dev"
_github_username_adapter = TypeAdapter(GitHubUsername)

# Synthetic candidates (spec 003 §13.2; RNF-BE-31): invented names, reserved
# example domains, distinct declared skills. Nothing of third parties.
# The account candidate declares Docker: the demo repos have no proof of it,
# so it shows in declared_only_skills (spec 003 CA-F1-02-11).
DEMO_ACCOUNT_CANDIDATE = ("Demo Cuenta", "demo.cuenta@example.com", ("docker",))
DEMO_DECLARED_CANDIDATES = (
    ("Demo Alba", "demo.alba@example.com", ("python", "fastapi", "postgresql")),
    ("Demo Bruno", "demo.bruno@example.org", ("javascript", "react", "docker")),
    ("Demo Carla", "demo.carla@example.net", ("java", "spring-boot", "mysql")),
)


async def seed_demo_applications(
    session: AsyncSession, environ: Mapping[str, str]
) -> int:
    """Demo applications on the demo opening (spec 003 §13.2).

    Created in ``pending`` (the production sweep analyses them, §6.2) and never
    verified. Prints one tracking link per new application with ``print()``: the
    token must not go through logging. Returns how many were created.
    """
    raw_username = (environ.get(SEED_DEMO_GITHUB_USERNAME) or "").strip()
    username = ""
    if raw_username:
        try:
            username = _github_username_adapter.validate_python(raw_username) or ""
        except ValidationError:
            # Never log the value, only the variable name.
            logger.warning(
                "%s is not a valid GitHub username: treated as unset",
                SEED_DEMO_GITHUB_USERNAME,
            )
    frontend_url = (environ.get(SEED_FRONTEND_URL) or "").strip().rstrip(
        "/"
    ) or DEFAULT_FRONTEND_URL
    job_opening_id = await job_openings_repository.get_id_by_title(
        session, DEMO_JOB_OPENING_TITLE
    )
    if job_opening_id is None:
        logger.warning("No demo job opening: the demo applications were not created")
        return 0
    if not username and not raw_username:
        logger.warning(
            "%s is not set: only the applications with declared skills were created",
            SEED_DEMO_GITHUB_USERNAME,
        )

    slugs = {
        slug
        for *_, skill_slugs in (*DEMO_DECLARED_CANDIDATES, DEMO_ACCOUNT_CANDIDATE)
        for slug in skill_slugs
    }
    skills = await skills_repository.get_by_slugs(session, slugs)
    candidates: list[tuple[str, str, str | None, tuple[str, ...]]] = [
        (name, email, None, skill_slugs)
        for name, email, skill_slugs in DEMO_DECLARED_CANDIDATES
    ]
    if username:
        name, email, skill_slugs = DEMO_ACCOUNT_CANDIDATE
        candidates.append((name, email, username, skill_slugs))

    present = await applications_repository.existing_emails(
        session, job_opening_id, [email for _, email, _, _ in candidates]
    )
    tokens: list[str] = []
    skipped = 0
    for name, email, github_username, skill_slugs in candidates:
        if email in present:
            skipped += 1
            continue
        token = new_session_token()
        await applications_repository.add(
            session,
            Application(
                job_opening_id=job_opening_id,
                candidate_name=name,
                candidate_email=email,
                github_username=github_username,
                repo_analysis_consent=github_username is not None,
                preferred_language=PreferredLanguage.ES,
                stage=ApplicationStage.RECEIVED,
                tracking_token_hash=hash_session_token(token),
                analysis_status=(
                    AnalysisStatus.NOT_APPLICABLE
                    if github_username is None
                    else AnalysisStatus.PENDING
                ),
                skill_evidence=[
                    SkillEvidence(
                        skill_id=skills[slug].id, source=EvidenceSource.DECLARED
                    )
                    for slug in skill_slugs
                ],
            ),
        )
        tokens.append(token)
    await session.commit()
    if skipped:
        logger.warning(
            "%d demo applications already existed: their tracking links cannot "
            "be recovered",
            skipped,
        )
    for token in tokens:
        print(f"{frontend_url}/tracking#{token}")
    return len(tokens)
