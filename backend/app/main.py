from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.cors import configure_cors_from_env
from app.db.session import dispose_engine

from .routers import health


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield
    await dispose_engine()


app = FastAPI(title="NEXOTECH API", lifespan=lifespan)
configure_cors_from_env(app)
app.include_router(health.router)
