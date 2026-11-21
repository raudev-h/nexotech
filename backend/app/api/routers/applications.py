"""Public application form (RF-B-07)."""

from typing import Annotated

from fastapi import APIRouter, Path, Response, status

from app.api.dependencies import CodeHostVerifierDep, SessionDep
from app.schemas.applications import ApplicationCreate, ApplicationCreated
from app.schemas.common import error_responses
from app.services import applications as applications_service

router = APIRouter(prefix="/job-openings", tags=["applications"])


@router.post(
    "/{job_opening_id}/applications",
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
