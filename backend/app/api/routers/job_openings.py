"""Public landing: published job openings (RF-B-05, RF-B-06)."""

from typing import Annotated

from fastapi import APIRouter, Path, Query

from app.api.dependencies import PaginationDep, SessionDep
from app.models.enums import SeniorityLevel
from app.schemas.common import Page, error_responses
from app.schemas.job_openings import JobOpeningDetail, JobOpeningSummary
from app.schemas.skills import SLUG_MAX_LENGTH, SLUG_PATTERN
from app.services import job_openings as job_openings_service

router = APIRouter(prefix="/job-openings", tags=["job openings"])


@router.get("", responses=error_responses(422, 503))
async def list_published_job_openings(
    session: SessionDep,
    pagination: PaginationDep,
    seniority_level: SeniorityLevel | None = None,
    skill: Annotated[
        str | None,
        Query(
            description="Skill slug, required or preferred",
            pattern=SLUG_PATTERN,
            max_length=SLUG_MAX_LENGTH,
        ),
    ] = None,
) -> Page[JobOpeningSummary]:
    """Published openings, newest first. An empty list is not an error."""
    items, total = await job_openings_service.list_public(
        session,
        offset=pagination.offset,
        limit=pagination.page_size,
        seniority_level=seniority_level,
        skill_slug=skill,
    )
    return Page[JobOpeningSummary](
        items=[JobOpeningSummary.from_model(item) for item in items],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
    )


@router.get("/{job_opening_id}", responses=error_responses(404, 503))
async def get_published_job_opening(
    job_opening_id: Annotated[str, Path(description="Job opening id (UUID)")],
    session: SessionDep,
) -> JobOpeningDetail:
    """Published or closed; a closed one shows ``status: closed`` (CA-B-06-04)."""
    job_opening = await job_openings_service.get_public(session, job_opening_id)
    return JobOpeningDetail.from_model(job_opening)
