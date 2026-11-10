from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.cors import configure_cors, parse_origins

ALLOWED = "https://nexotech.pages.dev"
FOREIGN = "https://malicious-web.example"


def create_client(origins: list[str]) -> TestClient:
    app = FastAPI()

    @app.get("/health")
    def health():
        return {"status": "ok"}

    configure_cors(app, origins)
    return TestClient(app)


def test_parse_origins_trims_spaces_and_empty_values():
    assert parse_origins(" a , b,,c ") == ["a", "b", "c"]
    assert parse_origins("") == []
    assert parse_origins(None) == []


def test_get_from_allowed_origin_includes_header():
    client = create_client([ALLOWED])
    r = client.get("/health", headers={"Origin": ALLOWED})
    assert r.headers["access-control-allow-origin"] == ALLOWED


def test_preflight_from_allowed_origin():
    client = create_client([ALLOWED])
    r = client.options(
        "/health",
        headers={"Origin": ALLOWED, "Access-Control-Request-Method": "GET"},
    )
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == ALLOWED


def test_disallowed_origin_does_not_receive_header():
    client = create_client([ALLOWED])
    r = client.get("/health", headers={"Origin": FOREIGN})
    assert "access-control-allow-origin" not in r.headers


def test_without_origins_there_is_no_cors():
    client = create_client([])
    r = client.get("/health", headers={"Origin": ALLOWED})
    assert "access-control-allow-origin" not in r.headers
