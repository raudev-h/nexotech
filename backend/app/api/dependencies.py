"""FastAPI dependencies shared by the routers."""

from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AuthenticationRequiredException
from app.core.ports import CodeHostVerifier, GitHubReader, LLMProvider
from app.db.session import get_session
from app.integrations.code_hosts import HttpCodeHostVerifier, get_http_client
from app.integrations.github import new_github_reader
from app.integrations.llm import OpenAICompatibleProvider, get_llm_settings
from app.models import Recruiter
from app.services import auth as auth_service
from app.services.auth import AuthenticatedSession

DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 50  # RNF-BE-13
# Keeps OFFSET = (page - 1) * page_size far from PostgreSQL's 64-bit limit,
# so a huge page is a 422 and not a driver error (500).
MAX_PAGE = 100_000

SessionDep = Annotated[AsyncSession, Depends(get_session)]


@dataclass(frozen=True)
class Pagination:
    page: int
    page_size: int

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


def get_pagination(
    page: Annotated[int, Query(ge=1, le=MAX_PAGE)] = 1,
    page_size: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = DEFAULT_PAGE_SIZE,
) -> Pagination:
    return Pagination(page=page, page_size=page_size)


PaginationDep = Annotated[Pagination, Depends(get_pagination)]


# auto_error=False: a missing or non-Bearer header reaches our own check and
# becomes ``authentication_required`` instead of FastAPI's default 403/401.
_bearer = HTTPBearer(auto_error=False, description="Recruiter session token")


def get_session_token(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> str:
    if credentials is None or not credentials.credentials:
        raise AuthenticationRequiredException()
    return credentials.credentials


SessionTokenDep = Annotated[str, Depends(get_session_token)]


async def get_current_session(
    session: SessionDep, token: SessionTokenDep
) -> AuthenticatedSession:
    return await auth_service.authenticate(session, token)


CurrentSessionDep = Annotated[AuthenticatedSession, Depends(get_current_session)]


async def get_current_recruiter(current: CurrentSessionDep) -> Recruiter:
    return current.recruiter


CurrentRecruiterDep = Annotated[Recruiter, Depends(get_current_recruiter)]


def get_code_host_verifier() -> CodeHostVerifier:
    return HttpCodeHostVerifier()


CodeHostVerifierDep = Annotated[CodeHostVerifier, Depends(get_code_host_verifier)]


def get_github_reader() -> GitHubReader:
    return new_github_reader(get_http_client())


GitHubReaderDep = Annotated[GitHubReader, Depends(get_github_reader)]


def get_llm_provider() -> LLMProvider | None:
    """``None`` without ``LLM_API_KEY``: the draft then uses the template only."""
    settings = get_llm_settings()
    return OpenAICompatibleProvider(settings) if settings else None


LLMProviderDep = Annotated[LLMProvider | None, Depends(get_llm_provider)]
