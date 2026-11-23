"""Recruiter panel: applications of a job opening. Every route needs a session."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query

from app.api.dependencies import PaginationDep, SessionDep, get_current_recruiter
from app.models.enums import ApplicationStage
from app.schemas.applications import ApplicationSummary
from app.schemas.common import Page, error_responses
from app.services import applications as applications_service

router = APIRouter(
    prefix="/recruiter",
    tags=["recruiter applications"],
    dependencies=[Depends(get_current_recruiter)],
)

JobOpeningId = Annotated[str, Path(description="Job opening id (UUID)")]


@router.get(
    "/job-openings/{job_opening_id}/applications",
    responses=error_responses(401, 404, 422, 503),
)
async def list_applications(
    job_opening_id: JobOpeningId,
    session: SessionDep,
    pagination: PaginationDep,
    stage: Annotated[ApplicationStage | None, Query()] = None,
) -> Page[ApplicationSummary]:
    """Applications of a job opening, newest first, any stage (RF-B-09)."""
    items, total = await applications_service.list_for_job_opening(
        session,
        job_opening_id,
        offset=pagination.offset,
        limit=pagination.page_size,
        stage=stage,
    )
    return Page[ApplicationSummary](
        items=[ApplicationSummary.from_model(item) for item in items],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
    )
