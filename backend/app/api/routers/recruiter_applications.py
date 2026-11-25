"""Recruiter panel: applications of a job opening, the detail of one and its
stage change and rejection. Every route needs a session."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path, Query, status

from app.api.dependencies import (
    LLMProviderDep,
    PaginationDep,
    SessionDep,
    get_current_recruiter,
)
from app.models import Application
from app.models.enums import ApplicationSort, ApplicationStage
from app.schemas.applications import (
    ApplicationDetail,
    ApplicationSummary,
    FeedbackGenerateRequest,
    FeedbackTextRequest,
    RejectRequest,
    StageChangeRequest,
)
from app.schemas.common import Page, error_responses
from app.services import analysis as analysis_service
from app.services import applications as applications_service

router = APIRouter(
    prefix="/recruiter",
    tags=["recruiter applications"],
    dependencies=[Depends(get_current_recruiter)],
)

JobOpeningId = Annotated[str, Path(description="Job opening id (UUID)")]
ApplicationId = Annotated[str, Path(description="Application id (UUID)")]


@router.get(
    "/job-openings/{job_opening_id}/applications",
    responses=error_responses(401, 404, 422, 503),
)
async def list_applications(
    job_opening_id: JobOpeningId,
    session: SessionDep,
    pagination: PaginationDep,
    stage: Annotated[ApplicationStage | None, Query()] = None,
    sort: Annotated[ApplicationSort, Query()] = ApplicationSort.NEWEST,
    only_covering_required_skills: Annotated[
        Literal["true", "false"], Query()
    ] = "false",
) -> Page[ApplicationSummary]:
    """Applications of a job opening, newest first by default, any stage (RF-B-09)."""
    items, total = await applications_service.list_for_job_opening(
        session,
        job_opening_id,
        offset=pagination.offset,
        limit=pagination.page_size,
        stage=stage,
        sort=sort,
        only_covering=only_covering_required_skills == "true",
    )
    return Page[ApplicationSummary](
        items=[
            ApplicationSummary.from_model(
                item, applications_service.feedback_overdue(item)
            )
            for item in items
        ],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
    )


@router.get(
    "/applications/{application_id}",
    responses=error_responses(401, 404, 503),
)
async def get_application(
    application_id: ApplicationId,
    session: SessionDep,
) -> ApplicationDetail:
    """Detail of an application, whatever its opening status (RF-B-09)."""
    application = await applications_service.get_for_recruiter(session, application_id)
    return ApplicationDetail.from_model(
        application,
        applications_service.recruiter_verified_profile(application),
        applications_service.fit_detail(application),
        applications_service.feedback_overdue(application),
    )


@router.post(
    "/applications/{application_id}/stage",
    responses=error_responses(401, 404, 409, 422, 503),
)
async def change_application_stage(
    application_id: ApplicationId,
    body: StageChangeRequest,
    session: SessionDep,
) -> ApplicationDetail:
    """Moves the application forward; skipping stages is allowed (RF-B-09, RF-F3-04)."""
    application = await applications_service.change_stage(
        session, application_id, ApplicationStage(body.stage)
    )
    return ApplicationDetail.from_model(
        application,
        applications_service.recruiter_verified_profile(application),
        applications_service.fit_detail(application),
        applications_service.feedback_overdue(application),
    )


@router.post(
    "/applications/{application_id}/reject",
    responses=error_responses(401, 404, 409, 422, 503),
)
async def reject_application(
    application_id: ApplicationId,
    body: RejectRequest,
    session: SessionDep,
    provider: LLMProviderDep,
) -> ApplicationDetail:
    """Rejects with at least one reason; rejected is final (RF-B-09, RF-F6-01)."""
    application = await applications_service.reject(
        session, application_id, body, provider
    )
    return ApplicationDetail.from_model(
        application,
        applications_service.recruiter_verified_profile(application),
        applications_service.fit_detail(application),
        applications_service.feedback_overdue(application),
    )


@router.post(
    "/applications/{application_id}/analysis",
    status_code=status.HTTP_202_ACCEPTED,
    responses=error_responses(401, 404, 409, 503),
)
async def relaunch_application_analysis(
    application_id: ApplicationId,
    session: SessionDep,
) -> ApplicationDetail:
    """Relaunches a failed analysis; the response is the detail already in
    ``running`` (spec 003 §6.4, CA-API-36)."""
    application = await analysis_service.relaunch(session, application_id)
    return ApplicationDetail.from_model(
        application,
        applications_service.recruiter_verified_profile(application),
        applications_service.fit_detail(application),
        applications_service.feedback_overdue(application),
    )


def _detail(application: Application) -> ApplicationDetail:
    return ApplicationDetail.from_model(
        application,
        applications_service.recruiter_verified_profile(application),
        applications_service.fit_detail(application),
        applications_service.feedback_overdue(application),
    )


@router.put(
    "/applications/{application_id}/feedback",
    responses=error_responses(401, 404, 409, 422, 503),
)
async def save_feedback(
    application_id: ApplicationId,
    body: FeedbackTextRequest,
    session: SessionDep,
) -> ApplicationDetail:
    """Saves the feedback text as sent (RF-F6-04.1, .2)."""
    return _detail(
        await applications_service.save_feedback(session, application_id, body.text)
    )


@router.post(
    "/applications/{application_id}/feedback/generate",
    responses=error_responses(401, 404, 409, 422, 503),
)
async def generate_feedback(
    application_id: ApplicationId,
    session: SessionDep,
    provider: LLMProviderDep,
    body: FeedbackGenerateRequest,
) -> ApplicationDetail:
    """Generates or regenerates the draft (RF-F6-02.10, .20, .21)."""
    discard_edits = body.discard_edits
    return _detail(
        await applications_service.generate_feedback(
            session, application_id, provider, discard_edits=discard_edits
        )
    )


@router.post(
    "/applications/{application_id}/feedback/publish",
    responses=error_responses(401, 404, 409, 422, 503),
)
async def publish_feedback(
    application_id: ApplicationId,
    body: FeedbackTextRequest,
    session: SessionDep,
) -> ApplicationDetail:
    """Publishes the sent text to the candidate (RF-F6-04.4, .6, .8)."""
    return _detail(
        await applications_service.publish_feedback(session, application_id, body.text)
    )
