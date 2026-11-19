# Tasks · 001 Vacantes · Backend

Versión 0.1 · 16 de noviembre de 2026 · Raúl
Ruta en el repo: `specs/001-vacantes/backend/tasks.md`

Fuente: `specs/001-vacantes/backend/plan.md` (v0.3).

Estado: **aprobadas por Raúl**, en ejecución. Pendientes: T-BE-00.07 (falta ver el pipeline del MR en verde) y T-BE-07.02 (aviso al frontend).

## Convenciones

- Cada tarea debe durar **menos de 30 min**.
- El orden es el de dependencia: no se empieza una tarea hasta que la anterior esté en verde.
- `[ ]` pendiente · `[x]` hecha.
- **RF**: requisito funcional y criterios `CA` de `spec.md` que cubre.
- **Hecho cuando**: condición verificable. Siempre incluye `uv run pytest` y `uv run ruff check . && uv run ruff format --check .` en verde.
- Flujo por tarea (`.claude/WORKFLOW.md`): test-writer → implementer → code-reviewer → aprobación humana → un commit con el id de la tarea.

## Fase 0 · Base

- [x] **T-BE-00.01 · Mover los routers a `api/routers/`**
  - RF: — (estructura de `docs/AGENTS.md`).
  - Depende de: —.
  - Hecho cuando: `health.py` vive en `app/api/routers/`, `app/routers/` ya no existe y `test_health.py` pasa sin cambios.

- [x] **T-BE-00.02 · Router `/v1`**
  - RF: — (A-04).
  - Depende de: T-BE-00.01.
  - Hecho cuando: `main.py` monta un `APIRouter(prefix="/v1")` vacío al que se cuelgan los routers de la feature, y `/health` sigue sin prefijo.

- ~~**T-BE-00.03 · Configuración**~~
  - Eliminada en la v0.3 del plan: sin JWT no hay secreto que leer, y la caducidad de 8 horas es una constante de `core/security.py`.

- [x] **T-BE-00.04 · `AppException` y subclases**
  - RF: RNF-BE-22; CA-B-07-06 (parte servidor).
  - Depende de: —.
  - Hecho cuando: `core/exceptions.py` define la jerarquía de la sección 10 del plan y `schemas/common.py` define `ErrorResponse`; un test parametrizado comprueba código y estado de cada subclase.

- [x] **T-BE-00.05 · Manejador global**
  - RF: RNF-BE-16, RNF-BE-22.
  - Depende de: T-BE-00.04.
  - Hecho cuando: un manejador para `AppException` produce `{code, message, fields?}`. `RequestValidationError`, `HTTPException` 404/405 y `Exception` se convierten a su subclase y delegan en él. Los tests cubren los cuatro casos y comprueban que un `500` no expone la traza.

- [x] **T-BE-00.06 · `503` por caída de la base**
  - RF: RF-B-05 (CA-B-05-06, parte API).
  - Depende de: T-BE-00.05.
  - Hecho cuando: `OperationalError`, `InterfaceError` y `TimeoutError` de la base se convierten en `503 service_unavailable`; test con una ruta de prueba que lanza cada una.

- [ ] **T-BE-00.07 · Postgres en `backend-test`**
  - RF: RNF-BE-19.
  - Depende de: —.
  - Hecho cuando: el job `backend-test` tiene el servicio `postgres:17`, y `DATABASE_URL` apuntando a una base `nexotech_test` (el `conftest.py` aplica las migraciones); el pipeline del MR pasa.

- [x] **T-BE-00.08 · `conftest.py` con base de test**
  - RF: RNF-BE-19.
  - Depende de: T-BE-00.02.
  - Hecho cuando: fixtures `db_session` (transacción revertida al final de cada test) y `client` (`httpx.AsyncClient` con `ASGITransport` y la sesión inyectada); un test escribe una fila y otro comprueba que no existe.

- [x] **T-BE-00.09 · Paginación común**
  - RF: RNF-BE-13; RF-B-05 (CA-B-05-03).
  - Depende de: T-BE-00.05.
  - Hecho cuando: `Page[T]` en `schemas/common.py` y una dependencia de paginación en `api/dependencies.py` (`page` ≥ 1, `page_size` 1–50, por defecto 20); `page_size=51` da `422 validation_error`.

## Fase 1 · Catálogo

