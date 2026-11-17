# Plan backend · 001 Vacantes

Versión 0.3 · 16 de noviembre de 2026 · Raúl
Ruta en el repo: `specs/001-vacantes/backend/plan.md`

Estado: **aprobado por Raúl**. La v0.3 cambia JWT por un token opaco (C-16) y no deja aprobaciones pendientes.

Fuente: `specs/001-vacantes/spec.md` (v0.5, que ya recoge las decisiones de la sección 2). Precedencia: constitución → `docs/producto.md` y RNF → spec → este plan. Si algo del plan contradice la spec, manda la spec.

Este plan fija el **contrato definitivo** que consume `specs/001-vacantes/frontend/plan.md` (su §3). Las diferencias con la propuesta del frontend están en la sección 6.4.

## 1. Alcance

Backend de RF-B-01 a RF-B-06 y RF-B-08 de la spec: autenticación del reclutador, catálogo y seed, CRUD y ciclo de vida de vacantes, listado y detalle públicos, detalle en el panel y contrato de errores traducibles (parte servidor de RF-B-07).

Fuera: todo lo de la sección 3 de la spec, más la parte de interfaz de RF-B-07 y la sección 10 («Interfaz»), que son del frontend.

## 2. Decisiones (16 nov 2026, Raúl)

Ya reflejadas en la spec (v0.5), el glosario de la constitución (v0.3), RNF-BE-22, `data-model.md` (v0.2) y `docs/decisions.md`.

| Tema | Decisión | Consecuencias en el backend |
|---|---|---|
| C-01 · Nombre de la entidad | **`job_opening`** | Rutas `/job-openings`, esquemas `JobOpening*`, códigos `job_opening_*`. Los modelos y tablas de `main` no cambian. Hay que corregir el glosario de la constitución, el ejemplo de RNF-BE-22 y los códigos que mapea `T-FE-00.02` |
| C-02 · Nivel semi-senior | **`semi_senior`** | `SeniorityLevel` y el `CHECK` de `main` no cambian. Hay que corregir el glosario y CA-B-03-03 |
| C-07 · Edición en `published` | **Solo título y descripción** | Edición con `PATCH` parcial (sección 6.2). La decisión Q2 de la spec queda sin objeto |
| C-08 · Eliminar borradores | **Sí, solo `draft`** | `DELETE /v1/recruiter/job-openings/{id}`: `204` en `draft`; `409 job_opening_not_deletable` en `published` o `closed` |
| C-09 · Errores de requisitos | **`invalid_job_requirements`** (propuesta del frontend) | Un solo código `422` para falta de obligatorio, repetidos, skills inexistentes y exceso (C-05). El motivo concreto va en `fields.requirements` (sección 10) |
| C-16 · Forma del token | **Token opaco** (propuesta del borrador de frontend) | 256 bits aleatorios de `secrets`; en la base solo se guarda su SHA-256 (sección 8). Coincide con CA-B-01-06 de la spec y no añade dependencias ni secretos |
| A-01 · Hash de contraseñas | **`argon2-cffi`** (MIT) | Argon2id, compatible con `ck_recruiters_password_hash_is_slow_hash` |
| A-02 · Migración de sesiones | **Aprobada** | Tabla `recruiter_sessions` (sección 7.1) |
| A-03 · Postgres en `backend-test` | **Aprobado** | Mismo servicio `postgres:17` que `backend-migraciones`; el runner ya tiene la imagen (`pull_policy if-not-present`), así que no hay descarga nueva |
| A-04 · Prefijo de la API | **`/v1`** | El frontend llama a `/api/v1/…` y el proxy de Vite deja `/v1/…`. `/health` sigue sin prefijo (lo usan `smoke` y `smoke-prod`) |
| Validación de email | **`EmailStr` de Pydantic** | Dependencia `email-validator` (Unlicense, dominio público) en producción, vía `pydantic[email]`. Ya está en `uv.lock` como transitiva de desarrollo |
| Excepciones | **`AppException` como base única** | Todas las excepciones de la aplicación heredan de ella y un solo manejador global les da formato (sección 10) |
| Nombres de archivos | `api/dependencies.py`, `core/exceptions.py` | — |
| Contrato frente al plan de frontend | **Se mantiene el del backend** salvo `invalid_job_requirements` | Sección 6.4 |
| Resto de contradicciones | **Propuestas del plan v0.1 aceptadas** | Sección 4 |

## 3. Aprobaciones pendientes

