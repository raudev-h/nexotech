"""Version 1 of the API: every feature router hangs from ``/v1``."""

from fastapi import APIRouter

from app.api.routers import (
    applications,
    auth,
    job_openings,
    recruiter_applications,
    recruiter_job_openings,
    skills,
)

v1_router = APIRouter(prefix="/v1")
v1_router.include_router(auth.router)
v1_router.include_router(skills.router)
v1_router.include_router(job_openings.router)
v1_router.include_router(applications.router)
v1_router.include_router(recruiter_job_openings.router)
v1_router.include_router(recruiter_applications.router)
