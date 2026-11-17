"""Builders shared by the job opening tests."""

import uuid

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.models import JobOpening, Recruiter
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


def asgi_client(app: FastAPI) -> AsyncClient:
    """In-process HTTP client (replaces Starlette's deprecated TestClient)."""
    return AsyncClient(
        transport=ASGITransport(app=app, raise_app_exceptions=False),
        base_url="http://test",
    )
