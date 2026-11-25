"""T-BE-00.04, T-BE-00.05, T-BE-00.06, T-BE-00.09: AppException and the global handler."""

import logging
from collections.abc import AsyncIterator

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import BaseModel, Field
from sqlalchemy.exc import InterfaceError, OperationalError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core import exceptions as exc
from app.core.exceptions import register_exception_handlers

UNKNOWN_SKILL_ID = "6f1c2a52-0d4e-4a57-9a53-3d1f0c6f2b11"


class Payload(BaseModel):
    title: str = Field(min_length=3)
    count: int


def build_app() -> FastAPI:
    test_app = FastAPI()
    register_exception_handlers(test_app)

    @test_app.get("/app-exception")
    async def raise_app_exception():
        raise exc.JobOpeningNotEditableException(fields={"title": ["not_editable"]})

    @test_app.get("/app-exception/invalid-declared-skills")
    async def raise_invalid_declared_skills():
        raise exc.InvalidDeclaredSkillsException(
            fields={
                "declared_skill_ids": ["duplicate_skill", "unknown_skill"],
                "unknown_skill_ids": [UNKNOWN_SKILL_ID],
            }
        )

    @test_app.get("/app-exception/code-host-unavailable")
    async def raise_code_host_unavailable():
        raise exc.CodeHostUnavailableException(
            fields={"github_username": ["unavailable"]}
        )

    @test_app.post("/validate")
    async def validate(payload: Payload):
        return payload

    @test_app.get("/teapot")
    async def teapot():
        raise StarletteHTTPException(status_code=418)

    @test_app.get("/boom")
    async def boom():
        raise RuntimeError("secret internal detail")

    @test_app.get("/db-error/{kind}")
    async def db_error(kind: str):
        errors = {
            "operational": OperationalError("SELECT 1", {}, Exception("down")),
            "interface": InterfaceError("SELECT 1", {}, Exception("closed")),
            "timeout": TimeoutError(),
            "connection": ConnectionRefusedError(),
        }
        raise errors[kind]

    return test_app


@pytest.fixture
async def http() -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=build_app(), raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.mark.parametrize(
    ("exception_class", "status_code", "code"),
    [
        (exc.BadRequestException, 400, "bad_request"),
        (exc.ValidationException, 422, "validation_error"),
        (exc.InvalidJobRequirementsException, 422, "invalid_job_requirements"),
        (exc.HtmlNotAllowedException, 422, "html_not_allowed"),
        (exc.InvalidCredentialsException, 401, "invalid_credentials"),
        (exc.AuthenticationRequiredException, 401, "authentication_required"),
        (exc.TooManyAttemptsException, 429, "too_many_attempts"),
        (exc.NotFoundException, 404, "not_found"),
        (exc.JobOpeningNotFoundException, 404, "job_opening_not_found"),
        (exc.JobOpeningNotEditableException, 409, "job_opening_not_editable"),
        (exc.JobOpeningNotDeletableException, 409, "job_opening_not_deletable"),
        (exc.InvalidStatusTransitionException, 409, "invalid_status_transition"),
        (exc.MethodNotAllowedException, 405, "method_not_allowed"),
        (exc.ServiceUnavailableException, 503, "service_unavailable"),
        (exc.InternalServerException, 500, "internal_error"),
        # T-BE-00.09, spec 002 §11
        (
            exc.ApplicationRequiresEvidenceSourceException,
            422,
            "application_requires_evidence_source",
        ),
        (
            exc.RepoAnalysisConsentRequiredException,
            422,
            "repo_analysis_consent_required",
        ),
        (exc.InvalidDeclaredSkillsException, 422, "invalid_declared_skills"),
        (exc.InvalidCodeHostAccountsException, 422, "invalid_code_host_accounts"),
        (exc.RejectionReasonRequiredException, 422, "rejection_reason_required"),
        (exc.ApplicationNotFoundException, 404, "application_not_found"),
        (
            exc.JobOpeningNotAcceptingApplicationsException,
            409,
            "job_opening_not_accepting_applications",
        ),
        (exc.ApplicationAlreadyExistsException, 409, "application_already_exists"),
        (exc.InvalidStageTransitionException, 409, "invalid_stage_transition"),
        (exc.CodeHostUnavailableException, 503, "code_host_unavailable"),
        # T-BE-00.03, spec 003 §12
        (exc.AnalysisNotRelaunchableException, 409, "analysis_not_relaunchable"),
        (
            exc.ApplicationHasNoAccountsException,
            409,
            "application_has_no_accounts",
        ),
        (exc.TooManyOwnershipChecksException, 429, "too_many_ownership_checks"),
        # T-BE-00.04, spec 005 §10
        (exc.ApplicationNotRejectedException, 409, "application_not_rejected"),
        (
            exc.FeedbackAlreadyPublishedException,
            409,
            "feedback_already_published",
        ),
        (exc.FeedbackHasEditsException, 409, "feedback_has_edits"),
    ],
)
def test_every_exception_has_a_stable_code(exception_class, status_code, code):
    instance = exception_class()
    assert isinstance(instance, exc.AppException)
    assert instance.status_code == status_code
    assert instance.code == code
    assert instance.message


