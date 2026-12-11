# NEXOTECH

> Módulo de reclutamiento técnico, con una landing pública para captar candidatos.
> Proyecto presentado en el **AvanCode Challenge 2026** (Avangenio · Yarey Tech).

> **Nota de portafolio.** Código publicado con consentimiento de Avangenio con fines de portafolio.
> Todos los derechos pertenecen a **Avangenio / Yarey Tech**; no se concede licencia de uso,
> copia ni distribución. Autoría: **Raúl Hechavarría** (backend, CI/CD y despliegue) y
> **Aniel Varela** (frontend).

**Stack:** Python · FastAPI · SQLAlchemy 2 (async) · Alembic · PostgreSQL · React 19 · TypeScript · Vite · Docker Compose · GitLab CI · FastAPI Cloud · Cloudflare Workers · LLM compatible con la API de OpenAI (DeepSeek).

## Descripción

Los procesos de selección técnica se deciden con CV que nadie puede comprobar, y el candidato descartado casi nunca sabe por qué. NEXOTECH parte de una tesis: **contratar por evidencia, no por CV.** Sobre una base mínima de ATS (vacantes, postulaciones y etapas del proceso), añade tres funcionalidades diferenciadoras:

| Código | Funcionalidad | Qué resuelve |
|---|---|---|
| **F1** | Perfil verificado desde GitHub | El CV dice "sé FastAPI"; el perfil lo demuestra con enlaces al código público del candidato. |
| **F3** | Matching explicable | El reclutador ve por qué encaja cada candidato y qué le falta, no un porcentaje opaco. |
| **F6** | Retroalimentación al descartado | Cero *ghosting*: el descartado recibe sus brechas concretas y una ruta de aprendizaje. |

Los candidatos sin código público pueden declarar habilidades del catálogo, que cuentan en el matching con menos peso que las verificadas. El núcleo de F1, F3 y F6 es determinista: el LLM solo redacta texto a partir de datos ya calculados y siempre tiene una plantilla de respaldo.

La visión completa del MVP y el recorrido de la demo están en [docs/producto.md](docs/producto.md).

## Objetivos

- Reducir el tiempo que dedica un reclutador a filtrar candidatos, ordenándolos por evidencia verificable.
- Explicar cada puntuación: qué requisitos cumple el candidato, con qué evidencia y cuáles le faltan.
- Dar visibilidad de todo el proceso de selección en un solo lugar.
- Que ningún candidato descartado se quede sin respuesta.

## Equipo

| Nombre | Rol |
|---|---|
| Raúl Alberto Hechavarria Mantilla | Backend, CI/CD y despliegue |
| Aniel Varela Hernández | Frontend |

## Demo en producción

| Qué | URL |
|---|---|
| Aplicación (landing y panel del reclutador) | <https://nexotech.anielvarela64.workers.dev> |
| API | <https://nexotech-backend.fastapicloud.dev> |
| Documentación de la API (Swagger UI) | <https://nexotech-backend.fastapicloud.dev/docs> |

Las credenciales del reclutador de la demo se entregan aparte, no se publican en el repositorio.

## Stack

- **Backend:** Python 3.12, FastAPI, SQLAlchemy con asyncpg, Alembic y uv.
- **Base de datos:** PostgreSQL 17 (Supabase en producción).
- **Frontend:** React 19, TypeScript, Vite y Tailwind CSS 4. Tests con Vitest, Testing Library y MSW. Los tipos de la API se generan desde su OpenAPI con `openapi-typescript`.
- **Infraestructura:** Docker Compose, GitLab CI con runner propio, FastAPI Cloud (API) y Cloudflare Workers (frontend).
- **LLM (servicio de terceros):** DeepSeek, por su API compatible con la de OpenAI, para redactar la retroalimentación al candidato descartado (F6). Solo recibe datos no personales y, si falla o no hay clave, se usa una plantilla. Se configura con `LLM_API_KEY`, `LLM_MODEL` y `LLM_BASE_URL`.

## Estructura del repositorio