- [x] **T-BE-01.01 · Esquemas del catálogo**
  - RF: RF-B-02 (CA-B-02-02, CA-B-02-04, CA-B-02-05).
  - Depende de: T-BE-00.04.
  - Hecho cuando: `schemas/skills.py` define `SkillOut`, `LearningResource` (`title`, `url` con `https`, `language` `es`/`en`) y `SkillSeed` (1–3 recursos, alias en minúsculas y sin espacios); hay tests para cada regla.

- [x] **T-BE-01.02 · `skills.json`, primera mitad**
  - RF: RF-B-02 (CA-B-02-06).
  - Depende de: T-BE-01.01.
  - Hecho cuando: contiene las 14 habilidades de la demo (spec §5), cada una con alias y 1–3 recursos, y valida contra `SkillSeed`.

- [x] **T-BE-01.03 · `skills.json`, hasta 30**
  - RF: RF-B-02 (CA-B-02-06).
  - Depende de: T-BE-01.02.
  - Hecho cuando: hay al menos 30 habilidades repartidas en las cinco categorías; un test comprueba el mínimo, las 14 de la demo y que ningún alias pertenece a dos habilidades (CA-B-02-04).

- [x] **T-BE-01.04 · Repositorio de skills**
  - RF: RF-B-02.
  - Depende de: T-BE-00.08.
  - Hecho cuando: `repositories/skills.py` tiene `list_ordered` (categoría, nombre), `get_by_ids` y `upsert_by_slug` (`ON CONFLICT (slug) DO UPDATE`); tests contra la base.

- [x] **T-BE-01.05 · Seed del catálogo**
  - RF: RF-B-02 (CA-B-02-07); RNF-BE-27; CA-API-01.
  - Depende de: T-BE-01.03, T-BE-01.04.
  - Hecho cuando: `uv run python -m app.seed` valida todo `skills.json` antes de escribir y hace *upsert*; un test lo ejecuta dos veces y el número de filas no cambia; otro comprueba que un JSON inválido no escribe nada.

- [x] **T-BE-01.06 · `GET /v1/skills`**
  - RF: RF-B-02 (CA-B-02-01); CA-API-03.
  - Depende de: T-BE-01.05.
  - Hecho cuando: el router llama a `services/skills.py`; la respuesta trae `id`, `slug`, `name`, `category`, sin alias ni recursos, en orden; no existen rutas de escritura del catálogo.

## Fase 2 · Sesiones

- [x] **T-BE-02.01 · Dependencias de autenticación**
  - RF: RNF-BE-03, RNF-BE-24, RNF-BE-25.
  - Depende de: —.
  - Hecho cuando: `argon2-cffi` y `pydantic[email]` están en `pyproject.toml` y `uv.lock`, y declaradas en `THIRD_PARTY.md` con versión y licencia; `backend-licencias` pasa.

- [x] **T-BE-02.02 · Modelo y migración `recruiter_sessions`**
  - RF: RF-B-01 (CA-B-01-04); RNF-BE-07, RNF-BE-23.
  - Depende de: T-BE-00.08.
  - Hecho cuando: existe `models/recruiter_session.py` y una migración con RLS activado; pasan `upgrade` → `alembic check` → `downgrade base` → `upgrade`, y `test_db.py` incluye la tabla nueva.

- [x] **T-BE-02.03 · Contraseñas**
  - RF: RNF-BE-03; RF-B-01 (CA-B-01-09).
  - Depende de: T-BE-02.01.
  - Hecho cuando: `core/security.py` tiene `hash_password`, `verify_password` y `DUMMY_HASH` con Argon2id; los tests comprueban el prefijo `$argon2id$`, que el hash no contiene la contraseña y que el hash ficticio se verifica sin error.

- [x] **T-BE-02.04 · Tokens de sesión**
  - RF: RF-B-01 (CA-B-01-06); RNF-BE-04.
  - Depende de: —.
  - Hecho cuando: `new_session_token` genera 256 bits con `secrets` y `hash_session_token` devuelve su SHA-256 en hex; `SESSION_TTL` es de 8 horas; los tests comprueban longitud, unicidad y formato del hash.

- [x] **T-BE-02.05 · Repositorios de reclutadores y sesiones**
  - RF: RF-B-01.
  - Depende de: T-BE-02.02.
  - Hecho cuando: `get_by_email`, `create_session`, `get_active_session`, `delete_session` y `delete_expired_for_recruiter`, con tests contra la base.

