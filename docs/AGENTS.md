# AGENTS.md — NEXOTECH

## Proyecto

NEXOTECH es el módulo de reclutamiento técnico de Avangenio y Yarey Tech (AvanCode Challenge 2026). Su tesis es **contratar por evidencia, no por CV**. Sobre un ATS mínimo (vacantes y postulaciones), el MVP añade tres funcionalidades: perfil verificado desde GitHub (F1), matching explicable (F3) y retroalimentación al candidato descartado (F6). La interfaz está en español e inglés.

Monorepo:

- `backend/`: API en **FastAPI** (Python 3.12, uv), PostgreSQL 17 con asyncpg y migraciones versionadas. En producción corre en FastAPI Cloud (`https://nexotech-backend.fastapicloud.dev`) con la base en Supabase.
- `frontend/`: SPA en **React + Vite + Tailwind** (TypeScript). En producción está en un Worker de Cloudflare (`https://nexotech.anielvarela64.workers.dev`), que también reenvía `/api` a la API.
- `docs/`: `constitution.md` (principios no negociables), `producto.md` (visión, demo, alcance y mapa de features), `decisions.md`, `checklist-entrega.md` (lo que se comprueba antes de la entrega y de la demo) y `AGENTS.md`.
- `specs/`: **una spec por feature en `specs/NNN-nombre/spec.md`; plan y tareas en `backend/` y `frontend/`** (`specs/NNN-nombre/backend/plan.md` y `tasks.md`, ídem en `frontend/`). `specs/000-mvp/` guarda los RNF transversales (`rnf-backend.md`, `rnf-frontend.md`) y el modelo de datos (`data-model.md`).
- CI/CD en GitLab: `check → lint → test → build → smoke → deploy → smoke-prod`. Cada merge a `main` con el pipeline en verde despliega el backend.

## Comandos

Backend (desde `backend/`):

* Ejecutar: `uv run fastapi dev` (o `docker compose up` desde la raíz: API + Postgres)
* Tests: `uv run --env-file ../.env pytest` (en una terminal de VS Code basta `uv run pytest`). Los tests usan `TEST_DATABASE_URL`, cuyo nombre de base debe terminar en `_test`: el esquema se recrea en cada ejecución. Necesitan Postgres levantado (`docker compose up db`).
* Migraciones: `uv run --env-file ../.env alembic upgrade head` y `uv run --env-file ../.env alembic check` (usan `DATABASE_URL`, la base de desarrollo)
* Datos de demo: `uv run --env-file ../.env python -m app.seed --with-demo-job-openings` (necesita `SEED_RECRUITER_EMAIL` y `SEED_RECRUITER_PASSWORD`)
* Lint/formato: `uv run ruff check . && uv run ruff format --check .`
* Comprobar el arranque de producción: `uv run fastapi run`

Frontend (desde `frontend/`):

* Ejecutar: `npm run dev` (el proxy de Vite reenvía `/api/*` al backend de `API_TARGET`; por defecto `http://localhost:8000`)
* Tests: `npm run test`
* Lint/formato: `npm run lint`
* Build: `npm run build`

## Estilo y convenciones

* **Identificadores en inglés y autodescriptivos**: variables, funciones, clases, tablas, columnas, endpoints, enums y códigos de error. Los términos del dominio se traducen según el glosario de `docs/constitution.md` (p. ej. vacante → `JobOpening`, postulación → `Application`).
* **Ningún texto visible en el código.** Todo texto de la interfaz va en los archivos de idioma (español e inglés) y se usa por su clave. Los errores de la API llevan un `code` estable que el frontend traduce. Ver el principio IX de la constitución.
* Python 3.12 con tipado completo; toda entrada y salida de la API se declara con modelos Pydantic. TypeScript en el frontend; la URL de la API solo se lee en `src/lib/api.ts`, y los tipos de la API se generan desde `/openapi.json`.
* Specs, documentación, commits y MRs en español. Commits con Conventional Commits (`feat:`, `fix:`, `test:`, `docs:`…).
* Ramas: `feat/NNN-nombre-backend` y `feat/NNN-nombre-frontend` (p. ej. `feat/001-vacantes-backend`), `fix/…` y `docs/…`. Todo entra por MR; nunca hagas push directo a `main`.
* Código simple y legible antes que ingenioso: un desarrollador junior del equipo debe entenderlo
  leyéndolo una vez. Nada de metaprogramación, abstracciones genéricas ni patrones que la spec no necesite.
* Lo que no sea obvio lleva un comentario que explique el porqué, no el qué.


## Estructura del backend
backend/app/
├── api/routers/     # Endpoints. Solo: validar entrada (schemas), llamar al servicio, devolver respuesta
├── schemas/         # Modelos Pydantic de entrada y salida, uno por recurso
├── services/        # Reglas de negocio y transacciones. No conocen HTTP
├── repositories/    # Único sitio con consultas SQLAlchemy. No contienen reglas de negocio
├── models/          # Modelos ORM (ya existen)
├── core/            # Configuración, seguridad, errores comunes
├── integrations/    # Clientes de servicios externos (GitHub, LLM). Implementan los `Protocol` de `core/ports.py`
└── db/              # Base, engine y sesión

