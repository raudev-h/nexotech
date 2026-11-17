"""Recruiter login and session (RF-B-01)."""

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.schemas.common import NoNullCharacter

PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 128  # also bounds the Argon2 work per request


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(
        min_length=PASSWORD_MIN_LENGTH, max_length=PASSWORD_MAX_LENGTH
    )


class RecruiterAccount(BaseModel):
    """Data to create a recruiter account (script and seed, CA-B-01-05).

    Same password limits as the login: an account the login would reject
    with ``422`` must never be created.
    """

    email: EmailStr
    full_name: Annotated[str, Field(min_length=1, max_length=100), NoNullCharacter]
    password: str = Field(
        min_length=PASSWORD_MIN_LENGTH, max_length=PASSWORD_MAX_LENGTH, repr=False
    )


class RecruiterOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str


class SessionInfo(BaseModel):
    """The current session, without the token."""

    expires_at: datetime
    recruiter: RecruiterOut


class SessionOut(SessionInfo):
    """Returned once by the login: the token is never shown again."""

    token: str
