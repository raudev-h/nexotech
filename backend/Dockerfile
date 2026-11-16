# ---------- Etapa 1: builder (taller) ----------
FROM python:3.12-slim AS builder

COPY --from=ghcr.io/astral-sh/uv:0.13.6 /uv /bin/uv
ENV UV_LINK_MODE=copy

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-install-project

# ---------- Etapa 2: final (lo que se despliega) ----------
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app
RUN useradd --create-home appuser

COPY --from=builder /app/.venv /app/.venv
COPY pyproject.toml ./
COPY app ./app
# Migraciones en la misma imagen: el servicio `migrate` de Compose las aplica.
COPY alembic.ini ./
COPY migrations ./migrations

USER appuser
EXPOSE 8000
CMD ["fastapi", "run", "--port", "8000"]