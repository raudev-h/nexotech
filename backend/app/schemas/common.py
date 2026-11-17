"""Shapes shared by every endpoint: the error envelope and paginated lists."""

from typing import Any

from pydantic import AfterValidator, BaseModel, Field
from pydantic_core import PydanticCustomError

NULL_CHARACTER_ERROR_TYPE = "null_character"


def reject_null_character(value: str) -> str:
    """PostgreSQL cannot store U+0000 in text columns: reject it as input
    instead of letting the driver fail with a 500."""
    if "\x00" in value:
        raise PydanticCustomError(
            NULL_CHARACTER_ERROR_TYPE, "The null character is not allowed"
        )
    return value


NoNullCharacter = AfterValidator(reject_null_character)


class ErrorResponse(BaseModel):
    """Body of every error response (RNF-BE-22).

    ``code`` is a stable English identifier the frontend translates;
    ``message`` is a developer hint and is never shown to users.
    ``fields`` maps an input field to codes (not texts) describing what failed.
    """

    code: str = Field(examples=["validation_error"])
    message: str
    fields: dict[str, list[str]] | None = None


class Page[T](BaseModel):
    """One page of a list (RNF-BE-13: never more than 50 items)."""

    items: list[T]
    total: int
    page: int
    page_size: int


def error_responses(*status_codes: int) -> dict[int | str, dict[str, Any]]:
    """OpenAPI ``responses`` entries documenting ``ErrorResponse`` bodies."""
    return {status_code: {"model": ErrorResponse} for status_code in status_codes}
