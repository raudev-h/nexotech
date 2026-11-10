from fastapi import FastAPI

from app.cors import configure_cors_from_env

from .routers import health

app = FastAPI(title="NEXOTECH API")
configure_cors_from_env(app)
app.include_router(health.router)
