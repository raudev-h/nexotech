"""Phase 7: Server-Timing and the published contract (RNF-BE-09, RNF-BE-21)."""

import re

import pytest

from app.main import app
from tests.helpers import asgi_client

ERROR_RESPONSE_REF = "#/components/schemas/ErrorResponse"


def v1_operations() -> list[tuple[str, str, dict]]:
    paths = app.openapi()["paths"]
    return [
        (method, path, operation)
        for path, methods in paths.items()
        if path.startswith("/v1/")
        for method, operation in methods.items()
    ]


async def test_every_response_has_server_timing():
    async with asgi_client(app) as client:
        response = await client.get("/health")
    assert re.fullmatch(r"app;dur=\d+\.\d", response.headers["Server-Timing"])


async def test_error_responses_also_have_server_timing():
    async with asgi_client(app) as client:
        response = await client.get("/v1/does-not-exist")
    assert response.status_code == 404
    assert "Server-Timing" in response.headers


@pytest.mark.parametrize(
    ("method", "path", "operation"),
    v1_operations(),
    ids=[f"{method} {path}" for method, path, _ in v1_operations()],
)
def test_rnf_be_21_every_operation_documents_its_responses(method, path, operation):
    responses = operation["responses"]
    success = [code for code in responses if code.startswith("2")]
    assert len(success) == 1, responses
    if success[0] != "204":
        assert "schema" in responses[success[0]]["content"]["application/json"]
    errors = {code: body for code, body in responses.items() if code[0] in "45"}
    assert errors, f"{method} {path} documents no error"
    for code, body in errors.items():
        schema = body["content"]["application/json"]["schema"]
        assert schema == {"$ref": ERROR_RESPONSE_REF}, (code, schema)


def test_the_contract_never_exposes_fastapi_validation_errors():
    schemas = app.openapi()["components"]["schemas"]
    assert "HTTPValidationError" not in schemas
    assert "ErrorResponse" in schemas


def test_recruiter_operations_declare_the_bearer_scheme():
    for _, path, operation in v1_operations():
        if path.startswith("/v1/recruiter/") or path in {
            "/v1/auth/session",
            "/v1/auth/logout",
        }:
            assert operation.get("security"), path
