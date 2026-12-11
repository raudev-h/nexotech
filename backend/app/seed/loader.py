"""Idempotent seed data (RF-B-02, RNF-BE-27).

Running the seed twice leaves the database unchanged: rows are upserted by
their natural key and nothing is ever deleted.
"""

import logging
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from pydantic import TypeAdapter, ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_session_token, new_session_token
from app.models import Application, Recruiter, SkillEvidence
from app.models.enums import (
    AnalysisStatus,
    ApplicationStage,
    EvidenceSource,
    PreferredLanguage,
    RejectionReason,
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
from app.services import fit_scores as fit_scores_service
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
DEFAULT_FRONTEND_URL = "https://nexotech.anielvarela64.workers.dev"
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


@dataclass(frozen=True)
class DemoPipelineCandidate:
    """One synthetic application of ``--with-demo-pipeline``.

    ``applied_days_ago`` and ``updated_days_ago`` place it in time relative to
    the seed run; ``reasons`` only for ``rejected`` (``rejected_has_reasons``).
    """

    name: str
    email: str
    language: PreferredLanguage
    skills: tuple[str, ...]
    stage: ApplicationStage
    applied_days_ago: int
    updated_days_ago: int
    reasons: tuple[RejectionReason, ...] = ()
    internal_note: str | None = None


_ES = PreferredLanguage.ES
_EN = PreferredLanguage.EN
_Stage = ApplicationStage
_Reason = RejectionReason

# Synthetic people (RNF-BE-31): invented names of varied origins, reserved
# example domains and no GitHub account, so nothing is analysed and nobody real
# is involved. Only declared skills: on the demo opening the fit goes from 0 to
# 25 (spec 004 §7.1), with different scores to see the best_fit order.
DEMO_PIPELINE_CANDIDATES = (
    DemoPipelineCandidate(
        "Lucía Fernández Ortega", "lucia.fernandez@example.com", _ES,
        ("python", "fastapi", "postgresql", "docker"), _Stage.OFFER, 27, 1,
    ),
    DemoPipelineCandidate(
        "Mateo Rodríguez", "mateo.rodriguez@example.org", _ES,
        ("fastapi", "postgresql"), _Stage.INTERVIEW, 24, 3,
    ),
    DemoPipelineCandidate(
        "Valentina Gómez Ríos", "valentina.gomez@example.net", _EN,
        ("fastapi", "postgresql", "docker"), _Stage.INTERVIEW, 21, 2,
    ),
    DemoPipelineCandidate(
        "Tomás Ibarra", "tomas.ibarra@example.com", _ES,
        ("postgresql", "redis", "docker"), _Stage.INTERVIEW, 19, 4,
    ),
    DemoPipelineCandidate(
        "Aiyana Morales", "aiyana.morales@example.org", _ES,
        ("python", "fastapi", "docker"), _Stage.IN_REVIEW, 16, 6,
    ),
    DemoPipelineCandidate(
        "Kwame Mensah", "kwame.mensah@example.net", _EN,
        ("postgresql", "django"), _Stage.IN_REVIEW, 14, 5,
    ),
    DemoPipelineCandidate(
        "Camila Duarte", "camila.duarte@example.com", _ES,
        ("fastapi",), _Stage.IN_REVIEW, 11, 2,
    ),
    DemoPipelineCandidate(
        "Elena Petrova", "elena.petrova@example.org", _EN,
        ("fastapi", "postgresql", "aws"), _Stage.IN_REVIEW, 9, 1,
    ),
    DemoPipelineCandidate(
        "Diego Alonso Pérez", "diego.alonso@example.net", _ES,
        ("java", "spring-boot", "mysql"), _Stage.REJECTED, 25, 18,
        (_Reason.MISSING_REQUIRED_SKILLS,),
    ),
    DemoPipelineCandidate(
        "Priya Nair", "priya.nair@example.com", _EN,
        ("python", "flask", "postgresql"), _Stage.REJECTED, 20, 12,
        (_Reason.SENIORITY_MISMATCH, _Reason.OTHER),
        "Perfil interesante para una vacante junior más adelante.",
    ),
    DemoPipelineCandidate(
        "Joaquín Silva", "joaquin.silva@example.org", _ES,
        ("fastapi", "postgresql", "docker"), _Stage.REJECTED, 13, 2,
        (_Reason.POSITION_FILLED,),
    ),
    DemoPipelineCandidate(
        "Sofía Herrera", "sofia.herrera@example.net", _ES,
        ("fastapi", "react"), _Stage.RECEIVED, 6, 6,
    ),
    DemoPipelineCandidate(
        "Wei Chen", "wei.chen@example.com", _EN,
        ("postgresql", "docker", "go"), _Stage.RECEIVED, 4, 4,
    ),
    DemoPipelineCandidate(
        "Fatima Zahra El Idrissi", "fatima.elidrissi@example.org", _ES,
        ("docker", "kubernetes"), _Stage.RECEIVED, 3, 3,
    ),
    DemoPipelineCandidate(
        "Amara Okafor", "amara.okafor@example.net", _EN,
        ("javascript", "nodejs", "mongodb"), _Stage.RECEIVED, 2, 2,
    ),
    DemoPipelineCandidate(
        "Noor Haddad", "noor.haddad@example.com", _EN,
        ("python", "pytest"), _Stage.RECEIVED, 0, 0,
    ),
)  # fmt: skip


async def seed_demo_pipeline(session: AsyncSession, environ: Mapping[str, str]) -> int:
    """Synthetic applications in every stage of the demo opening.

    For trying the recruiter panel with real data: each stage, rejection
    reasons, staggered dates and the fit cache computed as on creation (spec 004
    §7.2). Idempotent by email. Prints the tracking links like
    ``seed_demo_applications``. Returns how many were created.
    """
    frontend_url = (environ.get(SEED_FRONTEND_URL) or "").strip().rstrip(
        "/"
    ) or DEFAULT_FRONTEND_URL
    job_opening_id = await job_openings_repository.get_id_by_title(
        session, DEMO_JOB_OPENING_TITLE
    )
    if job_opening_id is None:
        logger.warning("No demo job opening: the demo pipeline was not created")
        return 0

    present = await applications_repository.existing_emails(
        session, job_opening_id, [c.email for c in DEMO_PIPELINE_CANDIDATES]
    )
    pending = [c for c in DEMO_PIPELINE_CANDIDATES if c.email not in present]
    if len(pending) < len(DEMO_PIPELINE_CANDIDATES):
        logger.warning(
            "%d demo pipeline applications already existed: their tracking links "
            "cannot be recovered",
            len(DEMO_PIPELINE_CANDIDATES) - len(pending),
        )
    if not pending:
        return 0

    skills = await skills_repository.get_by_slugs(
        session, {slug for candidate in pending for slug in candidate.skills}
    )
    # Database clock, like recompute_fit's callers (spec 004 §7.2, M-24).
    now: datetime = await session.scalar(select(func.now()))
    created: list[tuple[Application, DemoPipelineCandidate, str]] = []
    for candidate in pending:
        token = new_session_token()
        application = Application(
            job_opening_id=job_opening_id,
            candidate_name=candidate.name,
            candidate_email=candidate.email,
            github_username=None,
            repo_analysis_consent=False,
            preferred_language=candidate.language,
            stage=candidate.stage,
            rejection_reasons=[reason.value for reason in candidate.reasons],
            rejection_internal_note=candidate.internal_note,
            tracking_token_hash=hash_session_token(token),
            analysis_status=AnalysisStatus.NOT_APPLICABLE,
            created_at=now - timedelta(days=candidate.applied_days_ago),
            updated_at=now - timedelta(days=candidate.updated_days_ago),
            skill_evidence=[
                SkillEvidence(skill_id=skills[slug].id, source=EvidenceSource.DECLARED)
                for slug in candidate.skills
            ],
        )
        await applications_repository.add(session, application)
        created.append((application, candidate, token))
    await session.flush()

    for application, _, _ in created:
        await fit_scores_service.recompute_fit(session, application.id, now=now)
    # Writing the cache moves updated_at to now (onupdate); put back the date of
    # the last stage change so the list shows a real timeline. In a second flush:
    # reassigning the value it had before the cache write is not a change.
    await session.flush()
    for application, candidate, _ in created:
        application.updated_at = now - timedelta(days=candidate.updated_days_ago)
    await session.commit()
    for *_, token in created:
        print(f"{frontend_url}/tracking#{token}")
    return len(created)
