import asyncio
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
from app.db.session import dispose_engine, get_sessionmaker
from app.integrations import llm
from app.integrations.code_hosts import close_http_client
from app.services import analysis as analysis_service
from app.services import analysis_launcher, analysis_settings, feedback_settings


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    # An invalid analysis setting aborts startup (spec 003 §10.1, plan P-07).
    analysis_settings.validate_analysis_settings()
    # Same for the feedback settings (spec 005 RF-F6-05.2, plan P-28).
    feedback_settings.validate_feedback_settings()
    # A key without model or https URL aborts startup (spec 005 D-01, plan P-17).
    llm.validate_llm_settings()
    launcher = analysis_launcher.get_analysis_launcher()
    sweep_task = asyncio.create_task(
        analysis_service.run_sweep_loop(get_sessionmaker(), launcher)
    )
    try:
        yield
    finally:
        try:
            # Order matters: stop the loop first so nothing launches after the drain.
            sweep_task.cancel()
            await asyncio.gather(sweep_task, return_exceptions=True)
            await launcher.shutdown()
        finally:
            try:
                await close_http_client()
            finally:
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