- [x] **T-BE-02.06 · Servicio de login**
  - RF: RF-B-01 (CA-B-01-01, CA-B-01-02, CA-B-01-08, CA-B-01-09); CA-API-17, CA-API-18.
  - Depende de: T-BE-02.03, T-BE-02.04, T-BE-02.05.
  - Hecho cuando: `services/auth.login` normaliza el email, verifica contra `DUMMY_HASH` si no existe, rechaza inactivos y crea la sesión; los tests comprueban que email inexistente, contraseña incorrecta y reclutador inactivo dan la misma `InvalidCredentialsException`.

- [x] **T-BE-02.07 · `POST /v1/auth/login`**
  - RF: RF-B-01 (CA-B-01-01, CA-B-01-02, CA-B-01-08).
  - Depende de: T-BE-02.06.
  - Hecho cuando: `LoginRequest` usa `EmailStr` y contraseña de 8 a 128; la respuesta es `SessionOut` con `expires_at` ≤ 8 h; los tests cubren `200`, `401 invalid_credentials` y `422` por formato.

- [x] **T-BE-02.08 · `get_current_recruiter` y `GET /v1/auth/session`**
  - RF: RF-B-01 (CA-B-01-03, CA-B-01-06); CA-API-19.
  - Depende de: T-BE-02.07.
  - Hecho cuando: la dependencia vive en `api/dependencies.py`; sin cabecera, con un token desconocido, caducado o cerrado, o con reclutador inactivo dan `401 authentication_required`; con sesión válida devuelve el reclutador.

- [x] **T-BE-02.09 · `POST /v1/auth/logout`**
  - RF: RF-B-01 (CA-B-01-04); CA-API-20.
  - Depende de: T-BE-02.08.
  - Hecho cuando: responde `204` y borra la fila; el mismo token da `401` después en `/v1/auth/session`.

- [x] **T-BE-02.10 · Script de cuentas**
  - RF: RF-B-01 (CA-B-01-05); RNF-BE-01, RNF-BE-29.
  - Depende de: T-BE-02.03, T-BE-02.05.
  - Hecho cuando: `python -m app.scripts.create_recruiter` lee la contraseña de `RECRUITER_PASSWORD` o de `getpass`; un test comprueba que crea la cuenta y que la contraseña no aparece en la salida ni en los logs (`caplog`, `capsys`).

- [x] **T-BE-02.11 · Reclutador del seed**
  - RF: RF-B-01 (CA-B-01-05); CA-API-02, CA-API-16.
  - Depende de: T-BE-01.05, T-BE-02.10.
  - Hecho cuando: el seed crea o actualiza el reclutador desde `SEED_RECRUITER_*` y avisa si faltan; un test hace login con esas credenciales; `.env.example` lista `SEED_RECRUITER_EMAIL` y `SEED_RECRUITER_PASSWORD` sin valor.

## Fase 3 · Vacantes del panel

- [x] **T-BE-03.01 · Esquemas de vacantes**
  - RF: RF-B-03 (CA-B-03-01, CA-B-03-02, CA-B-03-03, CA-B-03-05).
  - Depende de: T-BE-00.04.
  - Hecho cuando: `schemas/job_openings.py` define los esquemas de la sección 6.3 del plan con recorte de espacios, título 3–120 y descripción 20–5000; un valor de solo espacios cuenta como vacío; tests por campo.

- [x] **T-BE-03.02 · Relación `JobOpeningRequirement.skill`**
  - RF: RF-B-06 (CA-B-06-01).
  - Depende de: —.
  - Hecho cuando: la relación existe con `lazy="raise"` y `alembic check` no detecta diferencias.

- [x] **T-BE-03.03 · Reglas de requisitos y ubicación**
  - RF: RF-B-03 (CA-B-03-02, CA-B-03-04, CA-B-03-06).
  - Depende de: T-BE-03.01, T-BE-01.04.
  - Hecho cuando: el servicio rechaza con `invalid_job_requirements` la falta de obligatorio, los repetidos, las skills inexistentes y más de 20, con el motivo en `fields.requirements`; y con `validation_error` la falta de ubicación en `onsite`/`hybrid`. Tests sin HTTP.

- [x] **T-BE-03.04 · Repositorio de vacantes: crear y detalle**
  - RF: RF-B-03; RNF-BE-09.
  - Depende de: T-BE-03.02, T-BE-00.08.
  - Hecho cuando: `create` guarda vacante y requisitos, y `get_detail` carga requisitos y skills con `selectinload`; un test comprueba que no hay carga perezosa.

