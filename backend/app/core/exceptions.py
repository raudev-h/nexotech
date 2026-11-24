"""Application exceptions and the single global exception handler.

Every error the API returns is an ``AppException`` subclass. Services raise
them; repositories never raise HTTP errors. Exceptions that do not come from
our code (FastAPI request validation, Starlette 404/405, database outages and
unexpected errors) are converted to their ``AppException`` equivalent by
``to_app_exception`` and go through the same handler, so the response format
lives in one place.
"""

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import InterfaceError, OperationalError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.rate_limit import OWNERSHIP_BLOCK_DURATION
from app.schemas.common import HTML_NOT_ALLOWED_ERROR_TYPE, ErrorResponse

logger = logging.getLogger(__name__)

_REQUEST_LOCATIONS = {"body", "query", "path", "header", "cookie"}


class AppException(Exception):
    """Base of every error the API returns as ``{code, message, fields?}``."""

    status_code: int = 500
    code: str = "internal_error"
    message: str = "Internal server error"

    def __init__(
        self,
        message: str | None = None,
        fields: dict[str, list[str]] | None = None,
    ) -> None:
        self.message = message or type(self).message
        self.fields = fields
        super().__init__(self.message)


class BadRequestException(AppException):
    status_code = 400
    code = "bad_request"
    message = "The request could not be read"


class HttpErrorException(AppException):
    """Any other HTTP error raised by FastAPI or Starlette; keeps its status."""

    code = "http_error"
    message = "HTTP error"

    def __init__(self, status_code: int) -> None:
        super().__init__()
        self.status_code = status_code


class ValidationException(AppException):
    status_code = 422
    code = "validation_error"
    message = "Invalid input"


class InvalidJobRequirementsException(AppException):
    status_code = 422
    code = "invalid_job_requirements"
    message = "The job opening requirements are not valid"


class HtmlNotAllowedException(AppException):
    status_code = 422
    code = "html_not_allowed"
    message = "HTML tags are not allowed"


class ApplicationRequiresEvidenceSourceException(AppException):
    status_code = 422
    code = "application_requires_evidence_source"
    message = "The application needs a GitHub account or at least one declared skill"


class RepoAnalysisConsentRequiredException(AppException):
    status_code = 422
    code = "repo_analysis_consent_required"
    message = "Consent is required to analyze the repositories"


class InvalidDeclaredSkillsException(AppException):
    status_code = 422
    code = "invalid_declared_skills"
    message = "The declared skills are not valid"


class InvalidCodeHostAccountsException(AppException):
    status_code = 422
    code = "invalid_code_host_accounts"
    message = "The code host accounts are not valid"


class RejectionReasonRequiredException(AppException):
    status_code = 422
    code = "rejection_reason_required"
    message = "A rejection reason is required"


class InvalidCredentialsException(AppException):
    status_code = 401
    code = "invalid_credentials"
    message = "Invalid email or password"


class AuthenticationRequiredException(AppException):
    status_code = 401
    code = "authentication_required"
    message = "A valid session is required"


class TooManyAttemptsException(AppException):
    status_code = 429
    code = "too_many_attempts"
    message = "Too many failed login attempts"


class TooManyOwnershipChecksException(AppException):
    status_code = 429
    code = "too_many_ownership_checks"
    message = (
        "Too many ownership checks, wait "
        f"{int(OWNERSHIP_BLOCK_DURATION.total_seconds() // 60)} minutes "
        "before trying again"
    )


class NotFoundException(AppException):
    status_code = 404
    code = "not_found"
    message = "Resource not found"


class JobOpeningNotFoundException(NotFoundException):
    code = "job_opening_not_found"
    message = "Job opening not found"


class ApplicationNotFoundException(NotFoundException):
    code = "application_not_found"
    message = "Application not found"


class JobOpeningNotEditableException(AppException):
    status_code = 409
    code = "job_opening_not_editable"
    message = "These fields cannot be edited in the current status"


class JobOpeningNotDeletableException(AppException):
    status_code = 409
    code = "job_opening_not_deletable"
    message = "Only draft job openings can be deleted"


class InvalidStatusTransitionException(AppException):
    status_code = 409
    code = "invalid_status_transition"
    message = "Status transition not allowed"


class JobOpeningNotAcceptingApplicationsException(AppException):
    status_code = 409
    code = "job_opening_not_accepting_applications"
    message = "The job opening is not accepting applications"


class ApplicationAlreadyExistsException(AppException):
    status_code = 409
    code = "application_already_exists"
    message = "The candidate already applied to this job opening"


class InvalidStageTransitionException(AppException):
    status_code = 409
    code = "invalid_stage_transition"
    message = "Stage transition not allowed"