Ninguna. A-01 a A-04 están aprobadas (sección 2). A-05 (PyJWT) dejó de hacer falta al elegir el token opaco.

## 4. Contradicciones de la spec: valor adoptado

Aceptadas las propuestas del plan v0.1, salvo C-09 y C-16, que están en la sección 2. Cada valor vive en un solo sitio del código.

| ID | Tema | Valor | Dónde vive |
|---|---|---|---|
| C-03 / C-04 | Longitud de título y descripción | Título 3–120 y descripción 20–5000, tras recortar espacios. La columna `varchar(150)` lo admite sin migración | `schemas/job_openings.py`: `TITLE_MIN/MAX`, `DESCRIPTION_MIN/MAX` |
| C-05 | Máximo de requisitos | 20, con `422 invalid_job_requirements` (C-09) | `MAX_REQUIREMENTS` en el servicio |
| C-06 | Ubicación | Obligatoria con `onsite` y `hybrid` (`422 validation_error`, campo `location`); opcional con `remote` | `services/job_openings.py` |
| C-10 | `409` de transición | Un solo código, `invalid_status_transition`, también para una transición ya aplicada | `core/exceptions.py` |
| C-11 | Orden del listado público | `published_at DESC, id DESC` | `repositories/job_openings.py` |
| C-12 | Filtros públicos | `seniority_level` y `skill` (slug, en obligatorios y deseables), como deseables en la fase 6 | `repositories/job_openings.py` |
| C-13 | Recursos de aprendizaje | `{title, url, language}` con `language` ∈ {`es`, `en`} y `url` con `https` | `schemas/skills.py` |
| C-14 | Categorías | Las cinco del modelo, incluida `cloud` | `SkillCategory` (sin cambios) |
| G-01 | Límite de intentos de login | Cinco fallos por email + IP en 15 minutos → `429 too_many_attempts` | `services/auth.py` (sección 7.2) |
| G-02 | HTML en título y descripción | Rechazar con `422 html_not_allowed` un `<` seguido del nombre de un elemento HTML conocido (`HTML_ELEMENTS`, sin distinguir mayúsculas) y de espacio, `/` o `>`; cualquier `</letra`; y `<!`. Los genéricos (`List<String>`, `Vec<T>`) son texto. Falso positivo conocido: un genérico cuyo argumento es un elemento HTML, como `List<Object>` | `schemas/job_openings.py` |
| G-03 | Base de datos caída | `503 service_unavailable` | `core/exceptions.py` |
| G-04 | Validación del login | `EmailStr` normalizado a minúsculas; contraseña de 8 a 128 caracteres | `schemas/auth.py` |
| G-12 / G-13 | Catálogo y alias | 30 habilidades como mínimo; alias únicos en todo el catálogo, en minúsculas y sin espacios | `seed/skills.json`, `schemas/skills.py` |
| G-15 | `401` sin sesión | `authentication_required` | `core/exceptions.py` |

## 5. Módulos

Estructura de `docs/AGENTS.md` («Estructura del backend»): router → service → repository → model. Un router nunca llama a un repository; un repository nunca lanza errores HTTP.

```text
backend/app/
  api/
    dependencies.py         # get_session, get_current_recruiter, paginación
    routers/
      health.py             # se mueve desde app/routers/ sin cambios de comportamiento
      auth.py
      skills.py
      job_openings.py       # públicos
      recruiter_job_openings.py
  schemas/
    common.py               # ErrorResponse, Page[T]
    auth.py
    skills.py
    job_openings.py
  services/
    auth.py
    skills.py
    job_openings.py         # reglas de negocio, transacciones, on_requirements_changed
  repositories/
    recruiters.py
    sessions.py
    skills.py
    job_openings.py
  models/                   # ya existen; se añade recruiter_session.py
  core/
    exceptions.py           # AppException, subclases y manejador global
    security.py             # contraseñas y tokens de sesión
    rate_limit.py           # límite de intentos de login
  db/                       # ya existe
  seed/
    __main__.py             # uv run python -m app.seed
    skills.json
    loader.py
  scripts/
    create_recruiter.py     # cuentas fuera del seed (CA-B-01-05)
```