- [x] **T-BE-03.05 · `POST /v1/recruiter/job-openings`**
  - RF: RF-B-03 (CA-B-03-07, CA-B-03-08, CA-B-03-09); CA-API-04 a 07.
  - Depende de: T-BE-03.03, T-BE-03.04, T-BE-02.08.
  - Hecho cuando: crea en `draft` en una sola transacción, con `created_by_recruiter_id` de la sesión, y responde `201`; si la validación falla no queda ninguna fila; título y descripción se devuelven tal cual.

- [x] **T-BE-03.06 · `GET /v1/recruiter/job-openings`**
  - RF: RF-B-04 (CA-B-04-06, CA-B-04-07).
  - Depende de: T-BE-03.05, T-BE-00.09.
  - Hecho cuando: lista vacantes de todos los reclutadores en cualquier estado, por `updated_at DESC, id DESC`, paginado y con filtro `status`.

- [x] **T-BE-03.07 · `GET /v1/recruiter/job-openings/{id}`**
  - RF: RF-B-08 (CA-B-08-01, CA-B-08-02, CA-B-08-03).
  - Depende de: T-BE-03.05.
  - Hecho cuando: devuelve cualquier estado, incluido `draft`, con requisitos separados en `required_skills` y `preferred_skills`; un id inexistente da `404 job_opening_not_found`.

- [x] **T-BE-03.08 · `401` en todas las rutas de reclutador**
  - RF: RF-B-01 (CA-B-01-03); RF-B-08 (CA-B-08-03); CA-API-13; RNF-BE-04.
  - Depende de: T-BE-03.07.
  - Hecho cuando: un test parametrizado recorre las rutas `/v1/recruiter/*` sacadas de `app.routes` y todas responden `401 authentication_required` sin token.

## Fase 4 · Edición y ciclo de vida

- [x] **T-BE-04.01 · `PATCH` en `draft`**
  - RF: RF-B-03 (CA-B-03-11, CA-B-03-12).
  - Depende de: T-BE-03.07.
  - Hecho cuando: aplica los campos presentes, reemplaza los requisitos si llegan, llama a `on_requirements_changed` (que no hace nada) y valida la vacante resultante; un `PATCH` vacío da `422`; dos guardados seguidos dejan el último.

- [x] **T-BE-04.02 · `PATCH` en `published` y `closed`**
  - RF: RF-B-03 (CA-B-03-11); CA-API-12.
  - Depende de: T-BE-04.01.
  - Hecho cuando: en `published` solo acepta `title` y `description`, y cualquier otro campo da `409 job_opening_not_editable` con los campos en `fields`; en `closed` todo da `409`.

- [x] **T-BE-04.03 · Publicar**
  - RF: RF-B-04 (CA-B-04-01, CA-B-04-08).
  - Depende de: T-BE-03.07.
  - Hecho cuando: `draft` → `published` fija `published_at`; publicar otra vez o publicar una cerrada da `409 invalid_status_transition`.

- [x] **T-BE-04.04 · Cerrar**
  - RF: RF-B-04 (CA-B-04-01, CA-B-04-03, CA-B-04-05); CA-API-11.
  - Depende de: T-BE-04.03.
  - Hecho cuando: `published` → `closed` fija `closed_at` y no borra nada; cerrar un borrador o una cerrada da `409 invalid_status_transition`.

- [x] **T-BE-04.05 · Eliminar borradores**
  - RF: RF-B-04 (CA-B-04-04).
  - Depende de: T-BE-03.07.
  - Hecho cuando: `DELETE` en `draft` responde `204` y borra la vacante y sus requisitos; en `published` o `closed` da `409 job_opening_not_deletable`.

## Fase 5 · Público

- [x] **T-BE-05.01 · Repositorio del listado público**
  - RF: RF-B-05 (CA-B-05-01, CA-B-05-02); RNF-BE-09.
  - Depende de: T-BE-03.04.
  - Hecho cuando: devuelve solo `published`, por `published_at DESC, id DESC`, con `total` y las habilidades obligatorias cargadas con `selectinload`; un test con dos vacantes de la misma `published_at` comprueba el desempate.

- [x] **T-BE-05.02 · `GET /v1/job-openings`**
  - RF: RF-B-05 (CA-B-05-03, CA-B-05-04, CA-B-05-05); CA-API-08, 09, 10, 14.
  - Depende de: T-BE-05.01, T-BE-00.09.
  - Hecho cuando: responde `Page[JobOpeningSummary]` sin autenticación; sin publicadas da `200` con `items: []`; borradores y cerradas no aparecen.