```
.
├── backend/          # API (FastAPI)
├── frontend/         # Landing + panel del reclutador (React)
├── specs/            # Especificaciones por feature (spec-driven development)
├── docs/             # Producto, constitución, decisiones y checklist de entrega
├── docker-compose.yml            # Base: la que se despliega
├── docker-compose.override.yml   # Solo desarrollo (se aplica automáticamente)
├── docker-compose.ci.yml         # Solo CI
├── Makefile          # Atajos de desarrollo local (tests, lint, contrato)
├── THIRD_PARTY.md    # Componentes de terceros y licencias
└── .gitlab-ci.yml
```

## Configuración y uso

### Requisitos

- Docker Engine con el plugin Compose (`docker compose`, no el antiguo `docker-compose`).
- Para levantar el proyecto no hace falta tener Python, Node ni PostgreSQL instalados: todo corre en contenedores.
- Para cargar los datos de prueba o ejecutar los tests desde el host: [uv](https://docs.astral.sh/uv/) (backend) y Node 22 o superior (frontend).

### Levantar el proyecto

```bash
git clone git@github.com:raudev-h/nexotech.git
cd nexotech
cp .env.example .env
docker compose up --build
```

La API arranca cuando la base de datos está lista y las migraciones aplicadas, y el frontend cuando la API está *healthy* (ver [Arquitectura de contenedores](#arquitectura-de-contenedores)).

Las variables de `.env` están documentadas en [.env.example](.env.example). Sin `GITHUB_TOKEN`, la comprobación de cuentas de GitHub de las postulaciones responde `503 code_host_unavailable`.

### Comprobar que funciona

- Aplicación: <http://localhost:8080>
- Documentación interactiva de la API (Swagger UI): <http://localhost:8000/docs>

```bash
curl localhost:8000/health      # {"status":"funcionando"}
curl localhost:8000/health/db   # {"db":"ok"}  (503 si no hay conexión con PostgreSQL)
```

### Puertos

| Servicio | Puerto en el host | Cuándo |
|---|---|---|
| Frontend (`web`) | 8080 | Siempre |
| API (`api`) | 8000 | Siempre |
| PostgreSQL (`db`) | 5433 → 5432 | Solo en desarrollo (lo publica `docker-compose.override.yml`) |

### Datos de prueba

Todos los datos de prueba son **sintéticos**. No se usan datos reales de personas.

El seed se ejecuta desde el host contra la base levantada con Docker (puerto 5433). El backend no lee `.env` por su cuenta, así que primero se exportan sus variables:

```bash
# Rellena en .env SEED_RECRUITER_EMAIL y SEED_RECRUITER_PASSWORD (reclutador de demo)
set -a; . ./.env; set +a
cd backend
uv sync
uv run python -m app.seed                                  # catálogo de habilidades y reclutador
uv run python -m app.seed --with-demo-job-openings         # además, una vacante publicada de demo
uv run python -m app.seed --with-demo-applications         # además, postulaciones de demo con sus enlaces de seguimiento
```

El seed se puede repetir sin duplicar datos. `SEED_DEMO_GITHUB_USERNAME` debe ser la cuenta de GitHub de un miembro del equipo, nunca la de un tercero.

### Tests

```bash
make check                   # lint, tests del backend y contrato, lo mismo que se exige antes de cada commit
cd frontend && npm ci && npm run test
```

Los tests del backend usan `TEST_DATABASE_URL`, cuyo nombre de base debe terminar en `_test`.

### Detener el proyecto

```bash
docker compose down      # Detiene y elimina los contenedores; conserva los datos
docker compose down -v   # Además borra el volumen pgdata (se pierde la base de datos)
```

## Arquitectura de contenedores

El stack tiene cuatro servicios: `db` (`postgres:17`, con los datos en el volumen `pgdata`), `migrate` (ejecuta `alembic upgrade head` y termina), `api` (FastAPI) y `web` (nginx, que sirve el frontend compilado y reenvía `/api/` a la API). `migrate` y `api` usan la misma imagen, construida desde `backend/Dockerfile`; `web` se construye desde `frontend/Dockerfile`. La configuración se reparte en tres archivos de Compose:

| Archivo | Cuándo se usa | Qué hace |
|---|---|---|
| `docker-compose.yml` | Base. Se usa en todos los entornos; en el CI se combina con `docker-compose.ci.yml` | Define los servicios, el volumen y los healthchecks. La API corre desde la imagen tal cual se construyó (inmutable, sin bind mounts) y publica el puerto 8000; el frontend publica el 8080. |
| `docker-compose.override.yml` | Solo desarrollo. Compose lo combina automáticamente con el base al ejecutar `docker compose up` sin `-f` | Monta `backend/app` dentro del contenedor y arranca uvicorn con `--reload` (hot reload); monta también `backend/migrations` en `migrate`, para aplicar migraciones nuevas sin reconstruir; y publica PostgreSQL en el puerto 5433 del host. |
| `docker-compose.ci.yml` | Solo CI (`COMPOSE_FILE=docker-compose.yml:docker-compose.ci.yml`) | Elimina los puertos publicados con `ports: !reset []`, para que varios pipelines puedan correr en el mismo host sin chocar por los puertos. |

**Healthchecks y orden de arranque:**

- `db`: `pg_isready` contra el usuario y la base de datos de `.env`.
- `api`: consulta `/health/db`, así que solo está *healthy* si la API responde **y** llega a PostgreSQL.
- `migrate` espera a que `db` esté *healthy* y aplica las migraciones pendientes.
- `api` declara `depends_on` con `db: service_healthy` y `migrate: service_completed_successfully`: no arranca hasta que la base acepta conexiones y el esquema está al día. Si una migración falla, la API no arranca.
- `web` espera a que `api` esté *healthy*, y su healthcheck pide la página principal.

## CI/CD

El pipeline está en [.gitlab-ci.yml](.gitlab-ci.yml) y corre en los merge requests y en cada push a `main`. Los jobs de backend, frontend y Docker solo se activan si existen sus archivos (`backend/uv.lock`, `frontend/package.json`, `docker-compose.yml`).

| Stage | Job | Qué hace |
|---|---|---|
| check | `docs` | Falla si falta `README.md` o `THIRD_PARTY.md`. |
| lint | `backend-lint` | `ruff check` y `ruff format --check`. |
| lint | `backend-licencias` | Lista las licencias con `pip-licenses` y falla si alguna contiene "GPL". |
| lint | `contract-export` | Exporta el OpenAPI del backend a `frontend/openapi/openapi.json`. |
| lint | `frontend-lint` | `npm run lint`. |
| lint | `frontend-licencias` | `license-checker`; falla con GPL, AGPL o LGPL. |
| test | `backend-test` | `pytest` contra un `postgres:17` de servicio. |
| test | `backend-migraciones` | Contra un `postgres:17` de servicio: `alembic upgrade head`, `alembic check` (sin diferencias con los modelos), `downgrade base` y `upgrade head` otra vez. |
| test | `frontend-test` | `npm run test`, incluida la paridad de los diccionarios ES/EN. |
| test | `frontend-contract` | Regenera los tipos de la API desde el OpenAPI exportado y falla si el contrato o los tipos versionados no coinciden con el backend. |
| build | `frontend-build` | `npm run build`. |
| build | `compose-config` | Valida la sintaxis de Compose con `docker compose config`. |
| smoke | `docker-smoke` | Construye las imágenes y levanta el stack completo como prueba de integración. |
| publish | `docker-publish` | Publica la imagen de la API en el Container Registry de GitLab (solo en `main`, manual). |
| deploy | `deploy` | Aplica las migraciones en Supabase y despliega la API en FastAPI Cloud (solo en `main`). |
| verify | `smoke-prod` | Comprueba `/health` y `/health/db` en producción tras el despliegue. |

Los jobs de backend usan la imagen de uv (`ghcr.io/astral-sh/uv:0.13.6-python3.12-trixie-slim`), instalan con `uv sync --locked` y cachean las descargas por el hash de `backend/uv.lock`.

**`docker-smoke`.** Levanta `docker-compose.yml` + `docker-compose.ci.yml` con un nombre de proyecto único por pipeline (`nexotech-ci-$CI_PIPELINE_ID`), para que dos pipelines simultáneos no compartan contenedores, red ni volumen. Usa `docker compose up -d --build --wait --wait-timeout 120`: `--wait` no termina hasta que todos los servicios están *healthy*, así que el job comprueba de verdad que la API arranca y se conecta a PostgreSQL. Después comprueba desde el contenedor `web` que el frontend se sirve y que nginx reenvía `/api` a la API. Las imágenes se etiquetan con el hash corto del commit. Al terminar, pase lo que pase, muestra los logs y ejecuta `docker compose down -v`.

**`docker-publish`.** Solo está disponible en `main` y es **manual**: no se ejecuta solo, hay que lanzarlo con el botón ▶ del pipeline en GitLab. Tiene `allow_failure: true`, así que el pipeline de `main` no queda bloqueado a la espera ni se marca como fallido si no se publica o la publicación falla. No reconstruye la imagen: reetiqueta la misma `nexotech-api:<hash>` que ya pasó el smoke test y la sube al Container Registry como `$CI_REGISTRY_IMAGE/api:<hash corto>` y `$CI_REGISTRY_IMAGE/api:latest`.

### Decisiones técnicas

#### Runner propio con socket binding

- **Decisión:** el runner de GitLab es propio, usa el *docker executor* y monta `/var/run/docker.sock` del host en los jobs.
- **Motivo:** los jobs reutilizan las imágenes y la caché de capas del Docker del host. Con una conexión lenta e inestable, Docker-in-Docker volvería a descargar las imágenes base en cada pipeline. Además, `docker-publish` encuentra en el host la imagen que construyó `docker-smoke` y solo tiene que reetiquetarla.
- **Riesgo asumido:** cualquier job tiene acceso completo al Docker del host. Es aceptable porque solo los dos miembros del equipo pueden hacer push al repositorio.
- **Alternativa descartada:** Docker-in-Docker (`docker:dind`), porque requiere ejecutar el contenedor en modo `privileged` y empieza cada pipeline sin caché.

El resto de decisiones del proyecto, con su motivo, están en [docs/decisions.md](docs/decisions.md).

## Despliegue

### Backend (FastAPI Cloud)

Cada merge a `main` despliega la API con el job `deploy`:

1. **Migraciones.** Ejecuta `alembic upgrade head` contra Supabase antes de desplegar; si la migración falla, no se despliega. Usa la variable de CI/CD `DATABASE_URL` (protegida y enmascarada) con la URL del *session pooler* de Supabase (puerto 5432) y `?ssl=require`.
2. **Despliegue.** `fastapi deploy`, con las variables de CI/CD protegidas `FASTAPI_CLOUD_TOKEN` y `FASTAPI_CLOUD_APP_ID`. Un pipeline de merge request no las recibe y no puede desplegar.
3. **Verificación.** `smoke-prod` comprueba `/health` y `/health/db` en producción, con reintentos.

La configuración de la API en ejecución (`DATABASE_URL`, `GITHUB_TOKEN`, `CORS_ORIGINS` y las opcionales de `.env.example`) vive en las variables de entorno de FastAPI Cloud, no en GitLab.

### Frontend (Cloudflare Workers)

El frontend se compila y se sube a mano a un Worker de Cloudflare, en la cuenta de Aniel (de ahí el subdominio `anielvarela64.workers.dev`); no hay job de CI para ello. El Worker sirve la SPA y reenvía `/api` a la API de FastAPI Cloud, por lo que el navegador no hace peticiones de origen cruzado. Las cabeceras de seguridad de las rutas públicas están en `frontend/public/_headers`.

## Componentes de terceros

Consulta [THIRD_PARTY.md](THIRD_PARTY.md): componentes usados con su versión, titular y licencia, servicios de terceros, herramientas de IA empleadas y declaración de código previo al evento.

## Información adicional

- [docs/producto.md](docs/producto.md): visión del MVP, actores, recorrido de la demo y mapa de features.
- [docs/constitution.md](docs/constitution.md): principios que rigen las decisiones del proyecto.
- [specs/](specs/): una carpeta por feature, con su `spec.md` y los planes y tareas de backend y frontend.
- [docs/checklist-entrega.md](docs/checklist-entrega.md): comprobaciones manuales antes de la entrega y de la demo.