| Módulo | Responsabilidad | RF |
|---|---|---|
| `core/exceptions.py` | `AppException` y sus subclases; el manejador global y la traducción de excepciones ajenas (sección 10) | RNF-BE-16, RNF-BE-22, CA-B-07-06 |
| `core/security.py` | `hash_password`, `verify_password`, `DUMMY_HASH`, `new_session_token`, `hash_session_token`, `SESSION_TTL` | RF-B-01, RNF-BE-03 |
| `services/auth.py` | Login, logout, resolver la sesión, límite de intentos | RF-B-01 |
| `services/job_openings.py` | Validación de negocio, edición por estado, transiciones, borrado; una transacción por operación | RF-B-03, RF-B-04 |
| `repositories/job_openings.py` | Consultas con `selectinload` de requisitos y skills, listados ordenados y paginados | RF-B-03 a RF-B-06, RF-B-08 |
| `seed/` | Carga idempotente del catálogo, reclutador y vacante de demo | RF-B-02, RNF-BE-27 |

## 6. Contrato de la API

Prefijo `/v1`. Todos los modelos son Pydantic y salen en `/openapi.json` (RNF-BE-21). Campos en `snake_case`.

### 6.1 Públicos

| Método y ruta | Respuesta | Errores |
|---|---|---|
| `GET /v1/skills` | `200 list[SkillOut]`: `id`, `slug`, `name`, `category`, ordenado por categoría y nombre | `503` |
| `GET /v1/job-openings?page&page_size` | `200 Page[JobOpeningSummary]` | `422` paginación; `503` |
| `GET /v1/job-openings/{id}` | `200 JobOpeningDetail` (solo `published` y `closed`) | `404 job_opening_not_found`, también para `draft` y para un `id` que no es UUID; `503` |

### 6.2 Autenticación y reclutador

| Método y ruta | Cuerpo | Respuesta | Errores |
|---|---|---|---|
| `POST /v1/auth/login` | `LoginRequest {email: EmailStr, password}` | `200 SessionOut {token, expires_at, recruiter: {id, email, full_name}}` | `401 invalid_credentials`, `422 validation_error`, `429 too_many_attempts` |
| `GET /v1/auth/session` | — | `200 SessionOut` sin `token` | `401 authentication_required` |
| `POST /v1/auth/logout` | — | `204` | `401 authentication_required` |
| `GET /v1/recruiter/job-openings?status&page&page_size` | — | `200 Page[JobOpeningSummary]` por `updated_at DESC, id DESC` | `401`, `422` |
| `POST /v1/recruiter/job-openings` | `JobOpeningCreate` | `201 JobOpeningDetail` en `draft` | `401`, `422` |
| `GET /v1/recruiter/job-openings/{id}` | — | `200 JobOpeningDetail` en cualquier estado | `401`, `404` |
| `PATCH /v1/recruiter/job-openings/{id}` | `JobOpeningUpdate` (todos los campos opcionales) | `200 JobOpeningDetail` | `401`, `404`, `409 job_opening_not_editable`, `422` |
| `DELETE /v1/recruiter/job-openings/{id}` | — | `204` | `401`, `404`, `409 job_opening_not_deletable` |
| `POST /v1/recruiter/job-openings/{id}/publish` | — | `200 JobOpeningDetail` | `401`, `404`, `409 invalid_status_transition` |
| `POST /v1/recruiter/job-openings/{id}/close` | — | `200 JobOpeningDetail` | `401`, `404`, `409 invalid_status_transition` |

El token viaja en `Authorization: Bearer <token>`. Nunca en la URL ni en los logs (RNF-BE-29).

Reglas de `PATCH` (C-07):

- En `draft`: se aplican los campos presentes. Si llega `requirements`, reemplaza el conjunto completo y se llama a `on_requirements_changed`. La vacante resultante debe cumplir todas las reglas de validación.
- En `published`: solo `title` y `description`. Si el cuerpo trae cualquier otro campo, aunque su valor no cambie, `409 job_opening_not_editable` con los campos rechazados en `fields`.
- En `closed`: `409 job_opening_not_editable` para cualquier cuerpo.
- Un `PATCH` vacío responde `422 validation_error`.
- Gana el último guardado; no se detectan conflictos de edición (CA-B-03-12).

### 6.3 Esquemas

| Esquema | Campos |
|---|---|
| `ErrorResponse` | `code: str`, `message: str`, `fields: dict[str, list[str]] \| None`. Los valores de `fields` son códigos, no textos |
| `Page[T]` | `items: list[T]`, `total`, `page`, `page_size` |
| `SkillRef` | `id`, `slug`, `name` |
| `RequirementIn` | `skill_id: UUID`, `requirement_type: required \| preferred` |
| `JobOpeningCreate` | `title`, `description`, `seniority_level`, `work_mode`, `location \| null`, `requirements: list[RequirementIn]` |
| `JobOpeningUpdate` | Los mismos, todos opcionales |
| `JobOpeningSummary` | `id`, `title`, `seniority_level`, `work_mode`, `location`, `status`, `published_at`, `updated_at`, `required_skills: list[SkillRef]` |
| `JobOpeningDetail` | Todo lo anterior más `description`, `preferred_skills`, `created_at`, `closed_at` |

