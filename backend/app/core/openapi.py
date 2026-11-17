"""OpenAPI schema that matches the real error format.

FastAPI documents request-validation failures with its own
``HTTPValidationError`` schema, but the global exception handler answers
with ``ErrorResponse``. This rewrites those references so the generated
frontend types match what the API returns (RNF-BE-21, RNF-BE-22).
"""

from typing import Any

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi

from app.schemas.common import ErrorResponse

_FASTAPI_VALIDATION_SCHEMAS = ("HTTPValidationError", "ValidationError")
_FASTAPI_VALIDATION_REF = "#/components/schemas/HTTPValidationError"
_ERROR_RESPONSE_REF = f"#/components/schemas/{ErrorResponse.__name__}"


def _use_error_response(schema: dict[str, Any]) -> None:
    for path_item in schema.get("paths", {}).values():
        for operation in path_item.values():
            for response in operation.get("responses", {}).values():
                content = response.get("content", {}).get("application/json", {})
                if content.get("schema", {}).get("$ref") == _FASTAPI_VALIDATION_REF:
                    content["schema"] = {"$ref": _ERROR_RESPONSE_REF}
    components = schema.setdefault("components", {}).setdefault("schemas", {})
    for name in _FASTAPI_VALIDATION_SCHEMAS:
        components.pop(name, None)
    components.setdefault(
        ErrorResponse.__name__,
        ErrorResponse.model_json_schema(ref_template="#/components/schemas/{model}"),
    )


def install_openapi(app: FastAPI) -> None:
    def openapi() -> dict[str, Any]:
        if app.openapi_schema is None:
            schema = get_openapi(
                title=app.title,
                version=app.version,
                routes=app.routes,
            )
            _use_error_response(schema)
            app.openapi_schema = schema
        return app.openapi_schema

    app.openapi = openapi  # type: ignore[method-assign]
