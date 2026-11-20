import logging

from fastapi import APIRouter, Request, Response, status

from app.api.dependencies import CurrentSessionDep, SessionDep, SessionTokenDep
from app.core.client_ip import describe_forwarded_for, get_client_ip
from app.schemas.auth import LoginRequest, RecruiterOut, SessionInfo, SessionOut
from app.schemas.common import error_responses
from app.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["auth"])
logger = logging.getLogger(__name__)


@router.post("/login", responses=error_responses(401, 422, 429, 503))
async def login(
    body: LoginRequest, request: Request, session: SessionDep
) -> SessionOut:
    """Open a recruiter session. The token is returned only here (RF-B-01)."""
    # TEMPORARY (CA-B-01-07): remove with describe_forwarded_for.
    logger.info(describe_forwarded_for(request))
    issued = await auth_service.login(
        session,
        email=body.email,
        password=body.password,
        client_ip=get_client_ip(request),
    )
    return SessionOut(
        token=issued.token,
        expires_at=issued.expires_at,
        recruiter=RecruiterOut.model_validate(issued.recruiter),
    )


@router.get("/session", responses=error_responses(401, 503))
async def get_session_info(current: CurrentSessionDep) -> SessionInfo:
    """The current session, used by the SPA after a reload."""
    return SessionInfo(
        expires_at=current.expires_at,
        recruiter=RecruiterOut.model_validate(current.recruiter),
    )


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses(401, 503),
)
async def logout(
    _: CurrentSessionDep, session: SessionDep, token: SessionTokenDep
) -> Response:
    """Delete the session server-side; the token stops working (CA-B-01-04)."""
    await auth_service.logout(session, token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