### 6.4 Diferencias con la propuesta del plan de frontend

Se mantiene el contrato del backend, salvo `invalid_job_requirements`, que se adopta del frontend.

| Frontend propone | Contrato | Motivo |
|---|---|---|
| `/public/job-postings`, `/recruiter/job-postings` | `/v1/job-openings`, `/v1/recruiter/job-openings` | C-01 y A-04 |
| `fieldErrors` | `fields` | Spec §7 (RNF-BE-22) |
| `level`, `modality`, `kind` | `seniority_level`, `work_mode`, `requirement_type` | Nombres de las columnas |
| `skill_id` como filtro público | `skill` (slug) | URL legible y compartible |
| `expiresAt`, `displayName` | `expires_at`, `full_name` | `snake_case` en toda la API; columna `full_name` |
| `job_posting_not_found`, `job_posting_not_editable` | `job_opening_not_found`, `job_opening_not_editable` | C-01 |
| `job_posting_transition_conflict` | `invalid_status_transition` | C-10 |
| `invalid_job_requirements` | **`invalid_job_requirements`** | Adoptado (C-09) |

El frontend las absorbe en su Fase 13 (`lib/api/errors.ts` y tipos generados).

## 7. Persistencia

### 7.1 Tabla `recruiter_sessions` (A-02)

Cada fila es una sesión abierta. El token en sí nunca se guarda, solo su hash (constitución V).

| Columna | Tipo | Reglas |
|---|---|---|
| `id` | uuid | PK |
| `recruiter_id` | uuid | NN, FK `recruiters` (`CASCADE`), índice |
| `token_hash` | varchar(64) | NN, único. SHA-256 en hex (`CHECK ^[0-9a-f]{64}$`) |
| `expires_at` | timestamptz | NN. Como máximo 8 horas después del login |
| `created_at` | timestamptz | NN |

- Con RLS activado, según la regla de `data-model.md` §4.
- El logout borra la fila. Las filas caducadas del mismo reclutador se borran al iniciar sesión; no hace falta un job.
- La migración pasa el ciclo `upgrade` → `alembic check` → `downgrade base` → `upgrade` del CI.

### 7.2 Límite de intentos (G-01)

Sin tabla: un contador en memoria por `(email, ip)` con ventana de 15 minutos, en `core/rate_limit.py`. FastAPI Cloud puede correr varias instancias, así que el límite es por instancia. Es aceptable para el MVP y queda documentado como riesgo.

Cada intento cuenta como fallido desde que empieza y se olvida solo si la contraseña es correcta. `acquire_attempt` comprueba el bloqueo y registra el intento en una sola llamada sin `await`, así que diez peticiones simultáneas no pueden pasar todas la comprobación mientras las primeras siguen calculando el hash. Si el intento falla antes de comprobar la contraseña (por ejemplo, con la base caída), `release_attempt` lo devuelve: no cuenta para el bloqueo.

### 7.3 Consultas

- Listado público: `WHERE status = 'published' ORDER BY published_at DESC, id DESC`, con `LIMIT/OFFSET` y `selectinload(requirements → skill)`. Usa el índice `ix_job_openings_status_published_at`. `total` con un `COUNT` aparte.
- Hace falta la relación `JobOpeningRequirement.skill`, que hoy no existe. Se añade con `lazy="raise"`, sin migración.
- Las reglas entre filas (al menos un `required`, skills existentes, sin repetidos, máximo 20) se validan en el servicio antes de escribir. La PK compuesta y las FK son la red de seguridad.

## 8. Autenticación

### 8.1 Login

1. `LoginRequest` valida el email con `EmailStr` y la longitud de la contraseña (8–128). Un formato inválido da `422 validation_error`, que no revela si la cuenta existe.
2. El servicio normaliza el email a minúsculas y comprueba el límite de intentos.
3. Busca el reclutador. Si no existe, verifica igualmente contra `DUMMY_HASH` (G-05). Reclutador inexistente, contraseña incorrecta o `is_active` falso → `401 invalid_credentials`, siempre la misma respuesta.
4. Genera el token con `secrets.token_urlsafe(32)` (256 bits), guarda su SHA-256 en `recruiter_sessions` con caducidad de 8 horas y devuelve el token una sola vez.

