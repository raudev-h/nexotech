# NEXOTECH

> Módulo de reclutamiento y gestión del talento, con una landing para captar candidatos.
> Proyecto presentado en el **AvanCode Challenge 2026** (Avangenio · Yarey Tech).

## Descripción

<!-- TODO: 2-3 frases sobre el problema y la solución. Completar cuando la spec esté cerrada. -->

NEXOTECH centraliza el proceso de reclutamiento: publicación de vacantes, recepción y filtrado de candidatos, seguimiento del proceso de selección y gestión de perfiles, junto con una landing moderna para atraer talento.

## Objetivos

<!-- TODO: concretar con métricas cuando se cierre el alcance del MVP. -->

- Reducir el tiempo que dedica un reclutador a filtrar candidatos.
- Dar visibilidad de todo el proceso de selección en un solo lugar.
- Ofrecer a los candidatos una experiencia de postulación clara y moderna.

## Equipo

| Nombre | Rol |
|---|---|
| Raúl Alberto Hechavarria Mantilla | <!-- TODO --> |
| Aniel Varela Hernández | <!-- TODO --> |

## Stack

<!-- TODO: confirmar al cerrar la arquitectura. -->

- **Backend:** Python + FastAPI
- **Base de datos:** PostgreSQL
- **Frontend:** React
- **Infraestructura:** Docker Compose, GitLab CI
- **LLM (servicio de terceros):** DeepSeek, por su API compatible con la de OpenAI, para redactar la retroalimentación al candidato descartado (F6). Solo recibe datos no personales y, si falla o no hay clave, se usa una plantilla. Se configura con `LLM_API_KEY`, `LLM_MODEL` y `LLM_BASE_URL`.

## Estructura del repositorio

```
.
├── backend/          # API (FastAPI)
├── frontend/         # Landing + panel del reclutador (React)
├── specs/            # Especificaciones (spec-driven development)
├── docker-compose.yml            # Base: la que se despliega
├── docker-compose.override.yml   # Solo desarrollo (se aplica automáticamente)
├── docker-compose.ci.yml         # Solo CI
├── THIRD_PARTY.md    # Componentes de terceros y licencias
└── .gitlab-ci.yml
```

## Configuración y uso

### Requisitos

- Docker Engine con el plugin Compose (`docker compose`, no el antiguo `docker-compose`).
- No hace falta tener Python ni PostgreSQL instalados: todo corre en contenedores.

### Levantar el proyecto

```bash
git clone git@gitlab.avancode.yareytech.com:avancodechallange-2026/nexotech-17dd4586.git
cd nexotech-17dd4586
cp .env.example .env
docker compose up --build
```

