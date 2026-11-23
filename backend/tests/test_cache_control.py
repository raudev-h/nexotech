"""Default ``Cache-Control: no-store`` on every ``/v1`` response (spec 002 §7, plan "Caché")."""

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from app.core.cache import NoStoreMiddleware
from app.main import app
from tests.helpers import asgi_client


async def test_public_001_route_has_no_store(client):
    response = await client.get("/v1/job-openings")
    assert response.status_code == 200
    assert response.headers.get_list("Cache-Control") == ["no-store"]


async def test_recruiter_route_has_no_store(client, auth_headers):
    response = await client.get("/v1/recruiter/job-openings", headers=auth_headers)
    assert response.status_code == 200
    assert response.headers.get_list("Cache-Control") == ["no-store"]


async def test_401_on_a_recruiter_route_has_no_store(client):
    response = await client.get("/v1/recruiter/job-openings")
    assert response.status_code == 401
    assert response.headers.get_list("Cache-Control") == ["no-store"]


async def test_422_has_no_store(client, auth_headers):
    response = await client.post(
        "/v1/recruiter/job-openings", json={}, headers=auth_headers
    )
    assert response.status_code == 422
    assert response.headers.get_list("Cache-Control") == ["no-store"]


async def test_unknown_v1_path_has_no_store():
    async with asgi_client(app) as client:
        response = await client.get("/v1/does-not-exist")
    assert response.status_code == 404
    assert response.headers.get_list("Cache-Control") == ["no-store"]


async def test_health_outside_v1_gets_no_cache_control():
    async with asgi_client(app) as client:
        response = await client.get("/health")
    assert "Cache-Control" not in response.headers


def _tiny_app() -> FastAPI:
    tiny = FastAPI()
    tiny.add_middleware(NoStoreMiddleware)

    @tiny.get("/v1/plain")
    async def plain():
        return {"ok": True}

    @tiny.get("/v1/own")
    async def own():
        return JSONResponse(
            {"ok": True}, headers={"Cache-Control": "public, max-age=60"}
        )

    @tiny.get("/other")
    async def other():
        return {"ok": True}

    return tiny


async def test_middleware_adds_no_store_under_v1_when_absent():
    async with asgi_client(_tiny_app()) as client:
        response = await client.get("/v1/plain")
    assert response.headers.get_list("Cache-Control") == ["no-store"]


async def test_middleware_keeps_an_existing_cache_control():
    async with asgi_client(_tiny_app()) as client:
        response = await client.get("/v1/own")
    assert response.headers.get_list("Cache-Control") == ["public, max-age=60"]


async def test_middleware_leaves_paths_outside_v1_untouched():
    async with asgi_client(_tiny_app()) as client:
        response = await client.get("/other")
    assert "Cache-Control" not in response.headers
