from fastapi import FastAPI
from httpx import AsyncClient

from app.cors import configure_cors, parse_origins
from tests.helpers import asgi_client

ALLOWED = "https://nexotech.pages.dev"
FOREIGN = "https://malicious-web.example"


def create_client(origins: list[str]) -> AsyncClient:
    app = FastAPI()

    @app.get("/health")
    def health():
        return {"status": "ok"}

    configure_cors(app, origins)
    return asgi_client(app)


def test_parse_origins_trims_spaces_and_empty_values():
    assert parse_origins(" a , b,,c ") == ["a", "b", "c"]
    assert parse_origins("") == []
    assert parse_origins(None) == []


async def test_get_from_allowed_origin_includes_header():
    async with create_client([ALLOWED]) as client:
        r = await client.get("/health", headers={"Origin": ALLOWED})
    assert r.headers["access-control-allow-origin"] == ALLOWED


async def test_preflight_from_allowed_origin():
    async with create_client([ALLOWED]) as client:
        r = await client.options(
            "/health",
            headers={"Origin": ALLOWED, "Access-Control-Request-Method": "GET"},
        )
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == ALLOWED


async def test_preflight_allows_x_tracking_token_header_from_allowed_origin():
    # spec 002 §14 CA-B-08-05, §7
    async with create_client([ALLOWED]) as client:
        r = await client.options(
            "/health",
            headers={
                "Origin": ALLOWED,
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "X-Tracking-Token",
            },
        )
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == ALLOWED
    allowed = [
        h.strip().lower()
        for h in r.headers.get("access-control-allow-headers", "").split(",")
    ]
    assert "x-tracking-token" in allowed


async def test_preflight_from_disallowed_origin_does_not_allow_x_tracking_token():
    # spec 002 §14 CA-B-08-05 (negative case)
    async with create_client([ALLOWED]) as client:
        r = await client.options(
            "/health",
            headers={
                "Origin": FOREIGN,
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "X-Tracking-Token",
            },
        )
    # Starlette always lists the allowed headers in a preflight; what blocks a
    # foreign origin is the rejected preflight without Access-Control-Allow-Origin.
    assert r.status_code == 400
    assert "access-control-allow-origin" not in r.headers


async def test_disallowed_origin_does_not_receive_header():
    async with create_client([ALLOWED]) as client:
        r = await client.get("/health", headers={"Origin": FOREIGN})
    assert "access-control-allow-origin" not in r.headers


async def test_without_origins_there_is_no_cors():
    async with create_client([]) as client:
        r = await client.get("/health", headers={"Origin": ALLOWED})
    assert "access-control-allow-origin" not in r.headers
