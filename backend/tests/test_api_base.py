"""T-BE-00.02, T-BE-00.08, T-BE-00.09: /v1 prefix, test database and pagination."""

from collections.abc import AsyncIterator

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.api.dependencies import PaginationDep
from app.core.exceptions import register_exception_handlers
from app.main import app
from app.models import Recruiter
from app.schemas.common import Page


def test_feature_routes_live_under_v1_and_health_does_not():
    paths = set(app.openapi()["paths"])
    assert {"/health", "/health/db"} <= paths
    feature_paths = paths - {"/health", "/health/db"}
    assert all(path.startswith("/v1/") for path in feature_paths), feature_paths


@pytest.fixture
async def pagination_client() -> AsyncIterator[AsyncClient]:
    test_app = FastAPI()
    register_exception_handlers(test_app)

    @test_app.get("/items")
    async def items(pagination: PaginationDep) -> Page[int]:
        return Page[int](
            items=[], total=0, page=pagination.page, page_size=pagination.page_size
        )

    transport = ASGITransport(app=test_app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


async def test_pagination_defaults(pagination_client):
    response = await pagination_client.get("/items")
    assert response.json() == {"items": [], "total": 0, "page": 1, "page_size": 20}


@pytest.mark.parametrize(
    "query",
    [
        "page_size=51",
        "page_size=0",
        "page=0",
        "page=abc",
        "page=100001",
        "page=99999999999999999999",
    ],
)
async def test_pagination_out_of_range_is_validation_error(pagination_client, query):
    """CA-API-14 / RNF-BE-13: never more than 50 items per page."""
    response = await pagination_client.get(f"/items?{query}")
    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"


async def test_committed_rows_stay_inside_the_test_transaction(
    db_session, migrated_database
):
    db_session.add(
        Recruiter(
            email="isolation@example.com",
            password_hash="$argon2id$fake",
            full_name="Isolation Check",
        )
    )
    await db_session.commit()

    other_engine = create_async_engine(migrated_database, poolclass=NullPool)
    try:
        async with other_engine.connect() as connection:
            count = await connection.scalar(
                select(func.count())
                .select_from(Recruiter)
                .where(Recruiter.email == "isolation@example.com")
            )
    finally:
        await other_engine.dispose()
    assert count == 0


@pytest.mark.parametrize("path", ["/v1/job-openings", "/v1/recruiter/job-openings"])
async def test_huge_page_is_rejected_before_reaching_the_database(
    client, auth_headers, path
):
    """OFFSET would overflow PostgreSQL's bigint and fail in the driver (500)."""
    response = await client.get(
        f"{path}?page=99999999999999999999", headers=auth_headers
    )
    assert response.status_code == 422
    assert response.json()["fields"] == {"page": ["less_than_equal"]}


async def test_last_allowed_page_is_an_empty_page(client):
    response = await client.get("/v1/job-openings?page=100000&page_size=50")
    assert response.status_code == 200
    assert response.json()["items"] == []
