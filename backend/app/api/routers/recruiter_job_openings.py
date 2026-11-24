"""Recruiter panel: job openings in any status. Every route needs a session."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Response, status

from app.api.dependencies import (
    CurrentRecruiterDep,
    PaginationDep,
    SessionDep,
    get_current_recruiter,
)
from app.models.enums import JobOpeningStatus
from app.schemas.common import Page, error_responses
from app.schemas.job_openings import (
    JobOpeningCreate,
    JobOpeningDetail,
    JobOpeningSummary,
    JobOpeningUpdate,
)
from app.services import job_openings as job_openings_service

router = APIRouter(
    prefix="/recruiter/job-openings",
    tags=["recruiter job openings"],
    dependencies=[Depends(get_current_recruiter)],
)

JobOpeningId = Annotated[str, Path(description="Job opening id (UUID)")]


@router.get("", responses=error_responses(401, 422, 503))
async def list_job_openings(
    session: SessionDep,
    pagination: PaginationDep,
    status_filter: Annotated[JobOpeningStatus | None, Query(alias="status")] = None,
) -> Page[JobOpeningSummary]:
    """Every job opening of the team, last updated first (CA-B-04-06, 07)."""
    items, total = await job_openings_service.list_for_recruiter(
        session,
        offset=pagination.offset,
        limit=pagination.page_size,
        status=status_filter,
    )
    return Page[JobOpeningSummary](
        items=[JobOpeningSummary.from_model(item) for item in items],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
    )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(401, 422, 503),
)
async def create_job_opening(
    body: JobOpeningCreate, session: SessionDep, recruiter: CurrentRecruiterDep
) -> JobOpeningDetail:
    """Create a draft (CA-B-03-08)."""
    job_opening = await job_openings_service.create(session, body, recruiter)
    return JobOpeningDetail.from_model(job_opening)


@router.get("/{job_opening_id}", responses=error_responses(401, 404, 503))
async def get_job_opening(
    job_opening_id: JobOpeningId, session: SessionDep
) -> JobOpeningDetail:
    """Any status, drafts included (RF-B-11)."""
    job_opening = await job_openings_service.get_for_recruiter(session, job_opening_id)
    return JobOpeningDetail.from_model(job_opening)


@router.patch("/{job_opening_id}", responses=error_responses(401, 404, 409, 422, 503))
async def update_job_opening(
    job_opening_id: JobOpeningId, body: JobOpeningUpdate, session: SessionDep
) -> JobOpeningDetail:
    """Draft: any field. Published: title and description. Closed: none."""
    job_opening = await job_openings_service.update(session, job_opening_id, body)
    return JobOpeningDetail.from_model(job_opening)


@router.delete(
    "/{job_opening_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses(401, 404, 409, 503),
)
async def delete_job_opening(
    job_opening_id: JobOpeningId, session: SessionDep
) -> Response:
    """Only drafts can be deleted (CA-B-04-04)."""
    await job_openings_service.delete(session, job_opening_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{job_opening_id}/publish", responses=error_responses(401, 404, 409, 503))
async def publish_job_opening(
    job_opening_id: JobOpeningId, session: SessionDep
) -> JobOpeningDetail:
    """draft -> published."""
    job_opening = await job_openings_service.publish(session, job_opening_id)
    return JobOpeningDetail.from_model(job_opening)


@router.post("/{job_opening_id}/close", responses=error_responses(401, 404, 409, 503))
async def close_job_opening(
    job_opening_id: JobOpeningId, session: SessionDep
) -> JobOpeningDetail:
    """published -> closed. Applications are kept."""
    job_opening = await job_openings_service.close(session, job_opening_id)
    return JobOpeningDetail.from_model(job_opening)