La API arranca cuando la base de datos está lista (ver [Arquitectura de contenedores](#arquitectura-de-contenedores)).

### Comprobar que funciona

```bash
curl localhost:8000/health      # {"status":"funcionando"}
curl localhost:8000/health/db   # {"db":"ok"}  (503 si no hay conexión con PostgreSQL)
```

Documentación interactiva de la API (Swagger UI): <http://localhost:8000/docs>

### Puertos

| Servicio | Puerto en el host | Cuándo |
|---|---|---|
| API (`api`) | 8000 | Siempre |
| PostgreSQL (`db`) | 5433 → 5432 | Solo en desarrollo (lo publica `docker-compose.override.yml`) |

### Detener el proyecto

```bash
docker compose down      # Detiene y elimina los contenedores; conserva los datos
docker compose down -v   # Además borra el volumen pgdata (se pierde la base de datos)
```

<!-- TODO: URL del frontend y credenciales de prueba sintéticas. -->

### Datos de prueba

Todos los datos de prueba son **sintéticos**. No se usan datos reales de personas.

<!-- TODO: comando para cargar los datos semilla. -->

## Arquitectura de contenedores

El stack de backend tiene tres servicios: `db` (`postgres:17`, con los datos en el volumen `pgdata`), `migrate` (ejecuta `alembic upgrade head` y termina) y `api` (FastAPI). `migrate` y `api` usan la misma imagen, construida desde `backend/Dockerfile`. La configuración se reparte en tres archivos de Compose:

| Archivo | Cuándo se usa | Qué hace |
|---|---|---|
| `docker-compose.yml` | Base. Se usa en todos los entornos; en el CI se combina con `docker-compose.ci.yml` | Define los servicios, el volumen y los healthchecks. La API corre desde la imagen tal cual se construyó (inmutable, sin bind mounts) y publica el puerto 8000. |
| `docker-compose.override.yml` | Solo desarrollo. Compose lo combina automáticamente con el base al ejecutar `docker compose up` sin `-f` | Monta `backend/app` dentro del contenedor y arranca uvicorn con `--reload` (hot reload); monta también `backend/migrations` en `migrate`, para aplicar migraciones nuevas sin reconstruir; y publica PostgreSQL en el puerto 5433 del host. |
| `docker-compose.ci.yml` | Solo CI (`COMPOSE_FILE=docker-compose.yml:docker-compose.ci.yml`) | Elimina los puertos publicados de la API con `ports: !reset []`, para que varios pipelines puedan correr en el mismo host sin chocar por el puerto 8000. |

**Healthchecks y orden de arranque:**

- `db`: `pg_isready` contra el usuario y la base de datos de `.env`.
- `api`: consulta `/health/db`, así que solo está *healthy* si la API responde **y** llega a PostgreSQL.
- `migrate` espera a que `db` esté *healthy* y aplica las migraciones pendientes.
- `api` declara `depends_on` con `db: service_healthy` y `migrate: service_completed_successfully`: no arranca hasta que la base acepta conexiones y el esquema está al día. Si una migración falla, la API no arranca.

## CI/CD

El pipeline está en [.gitlab-ci.yml](.gitlab-ci.yml) y corre en los merge requests y en cada push a `main`. Los jobs de backend, frontend y Docker solo se activan si existen sus archivos (`backend/uv.lock`, `frontend/package.json`, `docker-compose.yml`).

| Stage | Job | Qué hace |
|---|---|---|
| check | `docs` | Falla si falta `README.md` o `THIRD_PARTY.md`. |
| lint | `backend-lint` | `ruff check` y `ruff format --check`. |
| lint | `backend-licencias` | Lista las licencias con `pip-licenses` y falla si alguna contiene "GPL". |
| lint | `frontend-lint` | `npm run lint`. |
| lint | `frontend-licencias` | `license-checker`; falla con GPL, AGPL o LGPL. |
| test | `backend-test` | `pytest`. |
| test | `backend-migraciones` | Contra un `postgres:17` de servicio: `alembic upgrade head`, `alembic check` (sin diferencias con los modelos), `downgrade base` y `upgrade head` otra vez. |
| build | `frontend-build` | `npm run build`. |
| build | `compose-config` | Valida la sintaxis de Compose con `docker compose config`. |
| smoke | `docker-smoke` | Construye la imagen y levanta el stack completo como prueba de integración. |
| publish | `docker-publish` | Publica la imagen de la API en el Container Registry de GitLab (solo en `main`, manual). |

Los jobs de backend usan la imagen de uv (`ghcr.io/astral-sh/uv:0.13.6-python3.12-trixie-slim`), instalan con `uv sync --locked` y cachean las descargas por el hash de `backend/uv.lock`.

**`docker-smoke`.** Levanta `docker-compose.yml` + `docker-compose.ci.yml` con un nombre de proyecto único por pipeline (`nexotech-ci-$CI_PIPELINE_ID`), para que dos pipelines simultáneos no compartan contenedores, red ni volumen. Usa `docker compose up -d --build --wait --wait-timeout 120`: `--wait` no termina hasta que todos los servicios están *healthy*, así que el job comprueba de verdad que la API arranca y se conecta a PostgreSQL. La imagen se etiqueta como `nexotech-api:<hash corto del commit>`. Al terminar, pase lo que pase, muestra los logs y ejecuta `docker compose down -v`.

**`docker-publish`.** Solo está disponible en `main` y es **manual**: no se ejecuta solo, hay que lanzarlo con el botón ▶ del pipeline en GitLab. Tiene `allow_failure: true`, así que el pipeline de `main` no queda bloqueado a la espera ni se marca como fallido si no se publica o la publicación falla. No reconstruye la imagen: reetiqueta la misma `nexotech-api:<hash>` que ya pasó el smoke test y la sube al Container Registry como `$CI_REGISTRY_IMAGE/api:<hash corto>` y `$CI_REGISTRY_IMAGE/api:latest`.

### Decisiones técnicas

#### Runner propio con socket binding

- **Decisión:** el runner de GitLab es propio, usa el *docker executor* y monta `/var/run/docker.sock` del host en los jobs.
- **Motivo:** los jobs reutilizan las imágenes y la caché de capas del Docker del host. Con una conexión lenta e inestable, Docker-in-Docker volvería a descargar las imágenes base en cada pipeline. Además, `docker-publish` encuentra en el host la imagen que construyó `docker-smoke` y solo tiene que reetiquetarla.
- **Riesgo asumido:** cualquier job tiene acceso completo al Docker del host. Es aceptable porque solo los dos miembros del equipo pueden hacer push al repositorio.
- **Alternativa descartada:** Docker-in-Docker (`docker:dind`), porque requiere ejecutar el contenedor en modo `privileged` y empieza cada pipeline sin caché.

## Despliegue

**Migraciones.** En `main`, el job `deploy` ejecuta `alembic upgrade head` contra Supabase antes de `fastapi deploy`; si la migración falla, no se despliega. Necesita la variable de CI/CD `DATABASE_URL` (protegida y enmascarada) con la URL del *session pooler* de Supabase (puerto 5432) y `?ssl=require`.

> **Pendiente.** Todavía no hay configuración ni job de despliegue.

El servidor descargará del Container Registry la imagen publicada por `docker-publish`, identificada por el hash del commit (`$CI_REGISTRY_IMAGE/api:<hash corto>`), en lugar de construirla. Usar el hash y no `latest` permitirá saber exactamente qué commit está en ejecución y volver a una versión anterior.

## Componentes de terceros

Consulta [THIRD_PARTY.md](THIRD_PARTY.md): componentes usados con su versión, titular y licencia, herramientas de IA empleadas y declaración de código previo al evento.

## Información adicional

<!-- TODO: enlace a la demo, capturas, decisiones de diseño relevantes. -->