def test_too_many_ownership_checks_message_says_to_wait_10_minutes():
    # spec 003 §12
    assert "10 minutes" in exc.TooManyOwnershipChecksException().message


async def test_app_exception_is_rendered_with_fields(http):
    response = await http.get("/app-exception")
    assert response.status_code == 409
    body = response.json()
    assert body["code"] == "job_opening_not_editable"
    assert body["fields"] == {"title": ["not_editable"]}
    assert body["message"]


def test_application_not_found_is_a_not_found_exception():
    # T-BE-00.09, spec 002 §11 (same family as JobOpeningNotFoundException)
    assert issubclass(exc.ApplicationNotFoundException, exc.NotFoundException)


async def test_invalid_declared_skills_is_rendered_with_fields(http):
    # T-BE-00.09, spec 002 §10.3 / §11
    response = await http.get("/app-exception/invalid-declared-skills")
    assert response.status_code == 422
    body = response.json()
    assert body == {
        "code": "invalid_declared_skills",
        "message": body["message"],
        "fields": {
            "declared_skill_ids": ["duplicate_skill", "unknown_skill"],
            "unknown_skill_ids": [UNKNOWN_SKILL_ID],
        },
    }
    assert body["message"]


async def test_code_host_unavailable_is_rendered_with_fields(http):
    # T-BE-00.09, spec 002 §10.3 / §11
    response = await http.get("/app-exception/code-host-unavailable")
    assert response.status_code == 503
    body = response.json()
    assert body == {
        "code": "code_host_unavailable",
        "message": body["message"],
        "fields": {"github_username": ["unavailable"]},
    }
    assert body["message"]


async def test_request_validation_becomes_validation_error(http):
    response = await http.post("/validate", json={"title": "ab"})
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "validation_error"
    assert body["fields"] == {"title": ["string_too_short"], "count": ["missing"]}


async def test_unknown_route_is_not_found(http):
    response = await http.get("/does-not-exist")
    assert response.status_code == 404
    assert response.json()["code"] == "not_found"


async def test_wrong_method_is_method_not_allowed(http):
    response = await http.delete("/app-exception")
    assert response.status_code == 405
    assert response.json()["code"] == "method_not_allowed"


async def test_unexpected_error_hides_internal_details(http, caplog):
    with caplog.at_level(logging.ERROR, logger="app.core.exceptions"):
        response = await http.get("/boom")
    assert response.status_code == 500
    assert response.json() == {
        "code": "internal_error",
        "message": "Internal server error",
    }
    assert "secret internal detail" not in response.text
    # Starlette re-raises it after the response and the server logs the
    # traceback: logging it here too would duplicate every 500.
    assert "secret internal detail" not in caplog.text


async def test_unreadable_body_is_bad_request(http, caplog):
    """FastAPI raises HTTPException(400) when it cannot read the body."""
    with caplog.at_level(logging.ERROR, logger="app.core.exceptions"):
        response = await http.post(
            "/validate",
            content=b'{"title": "\xff\xfe"}',
            headers={"content-type": "application/json"},
        )
    assert response.status_code == 400
    assert response.json()["code"] == "bad_request"
    assert caplog.text == ""


async def test_other_http_errors_keep_their_status(http):
    response = await http.get("/teapot")
    assert response.status_code == 418
    assert response.json()["code"] == "http_error"


@pytest.mark.parametrize("kind", ["operational", "interface", "timeout", "connection"])
async def test_database_outage_is_service_unavailable(http, kind, caplog):
    """CA-B-05-06 (API part): a database failure is a 503, never an empty list."""
    with caplog.at_level(logging.ERROR, logger="app.core.exceptions"):
        response = await http.get(f"/db-error/{kind}")
    assert response.status_code == 503
    assert response.json()["code"] == "service_unavailable"
    # Answered here and not re-raised, so this is the only log of it.
    assert len(caplog.records) == 1


def test_validation_fields_keep_nested_paths():
    errors = [
        {"loc": ("body", "requirements", 0, "skill_id"), "type": "uuid_parsing"},
        {"loc": ("body",), "type": "missing"},
        {"loc": ("query", "page_size"), "type": "less_than_equal"},
    ]
    assert exc.validation_fields(errors) == {
        "requirements.0.skill_id": ["uuid_parsing"],
        "body": ["missing"],
        "page_size": ["less_than_equal"],
    }
