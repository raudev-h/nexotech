"""Builders shared by the job opening and application tests."""

import uuid

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.models import Application, JobOpening, Recruiter
from app.models.enums import AnalysisStatus, PreferredLanguage
from app.schemas.job_openings import JobOpeningCreate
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
    db_session, job_opening_id: uuid.UUID, email: str = "lucia@example.com"
) -> Application:
    """Insert an application straight with the model (bypasses the service).

    The database stores emails in lowercase (``email_is_lowercase``), so ``email``
    must already be lowercase.
    """
    application = Application(
        job_opening_id=job_opening_id,
        candidate_name="Lucía Gómez",
        candidate_email=email,
        preferred_language=PreferredLanguage.ES,
        tracking_token_hash=uuid.uuid4().hex + uuid.uuid4().hex,
        analysis_status=AnalysisStatus.NOT_APPLICABLE,
    )
    db_session.add(application)
    await db_session.flush()
    return application