### 8.2 Dependencia `get_current_recruiter`

1. Lee `Authorization: Bearer`.
2. Calcula el SHA-256 del token recibido.
3. Busca una fila con ese hash, no caducada y de un reclutador activo.

Cualquier fallo → `401 authentication_required`. La usan todas las rutas `/v1/recruiter/*`, `/v1/auth/session` y `/v1/auth/logout`.

### 8.3 Configuración y cuentas

- `uv run python -m app.scripts.create_recruiter --email … --full-name …` pide la contraseña con `getpass` o la lee de `RECRUITER_PASSWORD` (CA-B-01-05).
- El seed usa `SEED_RECRUITER_EMAIL` y `SEED_RECRUITER_PASSWORD`, que se añaden a `.env.example` sin valor.

## 9. Seed

- `uv run python -m app.seed [--with-demo-job-openings]`.
- `skills.json` se valida con Pydantic antes de tocar la base: forma de los recursos, `https` y alias. Si falla, no se escribe nada.
- *Upsert* con `INSERT … ON CONFLICT (slug) DO UPDATE`. Nunca borra.
- Vacante de demo «Backend Python semi-senior», con *upsert* por título, publicada y creada por el reclutador de demo. Si no hay reclutador de demo, se omite con un aviso.

## 10. Excepciones

Una sola jerarquía y un solo punto que da formato a la respuesta.

```text
AppException(code, status_code, message, fields=None)
├── BadRequestException            400 bad_request
├── HttpErrorException             (su estado) http_error
├── ValidationException            422 validation_error
├── InvalidJobRequirementsException 422 invalid_job_requirements
├── HtmlNotAllowedException        422 html_not_allowed
├── InvalidCredentialsException    401 invalid_credentials
├── AuthenticationRequiredException 401 authentication_required
├── TooManyAttemptsException       429 too_many_attempts
├── NotFoundException              404 not_found
│   └── JobOpeningNotFoundException 404 job_opening_not_found
├── JobOpeningNotEditableException 409 job_opening_not_editable
├── JobOpeningNotDeletableException 409 job_opening_not_deletable
├── InvalidStatusTransitionException 409 invalid_status_transition
├── MethodNotAllowedException      405 method_not_allowed
├── ServiceUnavailableException    503 service_unavailable
└── InternalServerException        500 internal_error
```

- El servicio lanza estas excepciones; los repositorios no lanzan errores HTTP.
- **Un manejador global** para `AppException` construye `{code, message, fields?}`. Es el único sitio que da formato a un error.
- Hay excepciones que no nacen en nuestro código y no pueden heredar de `AppException`: `RequestValidationError` de FastAPI, `HTTPException` de Starlette para rutas inexistentes, los errores de conexión de SQLAlchemy y cualquier excepción no prevista. Para ellas hay registros mínimos que solo las **convierten** en su subclase de `AppException` y delegan en el manejador global:
  - `RequestValidationError` → `ValidationException`, con `fields` construido desde `loc` y `type` de Pydantic (`missing`, `string_too_short`…).
  - `HTTPException` 400 / 404 / 405 → `BadRequestException` / `NotFoundException` / `MethodNotAllowedException`. FastAPI lanza el 400 cuando no puede leer el cuerpo. Cualquier otro estado → `HttpErrorException`, que lo conserva.
  - `OperationalError`, `InterfaceError` y `TimeoutError` de la base → `ServiceUnavailableException` (G-03).
  - `Exception` → `InternalServerException`, sin detalles en la respuesta (RNF-BE-16).
- **Quién registra el error:** el manejador registra los 5xx que responde él mismo, como una base caída. Las excepciones no previstas no las registra: Starlette las relanza después de la respuesta y el servidor ya registra la traza. Quien lanza una `AppException` tampoco la registra antes, para no duplicar el log.
- Motivos de `invalid_job_requirements` en `fields.requirements`: `missing_required_skill`, `duplicate_skill`, `unknown_skill` y `too_many_requirements`. Los ids desconocidos van en `fields.unknown_skill_ids`.
- `/health/db` responde `503 service_unavailable` con el formato común cuando la base no contesta; el smoke solo mira el código de estado.

## 11. Estrategia de tests