class AnalysisNotRelaunchableException(AppException):
    status_code = 409
    code = "analysis_not_relaunchable"
    message = "The analysis cannot be relaunched in its current status"


class ApplicationHasNoAccountsException(AppException):
    status_code = 409
    code = "application_has_no_accounts"
    message = "The application has no GitHub account to verify"


class ApplicationNotRejectedException(AppException):
    status_code = 409
    code = "application_not_rejected"
    message = "The application is not rejected"


class FeedbackAlreadyPublishedException(AppException):
    status_code = 409
    code = "feedback_already_published"
    message = "The feedback is already published and cannot change"


class FeedbackHasEditsException(AppException):
    status_code = 409
    code = "feedback_has_edits"
    message = "The draft has edits; confirm to discard them"


class MethodNotAllowedException(AppException):
    status_code = 405
    code = "method_not_allowed"
    message = "Method not allowed"


class ServiceUnavailableException(AppException):
    status_code = 503
    code = "service_unavailable"
    message = "Service temporarily unavailable"


class CodeHostUnavailableException(AppException):
    status_code = 503
    code = "code_host_unavailable"
    message = "The code host is temporarily unavailable"


class InternalServerException(AppException):
    status_code = 500
    code = "internal_error"
    message = "Internal server error"


def validation_fields(errors: Any) -> dict[str, list[str]]:
    """Pydantic errors -> ``{"field.path": ["error_type", ...]}``.

    The request location (``body``, ``query``…) is dropped from the path;
    an error on the whole body is reported under ``body``.
    """
    fields: dict[str, list[str]] = {}
    for error in errors:
        location = [str(part) for part in error.get("loc", ())]
        if location and location[0] in _REQUEST_LOCATIONS and len(location) > 1:
            location = location[1:]
        key = ".".join(location) or "body"
        codes = fields.setdefault(key, [])
        if error["type"] not in codes:
            codes.append(error["type"])
    return fields


def _from_request_validation(exc: RequestValidationError) -> AppException:
    fields = validation_fields(exc.errors())
    if any(HTML_NOT_ALLOWED_ERROR_TYPE in codes for codes in fields.values()):
        return HtmlNotAllowedException(fields=fields)
    return ValidationException(fields=fields)


def to_app_exception(exc: Exception) -> AppException:
    """Map any exception raised while handling a request to an AppException."""
    match exc:
        case AppException():
            return exc
        case RequestValidationError():
            return _from_request_validation(exc)
        case StarletteHTTPException(status_code=400):
            # e.g. FastAPI cannot read the body ("error parsing the body").
            return BadRequestException()
        case StarletteHTTPException(status_code=404):
            return NotFoundException()
        case StarletteHTTPException(status_code=405):
            return MethodNotAllowedException()
        case StarletteHTTPException(status_code=status_code):
            return HttpErrorException(status_code)
        case OperationalError() | InterfaceError() | TimeoutError() | ConnectionError():
            return ServiceUnavailableException()
        case _:
            return InternalServerException()


async def handle_exception(request: Request, exc: Exception) -> JSONResponse:
    """The only place that turns an error into an HTTP response."""
    app_exception = to_app_exception(exc)
    if app_exception.status_code >= 500 and isinstance(exc, _HANDLED_IN_PLACE):
        # The traceback goes to the log only, never to the client (RNF-BE-16).
        # Unexpected exceptions are not logged here: Starlette re-raises them
        # after this handler answers and the server logs the traceback.
        logger.error(
            "%s on %s %s",
            app_exception.code,
            request.method,
            request.url.path,
            exc_info=exc,
        )
    body = ErrorResponse(
        code=app_exception.code,
        message=app_exception.message,
        fields=app_exception.fields,
    )
    return JSONResponse(
        status_code=app_exception.status_code,
        content=body.model_dump(exclude_none=True),
    )


# Starlette's ExceptionMiddleware answers these and the error stops there.
_HANDLED_IN_PLACE: tuple[type[Exception], ...] = (
    AppException,
    RequestValidationError,
    StarletteHTTPException,
    OperationalError,
    InterfaceError,
    TimeoutError,
    ConnectionError,
)
# ``Exception`` is the catch-all for anything else: ServerErrorMiddleware uses
# this handler for the response and then re-raises for the server to log.
HANDLED_EXCEPTIONS: tuple[type[Exception], ...] = (*_HANDLED_IN_PLACE, Exception)


def register_exception_handlers(app: FastAPI) -> None:
    for exception_class in HANDLED_EXCEPTIONS:
        app.add_exception_handler(exception_class, handle_exception)
