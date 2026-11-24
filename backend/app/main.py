from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.router import v1_router
from app.api.routers import health
from app.core.cache import NoStoreMiddleware
from app.core.exceptions import register_exception_handlers
from app.core.openapi import install_openapi
from app.core.timing import ServerTimingMiddleware
from app.cors import configure_cors_from_env
from app.db.session import dispose_engine
from app.integrations.code_hosts import close_http_client


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield
    await close_http_client()
    await dispose_engine()


app = FastAPI(title="NEXOTECH API", lifespan=lifespan)
configure_cors_from_env(app)
# NoStore and ServerTiming only add headers, so their order is free. Both wrap
# CORS (added first, innermost), so preflight responses under /v1 get no-store too.
app.add_middleware(NoStoreMiddleware)
app.add_middleware(ServerTimingMiddleware)
register_exception_handlers(app)
# /health stays outside /v1: smoke and smoke-prod call it directly.
app.include_router(health.router)
app.include_router(v1_router)
install_openapi(app)