- **Base de datos:** `conftest.py` prepara la base con `alembic upgrade head` una vez por sesión y da a cada test una sesión dentro de una transacción que se revierte al final. En el CI usa el servicio de A-03.
- **Servicios:** se prueban sin HTTP, contra la base de test.
- **API:** `httpx.AsyncClient` con `ASGITransport` (`httpx` ya es dependencia de desarrollo). Un test parametrizado recorre todas las rutas `/v1/recruiter/*` sin token y espera `401` (CA-API-13, RNF-BE-04). La lista sale del esquema OpenAPI, así que una ruta nueva no se escapa.
- **Excepciones:** un test por subclase de `AppException` comprueba código, estado y forma de la respuesta.
- **Rendimiento (RNF-BE-09):** fuera de pytest; se mide con `Server-Timing` sobre los datos de demo antes de la entrega.
- Cada `CA-B-*` y `CA-API-*` del backend lleva su id en el nombre o el docstring del test.

## 12. Orden de implementación

Cada fase deja la suite en verde. Las tareas están en `specs/001-vacantes/backend/tasks.md`.

| Fase | Contenido | Depende de |
|---|---|---|
| 0 | Mover `routers/` a `api/routers/`, prefijo `/v1`, excepciones, `conftest.py`, Postgres en el CI | — |
| 1 | Catálogo: esquemas, repositorio, seed y `GET /v1/skills` | — |
| 2 | Sesiones: dependencias, migración, contraseñas, tokens, login, sesión, logout, script de cuentas, reclutador del seed | — |
| 3 | Vacantes del panel: crear, listar, detalle, test de `401` en todas las rutas | Fase 2 |
| 4 | Edición por estado, transiciones y borrado | Fase 3 |
| 5 | Listado y detalle públicos, vacante de demo del seed | Fase 4 |
| 6 | HTML, límite de intentos, `503`, filtros, logs | Fases 2 y 5 |
| 7 | Cierre: `Server-Timing`, `/openapi.json`, `.env.example`, `THIRD_PARTY.md`, `/security-review` | Todo lo anterior |

## 13. Cobertura de la spec

| RF | Criterios | Fases |
|---|---|---|
| RF-B-01 | CA-B-01-01 a 09 y CA-API-16 a 20. CA-B-01-10 y 11 son del frontend | 2, 6 |
| RF-B-02 | CA-B-02-01 a 07 y CA-API-01 a 03 | 1 |
| RF-B-03 | CA-B-03-01 a 12 y CA-API-04 a 07 | 3, 4, 6 |
| RF-B-04 | CA-B-04-01 a 08 y CA-API-10 a 12. CA-B-04-06 y el botón de CA-B-04-08 son también del frontend | 3, 4 |
| RF-B-05 | CA-B-05-01 a 07 y CA-API-08, 09 y 14 | 5, 6 |
| RF-B-06 | CA-B-06-01 a 04 y CA-API-15 | 5 |
| RF-B-07 | CA-B-07-06, parte servidor: `code` estable | 0 |
| RF-B-08 | CA-B-08-01 a 03 | 3 |

## 14. Riesgos

1. **Contrato del frontend.** Las fases 0 y 1 del frontend ya están cerradas contra un mock con otros nombres (sección 6.4). Cuanto antes se publique `/openapi.json` de la fase 2, menos rehace el frontend.
2. **Límite de intentos por instancia** (7.2). Si FastAPI Cloud escala a varias instancias, el límite efectivo se multiplica.
3. **Numeración de los RF (C-17).** Sigue abierta en la spec: RF-B-07 y RF-B-08 son la interfaz bilingüe y el detalle del panel, aunque el borrador de backend reservaba RF-B-07 en adelante para postulaciones.
4. **IP real del cliente.** `fastapi run` solo acepta `X-Forwarded-For` de `127.0.0.1` y `::1` (valor por defecto de `FORWARDED_ALLOW_IPS` en uvicorn). Si el proxy de FastAPI Cloud no es local, todos los clientes comparten su IP y la clave del límite de intentos queda en el email: sigue limitando los intentos por cuenta, pero cualquiera que conozca el email de un reclutador puede bloquearlo 15 minutos. Tras el despliegue hay que registrar una vez `request.client.host`; si es la IP del proxy, configurar `FORWARDED_ALLOW_IPS` con las IP del proxy (o `*` si la app solo es accesible a través de él) o aceptar el riesgo para el MVP.

## 15. Próximos pasos

1. Cerrar T-BE-00.07 con el pipeline del MR y T-BE-07.02 avisando al frontend.
2. Tras el despliegue: seed en Supabase, medición de rendimiento en producción y verificación de la IP del cliente (riesgo 4).