Flujo obligatorio: router → service → repository → model.
Un router nunca llama a un repository directamente; un repository nunca lanza errores HTTP.

## Dependencias
- Lo externo (LLM, API de GitHub) se usa siempre a través de un `Protocol`
  en `app/core/ports.py` (o junto a su servicio), con una implementación real y una falsa para tests.
  Los servicios reciben la interfaz, nunca la clase concreta.
  Las implementaciones reales van en `app/integrations/` y los dobles de prueba en `tests/fakes.py`.
- Las conexiones se hacen con `Depends()` de FastAPI; los tests las sustituyen con `app.dependency_overrides`.
- La lógica de F1, F3 y F6 son funciones puras: reciben datos, devuelven datos, sin sesión de BD, sin red, sin LLM.
- Los repositorios son clases concretas sobre SQLAlchemy; no llevan interfaz.


## Reglas

* Antes de tocar código, lee `docs/constitution.md`, `docs/producto.md`, los RNF de tu parte y la carpeta de la feature activa en `specs/`.
* Flujo de cada feature: **`spec.md` → `plan.md` → `tasks.md` → código**. La spec es una sola por feature; el plan y las tareas se escriben por separado en `backend/` y `frontend/` dentro de la carpeta de la feature.
  * Al escribir la `spec.md` de una feature, revisa la tabla "Cobertura y pendientes entre specs" de `specs/000-mvp/rf.md` (§10): cada fila dirigida a esa feature se incorpora a la spec o se rechaza con su motivo. Al cerrar una spec, añade a esa tabla todo lo que se aplace a otra feature, para que no se pierda.
  * Si la feature no tiene `plan.md`, genéralo a partir de la spec y **detente** para que lo revisemos.
  * Si no tiene `tasks.md`, genéralo a partir del plan y **detente** de nuevo.
  * Después, implementa una tarea cada vez y márcala como hecha en `tasks.md`.
* Si la spec no cubre algo o se contradice, **pregunta**: no improvises ni amplíes el alcance. No construyas nada de "Fuera del alcance" en `docs/producto.md`.
* **No instales dependencias sin preguntar**, y pregunta solo si son estrictamente necesarias (principio X de la constitución).
* Pregunta también antes de:
  * cambiar el contrato de la API de forma incompatible;
  * tocar `.gitlab-ci.yml`, la configuración de despliegue (`[tool.fastapi]`, `.python-version`, Dockerfile, `docker-compose.yml`) o los archivos de ignore;
  * modificar los archivos compartidos (`docs/`, `AGENTS.md` y la `spec.md` de una feature). Esos cambios van en un MR propio, sin código.
* No leas ni modifiques `.env.production`. Ningún secreto va al repo ni a los logs. Si añades una variable de entorno, documéntala en `.env.example` sin valor real.
* Solo datos sintéticos o públicos.

## Evaluar si vale la pena

Cuando aparezca una funcionalidad o un detalle que no está en la spec (una propuesta del equipo, algo que surge al revisar o algo que el agente cree útil), **no lo implementes ni lo descartes sin más: evalúalo y recomienda**. Raúl quiere esta evaluación siempre, aunque no la pida. Incluye:

* **Esfuerzo:** tiempo aproximado en backend y en frontend, con tests y textos en los dos idiomas.
* **Riesgos técnicos:** rendimiento, concurrencia, seguridad y privacidad.
* **Base de datos:** si necesita migración y si es compatible con la versión anterior.
* **Contrato de la API:** si el cambio es aditivo o incompatible (principio XI).
* **Otras specs y decisiones:** a qué features o decisiones tomadas afecta (`docs/decisions.md`, `rf.md` §10).
* **Alcance:** si lo pide algún RF y si aparece en la demo (principio II). Si no, qué habría que cambiar en `rf.md` y `producto.md` para incluirlo.
* **Valor:** qué aporta a la demo o al producto frente a lo que queda por hacer de F1, F3 y F6.
* **Recomendación clara:** incluirlo ahora, anotarlo en `rf.md` §10 para más adelante o descartarlo, con el motivo.

## Al terminar cualquier tarea

* Ejecuta los tests y el lint de la parte que tocaste y deja todo en verde.
* Cada criterio de aceptación que implementaste tiene al menos un test.
* Todo texto nuevo de la interfaz existe en los dos idiomas.
* Si cambiaste endpoints, comprueba `/openapi.json` y regenera los tipos del frontend.
* Si añadiste variables de entorno, dependencias aprobadas o migraciones, confirma que están en `.env.example`, `THIRD_PARTY.md` y la carpeta de migraciones.
* Marca la tarea en `tasks.md` y resume qué cambiaste, qué requisito cubre (`RF-…` / `RNF-…`) y qué quedó pendiente.
