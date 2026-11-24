import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware


def parse_origins(raw: str | None) -> list[str]:
    if not raw:
        return []
    return [o.strip() for o in raw.split(",") if o.strip()]


def configure_cors(app: FastAPI, origins: list[str]) -> None:
    if not origins:
        return
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        # The tracking token travels in X-Tracking-Token, never in the URL (RNF-BE-05).
        allow_headers=["Authorization", "Content-Type", "X-Tracking-Token"],
    )


def configure_cors_from_env(app: FastAPI) -> None:
    configure_cors(app, parse_origins(os.getenv("CORS_ORIGINS")))