- [x] **T-BE-05.03 · `GET /v1/job-openings/{id}`**
  - RF: RF-B-06 (CA-B-06-01 a 04); CA-API-08, 10, 15.
  - Depende de: T-BE-05.01.
  - Hecho cuando: `published` y `closed` dan `200` con `status`; `draft`, inexistente y un id que no es UUID dan `404 job_opening_not_found` (el parámetro se recibe como texto para no producir `422`).

- [x] **T-BE-05.04 · Vacante de demo en el seed**
  - RF: RF-B-05; RNF-BE-27.
  - Depende de: T-BE-05.02, T-BE-02.11.
  - Hecho cuando: `--with-demo-job-openings` crea o actualiza «Backend Python semi-senior» publicada (obligatorias `fastapi` y `postgresql`, deseable `docker`); dos ejecuciones no la duplican; sin reclutador de demo se omite con un aviso.

## Fase 6 · Robustez

- [x] **T-BE-06.01 · Rechazo de HTML**
  - RF: RF-B-03 (CA-B-03-10).
  - Depende de: T-BE-03.01.
  - Hecho cuando: título o descripción con una etiqueta de un elemento HTML conocido (en cualquier mayúscula), un cierre `</x` o `<!` dan `422 html_not_allowed`; `a < b`, `1<2`, los genéricos como `List<String>` y los saltos de línea se aceptan.

- [x] **T-BE-06.02 · Límite de intentos de login**
  - RF: RF-B-01 (CA-B-01-07).
  - Depende de: T-BE-02.07.
  - Hecho cuando: `core/rate_limit.py` cuenta fallos por email e IP; el sexto intento en 15 minutos da `429 too_many_attempts` incluso con la contraseña correcta; con el reloj inyectado avanzado 15 minutos se vuelve a aceptar.

- [x] **T-BE-06.03 · Filtros públicos** (D)
  - RF: RF-B-05 (CA-B-05-07).
  - Depende de: T-BE-05.02.
  - Hecho cuando: `seniority_level` filtra por nivel y `skill` (slug) encuentra la vacante tanto si la habilidad es obligatoria como si es deseable.

- [x] **T-BE-06.04 · Logs sin secretos**
  - RF: RNF-BE-29.
  - Depende de: T-BE-02.09.
  - Hecho cuando: un test hace login, sesión y logout con `caplog` y comprueba que ni la contraseña ni el token aparecen en ningún registro.

## Fase 7 · Cierre

- [x] **T-BE-07.01 · `Server-Timing`**
  - RF: RNF-BE-09.
  - Depende de: T-BE-05.03.
  - Hecho cuando: un middleware añade `Server-Timing` a cada respuesta; con los datos de demo, 50 peticiones seguidas a listado y detalle públicos quedan ≤ 300 ms en el p95 (evidencia en el MR).
  - Evidencia (local, Postgres en Docker, 50 vacantes publicadas con 6 requisitos): listado de 50 → p95 29,0 ms; detalle → p95 8,4 ms.
  - Evidencia (producción, 19 de noviembre de 2026, 30 peticiones, 1 vacante publicada): listado → p95 358 ms; detalle → p95 298 ms. El listado no cumple; se acepta como desviación para el MVP (`spec.md`, sección 12, y `docs/decisions.md`). `Server-Timing` desglosa además el tiempo de base de datos en `db-connect`, `db-ping` y `db-query` (MR !22).

- [ ] **T-BE-07.02 · Contrato en `/openapi.json`**
  - RF: RNF-BE-21.
  - Depende de: todas las anteriores.
  - Hecho cuando: un test comprueba que cada ruta `/v1` declara modelo de respuesta y `ErrorResponse` en sus errores; se avisa al frontend para su Fase 13 con la lista de la sección 6.4 del plan.

- [x] **T-BE-07.03 · Revisión final**
  - RF: RNF-BE-01, RNF-BE-25.
  - Depende de: T-BE-07.02.
  - Hecho cuando: `.env.example` y `THIRD_PARTY.md` están al día; `/security-review` y un code-reviewer sobre el diff completo contra `main` no dejan blockers.
  - Hecha: revisión de seguridad sin hallazgos; la revisión de código contra `main` encontró tres fallos (cuerpo ilegible → 500, errores 500 registrados dos veces, seed sin validar la contraseña), corregidos con sus tests.

## Pendiente fuera de este archivo

- Hecho: las decisiones de la sección 2 del plan están en la spec (v0.5), la constitución (v0.3), RNF-BE-22, `data-model.md` (v0.2) y `docs/decisions.md`.
- Avisar al frontend de los cambios de contrato (plan, sección 6.4).
