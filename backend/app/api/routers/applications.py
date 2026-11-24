"""Public application form (RF-B-07) and candidate tracking by token (RF-B-08)."""

from typing import Annotated

from fastapi import APIRouter, Header, Path, Response, status

from app.api.dependencies import CodeHostVerifierDep, GitHubReaderDep, SessionDep
from app.schemas.applications import (
    ApplicationCreate,
    ApplicationCreated,
    ApplicationTracking,
    OwnershipVerification,
)
from app.schemas.common import error_responses
from app.services import applications as applications_service
from app.services import ownership as ownership_service

router = APIRouter(tags=["applications"])


@router.post(
    "/job-openings/{job_opening_id}/applications",
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(404, 409, 422, 503),
)
async def create_application(
    job_opening_id: Annotated[str, Path(description="Job opening id (UUID)")],
    body: ApplicationCreate,
    session: SessionDep,
    verifier: CodeHostVerifierDep,
    response: Response,
) -> ApplicationCreated:
    """Apply to a published opening (RF-B-07). The tracking token is shown once."""
    created = await applications_service.create(session, job_opening_id, body, verifier)
    response.headers["Cache-Control"] = "no-store"
    return ApplicationCreated.from_model(created.application, created.tracking_token)


@router.get("/applications/tracking", responses=error_responses(404, 503))
async def get_application_tracking(
    session: SessionDep,
    response: Response,
    x_tracking_token: Annotated[
        str | None,
        Header(
            alias="X-Tracking-Token",
            description="Tracking token received when applying",
        ),
    ] = None,
) -> ApplicationTracking:
    """Candidate view of an application by its tracking token (RF-B-08)."""
    application = await applications_service.get_for_tracking(session, x_tracking_token)
    response.headers["Cache-Control"] = "no-store"
    return ApplicationTracking.from_model(
        application,
        applications_service.candidate_visible_stage(application),
        applications_service.candidate_verified_profile(application),
    )


@router.post(
    "/applications/tracking/ownership-verification",
    responses=error_responses(404, 409, 429, 503),
)
async def verify_account_ownership(
    session: SessionDep,
    reader: GitHubReaderDep,
    response: Response,
    x_tracking_token: Annotated[
        str | None,
        Header(
            alias="X-Tracking-Token",
            description="Tracking token received when applying",
        ),
    ] = None,
) -> OwnershipVerification:
    """Check that the challenge code is in the bio of the GitHub account (spec 003
    §8.2). ``ownership_check`` is null when the account was already verified."""
    outcome = await ownership_service.verify(session, reader, x_tracking_token)
    response.headers["Cache-Control"] = "no-store"
    application = outcome.application
    tracking = ApplicationTracking.from_model(
        application,
        applications_service.candidate_visible_stage(application),
        applications_service.candidate_verified_profile(application),
    )
    return OwnershipVerification.from_tracking(tracking, outcome.check)
