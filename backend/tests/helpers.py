"""Builders shared by the job opening and application tests."""

import asyncio
import uuid
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import UTC, datetime

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event, select

from app.models import Application, JobOpening, Recruiter, Skill, SkillEvidence
from app.models.enums import (
    AnalysisStatus,
    ApplicationStage,
    CodeHostingProvider,
    EvidenceSource,
    PreferredLanguage,
)
from app.schemas.job_openings import JobOpeningCreate
from app.seed.loader import load_catalog, seed_catalog
from app.services import job_openings as job_openings_service

DESCRIPTION = "Buscamos backend Python para APIs con FastAPI.\nRemoto, equipo pequeño."


def payload(skills: dict[str, uuid.UUID], **overrides) -> dict:
    data = {
        "title": "Backend Python semi-senior",
        "description": DESCRIPTION,
        "seniority_level": "semi_senior",
        "work_mode": "remote",
        "location": None,
        "requirements": [
            {"skill_id": str(skills["fastapi"]), "requirement_type": "required"},
            {"skill_id": str(skills["postgresql"]), "requirement_type": "required"},
            {"skill_id": str(skills["docker"]), "requirement_type": "preferred"},
        ],
    }
    return data | overrides


async def create(
    db_session, recruiter: Recruiter, skills: dict[str, uuid.UUID], **overrides
) -> JobOpening:
    return await job_openings_service.create(
        db_session,
        JobOpeningCreate.model_validate(payload(skills, **overrides)),
        recruiter,
    )


async def published_opening(
    db_session, recruiter: Recruiter, skills: dict[str, uuid.UUID]
) -> JobOpening:
    opening = await create(db_session, recruiter, skills)
    await job_openings_service.publish(db_session, str(opening.id))
    return opening


async def seed_published_opening(session) -> tuple[JobOpening, dict[str, uuid.UUID]]:
    """Seed catalog plus a published opening of the only recruiter, without commit.

    For the ``committed_*`` tests, which seed through their own session.
    """
    recruiter = (await session.scalars(select(Recruiter))).one()
    await seed_catalog(session, load_catalog())
    slugs = {s.slug: s.id for s in (await session.scalars(select(Skill))).all()}
    return await published_opening(session, recruiter, slugs), slugs


async def closed_opening(
    db_session, recruiter: Recruiter, skills: dict[str, uuid.UUID]
) -> JobOpening:
    opening = await published_opening(db_session, recruiter, skills)
    await job_openings_service.close(db_session, str(opening.id))
    return opening


def asgi_client(app: FastAPI) -> AsyncClient:
    """In-process HTTP client (replaces Starlette's deprecated TestClient)."""
    return AsyncClient(
        transport=ASGITransport(app=app, raise_app_exceptions=False),
        base_url="http://test",
    )


async def add_application(
    db_session,
    job_opening_id: uuid.UUID,
    email: str = "lucia@example.com",
    *,
    stage: ApplicationStage | None = None,
    created_at: datetime | None = None,
    declared_skill_ids: Sequence[uuid.UUID] = (),
    github_username: str | None = None,
    rejection_reasons: list[str] | None = None,
    rejection_internal_note: str | None = None,
) -> Application:
    """Insert an application straight with the model (bypasses the service).

    The database stores emails in lowercase (``email_is_lowercase``), so ``email``
    must already be lowercase. With an account, consent and ``analysis_status``
    are set to satisfy the CHECKs; a rejected stage without reasons gets
    ``["other"]``. Flushes, does not commit.
    """
    has_accounts = bool(github_username)
    application = Application(
        job_opening_id=job_opening_id,
        candidate_name="Lucía Gómez",
        candidate_email=email,
        preferred_language=PreferredLanguage.ES,
        tracking_token_hash=uuid.uuid4().hex + uuid.uuid4().hex,
        github_username=github_username,
        repo_analysis_consent=has_accounts,
        analysis_status=(
            AnalysisStatus.PENDING if has_accounts else AnalysisStatus.NOT_APPLICABLE
        ),
        rejection_internal_note=rejection_internal_note,
    )
    if created_at is not None:
        application.created_at = created_at
    if stage is not None:
        application.stage = stage
        if stage == ApplicationStage.REJECTED and not rejection_reasons:
            rejection_reasons = ["other"]  # ck_applications_rejected_has_reasons
    if rejection_reasons:
        application.rejection_reasons = rejection_reasons
    db_session.add(application)
    await db_session.flush()
    for skill_id in declared_skill_ids:
        db_session.add(
            SkillEvidence(
                application_id=application.id,
                skill_id=skill_id,
                source=EvidenceSource.DECLARED,
            )
        )
    await db_session.flush()
    return application


@contextmanager
def count_statements(session) -> Iterator[list[str]]:
    """Collect every SQL statement sent to the database inside the ``with``."""
    statements: list[str] = []

    def capture(conn, cursor, statement, *args):
        statements.append(statement)

    sync_engine = session.bind.sync_engine
    event.listen(sync_engine, "before_cursor_execute", capture)
    try:
        yield statements
    finally:
        event.remove(sync_engine, "before_cursor_execute", capture)


MISSING_ID = "00000000-0000-4000-8000-000000000000"

DETAIL_KEYS = {
    "id",
    "job_opening",
    "candidate_name",
    "candidate_email",
    "github_username",
    "repo_analysis_consent",
    "preferred_language",
    "stage",
    "declared_skills",
    "rejection_reasons",
    "rejection_internal_note",
    "created_at",
    "updated_at",
}


SQLALCHEMY_LOGGERS = ("sqlalchemy", "sqlalchemy.engine", "sqlalchemy.engine.Engine")
GATHER_TIMEOUT_SECONDS = 20  # a failure becomes an error, never a hang


async def race(*calls):
    """Run the requests at the same time (``committed_client`` tests)."""
    return await asyncio.wait_for(
        asyncio.gather(*calls), timeout=GATHER_TIMEOUT_SECONDS
    )


def logged(caplog) -> str:
    """Message, formatted text (with tracebacks) and raw args of every record."""
    parts = [caplog.text]
    for record in caplog.records:
        parts.append(record.getMessage())
        parts.append(str(record.args))
        parts.append(str(record.exc_text or ""))
    return "\n".join(parts).lower()


def detected(application_id, skill_id, repo="zq-owner/zq-repo", path="req.txt"):
    """Detected ``SkillEvidence`` row (the CHECK needs provider and urls)."""
    return SkillEvidence(
        application_id=application_id,
        skill_id=skill_id,
        source=EvidenceSource.DETECTED,
        provider=CodeHostingProvider.GITHUB,
        repository_full_name=repo,
        repository_url=f"https://github.com/{repo}",
        file_path=path,
        evidence_url=f"https://github.com/{repo}/blob/main/{path}",
        last_activity_at=datetime(2030, 6, 1, 12, 0, tzinfo=UTC),
    )
