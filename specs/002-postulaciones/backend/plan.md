# Plan backend · 002 Postulaciones

Versión 0.1 · 20 de noviembre de 2026 · Raúl
Ruta en el repo: `specs/002-postulaciones/backend/plan.md`

Estado: **borrador para revisar**. A-01 está aprobada y hecha, y A-02 está en curso (sección 3). P-05 y P-09 están aprobadas (20 nov). Q-01 y Q-02 están aceptadas y aplicadas en la spec v0.4 (20 nov). P-04 y P-11 están aprobadas (20 nov). No queda nada pendiente.

Fuente: `specs/002-postulaciones/spec.md` (v0.4). Precedencia: constitución → `docs/producto.md` y RNF → spec → este plan. Si algo del plan contradice la spec, manda la spec; las dos desviaciones que propongo están en la sección 4 y no se aplican sin aprobación.

Este plan fija el contrato que consume `specs/002-postulaciones/frontend/plan.md`. Sigue los patrones de 001 (`specs/001-vacantes/backend/plan.md`) y cita el precedente en cada decisión.

## 1. Alcance

Backend de RF-B-07, RF-B-08, RF-B-09, RF-F1-07 (solo guardar las habilidades declaradas) y RF-F6-01 (motivo del descarte): crear la postulación con la comprobación en GitHub/GitLab, el token y el endpoint de seguimiento, el panel del reclutador (listado, detalle, cambio de etapa y descarte) y los dos puntos de extensión vacíos.

Fuera: todo lo de la sección 3 de la spec, más la parte de interfaz (sección 13 y los criterios CA-B-07-13, CA-B-07-14, CA-B-08-06, CA-B-08-07, CA-B-09-07, CA-F6-01-03 y la mitad "la interfaz no debe enviar" de CA-B-07-02).

Sin migración: las columnas ya existen (spec §16). Las dos relaciones ORM nuevas (sección 7.1) no tocan el esquema.

## 2. Decisiones de diseño (propuestas)

Lo que la spec deja al plan. Cada fila dice si es algo nuevo frente a la spec y, si lo es, si vale la pena.

| ID | Tema | Propuesta | Precedente / motivo |
|---|---|---|---|
| P-01 | Forma del `Protocol` | `CodeHostVerifier` en `app/core/ports.py` con una propiedad de solo lectura `timeout_seconds: float` (la real la lee del entorno al acceder; el doble la fija como atributo) y un método `async verify(provider: CodeHostingProvider, username: str) -> AccountCheck`. La implementación real, `HttpCodeHostVerifier` (`app/integrations/code_hosts.py`), solo reparte a `github.verify_user` y `gitlab.verify_user`. El doble, `FakeCodeHostVerifier` (`tests/fakes.py`), devuelve resultados configurados por usuario, puede tardar y **registra las llamadas** (para CA-B-07-10) | Spec §6.1: "la API obtiene **el** verificador con `get_code_host_verifier`" (uno solo). El repartidor son ~15 líneas y evita dos dependencias |
| P-02 | Tipo del resultado | `AccountCheck(outcome, canonical_username)` con `AccountCheckOutcome`: `valid`, `user_not_found`, `account_is_organization`, `unavailable`. Los tres últimos valores coinciden con los motivos de `fields` (§10.3), así que el servicio los copia sin traducir | Spec §6.3 y §10.3 |
| P-03 | Cliente HTTP | Un único `httpx.AsyncClient` por proceso, creado al primer uso (`lru_cache`) y cerrado en el `lifespan`, con `timeout = CODE_HOST_VERIFY_TIMEOUT_SECONDS` y `follow_redirects=False` explícito | Mismo patrón que `get_engine` / `dispose_engine` (`app/db/session.py`). Reutiliza la conexión TLS con GitHub: crear un cliente por petición añade un *handshake* (~100–300 ms) al presupuesto de 2 s de RNF-BE-10 |
| P-04 | Logs de `httpx` | Subir `httpx` y `httpcore` a `WARNING` en `app/integrations/code_hosts.py`, con comentario del porqué | **Hueco de la spec.** `httpx` registra en INFO cada petición con su URL completa (`GET https://api.github.com/users/laura-dev`), así que el usuario acabaría en el log (§12, RNF-BE-29). CA-API-34 con `caplog` en DEBUG lo detectaría. Imprescindible; 2 líneas **Aprobada (20 nov).** |
| P-05 | Liberar la conexión antes de la llamada externa | Tras las comprobaciones 2–6 (solo lecturas), el servicio cierra la transacción de lectura (`await session.commit()`, que no escribe nada) antes de llamar a GitHub/GitLab, y abre otra para insertar | **Nuevo.** Sin esto, cada postulación tiene una conexión del pool "idle in transaction" hasta 1,5 s. El *session pooler* de Supabase tiene pocas conexiones y el formulario es público (H-03). Coste: una línea con su comentario. La carrera que abre (cerrar la vacante entre la comprobación y la inserción) es inofensiva: la postulación llega milisegundos después del cierre y RF-B-04 la conserva. **Vale la pena** |
| P-06 | `rejection_reason_required` | Lo comprueba el servicio al principio de `reject`, antes de leer la postulación, así se respeta el orden de §10.5 (cuerpo → postulación → transición). `reasons` admite la lista vacía en el esquema | Mismo patrón que `application_requires_evidence_source`, que también es una regla del cuerpo con código propio. Evita tocar el mapeo de `RequestValidationError` en `core/exceptions.py` |
| P-07 | Motivos repetidos | Validador del esquema con el tipo de error `duplicate_value` → `422 validation_error` con `fields.reasons = ["duplicate_value"]` | Spec §10.1. El nombre del motivo es nuevo: confirmar con el frontend |
| P-08 | Orden del listado | `created_at DESC, id DESC` | 001 C-11: el `id` desempata para que las páginas sean estables |
| P-09 | Carga de la vacante y de las habilidades declaradas | `joinedload(Application.job_opening)` (muchos a uno, no multiplica filas) y, desde T-BE-07.03, también `joinedload` para las habilidades declaradas y su skill (antes `selectinload`), con `unique()` | **Desviación de §17**, que dice `selectinload` para todo. Las dos opciones evitan N+1, pero en producción cada ida y vuelta cuesta 63 ms (medido en T-BE-07.03): con todo unido, seguimiento y detalle bajan de 3 consultas a 1. Las filas repetidas son pocas (como mucho `MAX_DECLARED_SKILLS` por postulación). **Vale la pena** |
| P-10 | Tipos reutilizados | `_reject_html` y `_blank_to_none` pasan de `schemas/job_openings.py` a `schemas/common.py` como `reject_html` y `blank_to_none`, sin cambiar su comportamiento | Spec §10.1 ("como `Title`", "como `Location`"). Mismo sitio que `NoNullCharacter` |
| P-11 | Tests de concurrencia reales | Un fixture nuevo, `committed_client`, con un engine propio sobre la base de test: cada petición usa su propia sesión y hace commits de verdad; al terminar, `TRUNCATE` de las tablas de datos. El email duplicado simultáneo se fuerza con un `asyncio.Barrier(2)` dentro del verificador falso: las dos peticiones pasan la comprobación 5 antes de que ninguna inserte | **Nuevo.** El fixture `client` de 001 comparte una conexión y una transacción, así que no puede probar `FOR UPDATE` ni la restricción única entre dos peticiones; CA-B-04-08 de 001 se probó en secuencia. CA-B-07-09 y CA-B-09-05 piden expresamente "a la vez". ~1 h. **Vale la pena**: es la única forma de cumplir esos dos criterios **Aprobada (20 nov).** |

## 3. Aprobaciones pendientes

| ID | Qué | Por qué | Recomendación |
|---|---|---|---|
| A-01 | **`docker-compose.yml`**: añadir `GITHUB_TOKEN: ${GITHUB_TOKEN}` (y `GITLAB_BASE_URL`, `CODE_HOST_VERIFY_TIMEOUT_SECONDS` con su valor por defecto) al servicio `api` | Hoy `api` solo recibe `DATABASE_URL`. Sin el token, la primera postulación con GitHub en `docker compose up` da `500`, y eso rompe el plan B (RNF-BE-27, constitución XII). `docs/AGENTS.md` exige preguntar antes de tocar este archivo | **Aprobada y hecha (20 nov)**, solo `GITHUB_TOKEN`. Sin valor en `.env`, Compose avisa y pasa `""`: el cliente trata la cadena vacía como token ausente |
| A-02 | **`GITHUB_TOKEN` en FastAPI Cloud** (paso manual, Raúl) | Token *fine-grained* de solo lectura de repos públicos desde una cuenta del equipo (§6.6). Tiene que estar antes del merge a `main`: `smoke-prod` no lo detecta | **Hecha (23 nov)**: `fastapi cloud env set GITHUB_TOKEN --value-stdin --secret` |

`httpx` a `dependencies` ya está aprobado (spec §16, constitución 0.4); no se pide de nuevo.

## 4. Preguntas sobre la spec

**Las dos están aceptadas y aplicadas en la spec v0.4 (20 nov).** Se conservan aquí como registro del motivo.

**Q-01 · El plazo con `asyncio.timeout` alrededor del `gather` pierde resultados (§6.5).** Si GitHub responde `404` en 200 ms y GitLab se cuelga, al vencer el plazo `asyncio.timeout` cancela el `gather` entero y el `user_not_found` de GitHub se pierde: el candidato recibiría `503` ("inténtalo más tarde") en lugar de `422` con su error corregible, contra lo que pide §6.4 ("el `422` gana") y CA-B-07-06.
**Propuesta:** un plazo común (`deadline = loop.time() + timeout_seconds`) y cada comprobación dentro de su propio `asyncio.timeout_at(deadline)`; la que no termina a tiempo cuenta como `unavailable`, y las demás conservan su resultado. Mismo presupuesto total, misma biblioteca estándar, ~5 líneas más. El plazo lo aplica el **servicio** con `verifier.timeout_seconds`, así CA-API-35 se prueba con el doble lento. Es una aclaración de §6.5, no un cambio de comportamiento.

**Q-02 · `GITHUB_TOKEN` ausente: `RuntimeError` (→ `500`) o `unavailable` (→ `503`) (§6.6).** La spec pide `RuntimeError`, como `DATABASE_URL`. Pero la base sin URL no arranca nada, mientras que aquí el fallo solo afecta a GitHub: con `500`, el formulario muestra un error genérico y **pierde lo escrito** (§13.1 solo conserva los datos ante `503`).
**Propuesta:** el cliente de GitHub trata la falta de token como `unavailable` con log ERROR "GITHUB_TOKEN no configurado" → `503 code_host_unavailable`. Se detecta igual de rápido en los logs y el candidato conserva sus datos. Esfuerzo: el mismo. Sin cambio de contrato (`503` ya existe). **Recomiendo cambiarlo**; si preferís mantener la spec, se implementa tal cual.

## 5. Módulos

Estructura de `docs/AGENTS.md`: router → service → repository → model. Los servicios reciben el `Protocol`, nunca la clase concreta.

```text
backend/app/
  api/
    dependencies.py              # + get_code_host_verifier, CodeHostVerifierDep
    router.py                    # + applications, recruiter_applications
    routers/
      applications.py            # públicos: crear y seguimiento
      recruiter_applications.py  # panel: listado, detalle, etapa, descarte
  core/
    ports.py                     # nuevo: CodeHostVerifier, AccountCheck, AccountCheckOutcome
    exceptions.py                # + 9 excepciones (sección 10)
  integrations/                  # nuevo
    __init__.py
    code_hosts.py                # HttpCodeHostVerifier, cliente httpx compartido, config, logs de httpx
    github.py                    # verify_user: tabla de §6.3 (GitHub)
    gitlab.py                    # verify_user: tabla de §6.3 (GitLab)
  schemas/
    common.py                    # + reject_html, blank_to_none (P-10)
    applications.py              # nuevo
  services/
    applications.py              # nuevo: reglas, transacciones, puntos de extensión, candidate_visible_stage
  repositories/
    applications.py              # nuevo
  models/
    application.py               # + relación job_opening
    skill_evidence.py            # + relación skill
  cors.py                        # + X-Tracking-Token
  db/session.py                  # + hide_parameters=True
  main.py                        # lifespan: cerrar también el cliente httpx
backend/tests/
  fakes.py                       # nuevo: FakeCodeHostVerifier
  test_code_hosts.py             # clientes reales con httpx.MockTransport
  test_applications.py           # crear y seguimiento
  test_recruiter_applications.py # panel, etapas y descarte
  test_committed_client.py       # P-11, el fixture (T-BE-06.01)
  test_applications_concurrency.py        # P-11, email duplicado a la vez (T-BE-06.02)
  test_applications_stage_concurrency.py  # P-11, etapas y descarte a la vez (T-BE-06.03)
  test_applications_logs.py      # CA-API-34, logs sin datos del candidato (T-BE-06.04)
```

| Módulo | Responsabilidad | RF / RNF |
|---|---|---|
| `integrations/github.py`, `gitlab.py` | Una petición, la tabla cerrada de §6.3 y el log con proveedor y código HTTP, nunca el usuario | RF-B-07, RNF-BE-15, RNF-BE-29 |
| `services/applications.py` | Orden de §10.2, plazo común (Q-01), resultado combinado de §6.4, una transacción para postulación + habilidades, transiciones con `FOR UPDATE`, puntos de extensión protegidos | RF-B-07 a RF-B-09, RF-F1-07, RF-F6-01 |
| `repositories/applications.py` | Consultas con carga explícita de relaciones; ninguna regla de negocio | RF-B-08, RF-B-09 |

## 6. Contrato de la API

Prefijo `/v1`. Modelos Pydantic en `/openapi.json` (RNF-BE-21), errores `{code, message, fields?}` (RNF-BE-22), paginación `Page[T]` con `page_size` 1–50 (RNF-BE-13). Los esquemas de entrada llevan `extra="forbid"`.

### 6.1 Públicos

| Método y ruta | Respuesta | Errores |
|---|---|---|
| `POST /v1/job-openings/{id}/applications` | `201 ApplicationCreated`, `Cache-Control: no-store` | `404 job_opening_not_found`, `409 job_opening_not_accepting_applications`, `409 application_already_exists`, `422` (sección 10), `503 code_host_unavailable`, `503 service_unavailable` |
| `GET /v1/applications/tracking` (cabecera `X-Tracking-Token`, opcional en OpenAPI) | `200 ApplicationTracking`, `Cache-Control: no-store` | `404 application_not_found`, `503` |

### 6.2 Reclutador

`APIRouter(prefix="/recruiter", dependencies=[Depends(get_current_recruiter)])`, como `recruiter_job_openings.py`.

| Método y ruta | Cuerpo | Respuesta | Errores |
|---|---|---|---|
| `GET /v1/recruiter/job-openings/{id}/applications?stage&page&page_size` | — | `200 Page[ApplicationSummary]` | `401`, `404 job_opening_not_found`, `422` |
| `GET /v1/recruiter/applications/{id}` | — | `200 ApplicationDetail` | `401`, `404 application_not_found` |
| `POST /v1/recruiter/applications/{id}/stage` | `StageChangeRequest` | `200 ApplicationDetail` | `401`, `404`, `409 invalid_stage_transition`, `422` |
| `POST /v1/recruiter/applications/{id}/reject` | `RejectRequest` | `200 ApplicationDetail` | `401`, `404`, `409 invalid_stage_transition`, `422` |

### 6.3 Esquemas (`schemas/applications.py`)

> Desde la spec v0.5 no hay GitLab: sin `gitlab_username` ni `GitLabUsername` (sección 16). El contrato vigente es `frontend/openapi/openapi.json`.

| Esquema | Campos |
|---|---|
| `ApplicationCreate` | `candidate_name: CandidateName`, `candidate_email: CandidateEmail`, `github_username: GitHubUsername \| None = None`, `gitlab_username: GitLabUsername \| None = None`, `declared_skill_ids: list[UUID] = []`, `preferred_language: PreferredLanguage`, `repo_analysis_consent: bool = False` |
| `ApplicationCreated` | `application_id`, `tracking_token`, `job_opening: {id, title}` |
| `ApplicationTracking` | `job_opening: {id, title, status}`, `applied_at`, `stage: CandidateVisibleStage`, `declared_skills: list[DeclaredSkill]` |
| `CandidateVisibleStage` | Enum de esquema, no de modelo: `received`, `in_review`, `rejected`. No se guarda, así que no va en `models/enums.py`; OpenAPI muestra solo los tres valores |
| `DeclaredSkill` | `slug`, `name` (sin `id`, como pide §9.1). La lista sale ordenada por nombre sin distinguir mayúsculas, como `_sorted_skills` de 001: el orden de declaración no se puede recuperar (ids aleatorios, una sola transacción) |
| `ApplicationSummary` | `id`, `candidate_name`, `created_at`, `stage`, `github_username`, `gitlab_username` |
| `ApplicationDetail` | `id`, `job_opening: {id, title, status}`, `candidate_name`, `candidate_email`, `github_username`, `gitlab_username`, `repo_analysis_consent`, `preferred_language`, `stage`, `declared_skills`, `rejection_reasons`, `rejection_internal_note`, `created_at`, `updated_at` |
| `StageChangeRequest` | `stage: Literal["in_review", "interview", "offer"]` |
| `RejectRequest` | `reasons: list[RejectionReason]` (sin repetidos, P-07), `internal_note: InternalNote = None` |

Tipos de entrada (§10.1):

| Tipo | Definición |
|---|---|
| `CandidateName` | Como `Title`: `strip_whitespace`, 1–100, `NoNullCharacter`, `reject_html` |
| `CandidateEmail` | Recorte de espacios y minúsculas (`BeforeValidator`) → `EmailStr` (≤ 254) |
| `GitHubUsername` | `^[A-Za-z0-9-]{1,39}$`, con `""` → `None` en un `BeforeValidator` (antes que `min_length` y `pattern`, que rechazarían `""`) |
| `GitLabUsername` | `^[A-Za-z0-9_.-]{2,255}$`, con `""` → `None` (mismo `BeforeValidator`) |
| `InternalNote` | Como `Location`: recorte, vacía → `None`, ≤ 2000, `NoNullCharacter`, `reject_html` |

Los patrones de los usuarios impiden `/`, `?` y `#`, así que el usuario no puede alterar la ruta de la petición a GitHub. En GitLab va en `params=` de `httpx`, que lo codifica.

### 6.4 Notas para el frontend

El contrato completo está en la spec (§9 a §13) y en `frontend/openapi/openapi.json`. Estas notas cubren lo que el esquema generado no dice o dice distinto de lo que hace la API (T-BE-07.01):

| Tema | Qué publica el esquema | Qué hace la API | Consecuencia para el formulario |
|---|---|---|---|
| `github_username` vacío | `minLength: 1` | Acepta `""` como `null` (CA-API-24) | Si se valida contra el esquema, enviar `null` en lugar de `""` |
| `declared_skill_ids` y `repo_analysis_consent` | Tienen valor por defecto, y `types.gen.ts` los marca obligatorios | Si faltan, toma `[]` y `false` | Enviarlos siempre |
| `reasons` de `RejectRequest` | Sin `uniqueItems` | Rechaza los repetidos: `422 validation_error`, `fields.reasons: ["duplicate_value"]` | No dejar elegir un motivo dos veces |
| `internal_note` | `maxLength: 2000` | Recorta los espacios de los extremos y luego aplica el límite; vacía o solo espacios → `null` | Contar la longitud después de recortar |
| `Cache-Control` | — | `no-store` en todas las respuestas de `/v1`, también las de 001 (`/v1/skills`, `/v1/job-openings`) | El navegador ya no las cachea |

## 7. Persistencia y consultas

### 7.1 Relaciones nuevas (sin migración)

- `Application.job_opening` (muchos a uno) y `SkillEvidence.skill`, las dos con `lazy="raise"`. Mismo caso que `JobOpeningRequirement.skill` en 001 (§7.3).

### 7.2 Consultas (`repositories/applications.py`)

| Función | Consulta | Idas y vueltas |
|---|---|---|
| `get(id, for_update=False)` | `joinedload(job_opening)`, `joinedload(skill_evidence.and_(source == declared)).joinedload(skill)` (desde T-BE-07.03; antes `selectinload`), `populate_existing`, resultado con `unique()`. Con `for_update`: `with_for_update(of=Application)` | 1 |
| `get_by_tracking_token_hash(hash)` | Igual, por el índice único de `tracking_token_hash` | 1 |
| `email_exists(job_opening_id, email)` | `SELECT 1 … LIMIT 1` sobre la restricción única | 1 |
| `list_for_job_opening(job_opening_id, stage, offset, limit)` | Página con `COUNT(*) OVER ()` (desde T-BE-07.03; una página vacía con `offset > 0` hace un `COUNT` aparte), `created_at DESC, id DESC`, sin cargar relaciones. Sin regla por estado de la vacante: el `items: []` de un `draft` sale de la consulta, porque crear en un borrador da `404` (decisión de Raúl, 22 nov). El servicio comprueba antes que la vacante existe con un `SELECT 1` (`job_openings_service.get_existing_id`, `job_openings_repository.exists`) y no con `get_for_recruiter`, que cargaría requisitos y habilidades: 2 idas y vueltas en total | 1 |
| `add(application)` | `session.add` + `flush` | — |

- El filtro `source == declared` en la carga deja fuera las evidencias detectadas que traerá F1, para que el seguimiento no las muestre antes de que D4 se decida (`rf.md` §10).
- Sin índice nuevo: con hasta 200 postulaciones de demo, `ix_applications_job_opening_id_fit_score` filtra por vacante y el orden se hace en memoria. Si F3 lo necesita, lo añadirá con su orden por puntuación.

### 7.3 Crear la postulación (orden de §10.2)

1. Pydantic valida el cuerpo (`422`).
2. `job_openings_service.get_public` → `404` si no existe, es `draft` o el id no es UUID (reutiliza `_parse_id` y la regla de visibilidad pública de 001).
3. `closed` → `409 job_opening_not_accepting_applications`.
4. Sin cuentas ni habilidades → `422 application_requires_evidence_source`; con cuenta y sin consentimiento → `422 repo_analysis_consent_required`.
5. `email_exists` → `409 application_already_exists`.
6. Habilidades declaradas: más de 15, repetidas o inexistentes → `422 invalid_declared_skills` con todos los motivos. Igual que `_build_requirements` de 001: solo se consulta el catálogo si hay 15 o menos.
7. `await session.commit()` sin escrituras, para soltar la conexión (P-05).
8. Si hay alguna cuenta, comprobación externa en paralelo con plazo común (Q-01) y resultado combinado (§6.4): `422 invalid_code_host_accounts` o `503 code_host_unavailable`. Sin cuentas no se lee `verifier.timeout_seconds`. Un timeout del plazo → WARNING con el proveedor.
9. Token: `new_session_token()` y `hash_session_token()` de `core/security.py`, los mismos de la sesión de 001 (256 bits y SHA-256 en hex). Se guardan los usuarios canónicos, `stage = received`, `analysis_status` (`pending` / `not_applicable`) y `repo_analysis_consent = False` si no hay cuentas.
10. Postulación y filas `skill_evidence` (`source = declared`) en una transacción. Un `IntegrityError` de `uq_applications_job_opening_id_candidate_email` → `409 application_already_exists`; cualquier otro se relanza.
11. Si hay alguna cuenta, `on_application_created(application_id)` dentro de `try/except Exception`: el error va al log con el id de la postulación y la traza, sin datos del candidato, y la respuesta sigue siendo `201` (§4).

### 7.4 Etapas y descarte

- `STAGE_ORDER = [received, in_review, interview, offer]`. `/stage` es válido si la etapa actual no es `rejected` y el índice nuevo es mayor que el actual; si no, `409 invalid_stage_transition`.
- `/reject`: motivos vacíos → `422` (P-06); después `get(for_update=True)`; `rejected` → `409`; guarda `stage`, `rejection_reasons` y `rejection_internal_note`, hace commit y llama a `on_application_rejected` con la misma protección que `on_application_created`.
- `updated_at` lo pone `onupdate` de `TimestampMixin`: aquí sí cambian columnas de la fila, a diferencia del `PATCH` de requisitos de 001, que lo fija a mano.
- `candidate_visible_stage(application) -> CandidateVisibleStage`: función pura, tabla de §8.1.

## 8. Integración con GitHub y GitLab

> GitLab salió del MVP en la spec v0.5: lo de GitLab de esta sección queda sustituido por la sección 16.

- **GitHub:** `GET https://api.github.com/users/{username}` con `Authorization: Bearer`, `Accept: application/vnd.github+json`, `X-GitHub-Api-Version: 2022-11-28` y `User-Agent: nexotech-backend`. Devuelve `login` como nombre canónico.
- **GitLab:** `GET {GITLAB_BASE_URL}/api/v4/users` con `params={"username": …}`, sin token. Devuelve `username`.
- Cada función implementa su tabla de §6.3 con un `match` sobre el código y las cabeceras; lo no previsto → `unavailable` con log ERROR y el código HTTP. Un JSON que no tiene la forma esperada cuenta como "respuesta inesperada".
- `httpx.TimeoutException` y `httpx.TransportError` → `unavailable` con WARNING. El `asyncio.timeout_at` del servicio es la primera barrera; el timeout de `httpx` es la segunda (§6.5). Como el plazo del servicio vence siempre antes, el WARNING del timeout lo registra el servicio, solo con el proveedor (fila "timeout" de spec §6.3).
- Configuración leída de variables de entorno al crear el cliente, como `get_database_url`. `CODE_HOST_VERIFY_TIMEOUT_SECONDS` que no sea un número positivo → `RuntimeError` al arrancar el cliente.
- `GITHUB_TOKEN` se lee solo cuando se comprueba una cuenta de GitHub, para que su falta no afecte a las postulaciones sin GitHub (§6.6). Si falta o está vacío → `unavailable` con log ERROR "GITHUB_TOKEN no configurado" (Q-02).

## 9. Seguridad y privacidad

| Qué | Cómo | Requisito |
|---|---|---|
| Token de seguimiento | Solo el hash en la base; se devuelve una vez; cabecera, no ruta; sin validar formato: sin cabecera o vacía → `404` sin consultar la base; cualquier otro valor → hash y búsqueda | RNF-BE-05, §7 |
| CORS | `X-Tracking-Token` en `allow_headers` | RNF-BE-02, CA-B-08-05 |
| Logs | `hide_parameters=True` en `build_engine`, que no basta: Postgres pone en el `DETAIL` de un `CHECK`/`NOT NULL` violado la fila completa ("Failing row contains (…)"), asyncpg lo añade al texto de su excepción y la traza que registra uvicorn lo incluye. `build_engine` quita también el `DETAIL` de los errores del driver (revisión de T-BE-02.05; errata del punto 3 de spec §12, corregida en la spec v0.6); `httpx` a WARNING (P-04); los loggers de SQLAlchemy se quedan en WARNING (el valor que fija SQLAlchemy): `sqlalchemy.engine` en DEBUG registra cada fila devuelta (nombre, email, nota) y `hide_parameters` solo oculta los parámetros, así que no se sube nunca en producción, ni se activa `echo` en `build_engine`, y un test lo vigila (revisión de T-BE-06.04); los clientes registran proveedor y código HTTP; los puntos de extensión, solo el id | RNF-BE-29, §12 |
| Caché | Middleware ASGI que pone `Cache-Control: no-store` en toda respuesta de `/v1` que no traiga su propio `Cache-Control` (seguro por defecto). Cubre los `404`/`503` del seguimiento, que el manejador global construye sin las cabeceras del router: la URL es la misma para todos y el token va en una cabecera, así que un `404` cacheado se serviría a un token válido. Cubre de paso las rutas del reclutador, con emails. Una ruta que quiera caché pone su cabecera y el middleware la respeta. No cubre el `500` de `ServerErrorMiddleware`, que no lleva datos. Decisión de Raúl (22 nov, T-BE-03.03); afecta también a las rutas de 001 | §7, RNF-BE-05 |
| Respuestas `422` | `validation_fields` de 001: solo códigos, nunca el valor | §12 |
| Nota interna | Solo en `ApplicationDetail` | §12 |
| Organizaciones de GitHub | `account_is_organization` | H-06 |

## 10. Excepciones nuevas

Todas heredan de `AppException` y pasan por el manejador global (001 §10).

```text
├── ApplicationRequiresEvidenceSourceException  422 application_requires_evidence_source
├── RepoAnalysisConsentRequiredException        422 repo_analysis_consent_required
├── InvalidDeclaredSkillsException              422 invalid_declared_skills (fields)
├── InvalidCodeHostAccountsException            422 invalid_code_host_accounts (fields)
├── RejectionReasonRequiredException            422 rejection_reason_required
├── NotFoundException
│   └── ApplicationNotFoundException            404 application_not_found
├── JobOpeningNotAcceptingApplicationsException 409 job_opening_not_accepting_applications
├── ApplicationAlreadyExistsException           409 application_already_exists
├── InvalidStageTransitionException             409 invalid_stage_transition
└── CodeHostUnavailableException                503 code_host_unavailable (fields)
```

`CodeHostUnavailableException` es un `5xx`, así que el manejador global lo registra con la ruta (`/v1/job-openings/<uuid>/applications`), que no contiene datos del candidato. Junto con el WARNING del cliente da dos líneas por fallo; se acepta porque ayuda a ver los cortes de GitHub.

## 11. Estrategia de tests

- **Servicios sin HTTP** contra la base de test: orden de §10.2, transiciones (CA-API-33), `candidate_visible_stage` (CA-B-08-04, función pura, sin base).
- **API** con el fixture `client` de 001 y `app.dependency_overrides[get_code_host_verifier] = FakeCodeHostVerifier(...)`. CA-B-07-10 comprueba que el doble no recibió llamadas.
- **Clientes reales** con `httpx.MockTransport`, una fila de §6.3 por caso (CA-API-26, CA-API-27), con `caplog` para el nivel y para que el usuario no aparezca. **Ningún test llama a la red.**
- **Concurrencia** con `committed_client` (P-11): email duplicado a la vez → un `201` y un `409` (CA-B-07-09); dos cambios de etapa a la vez → un `200` y un `409` (CA-B-09-05). El segundo no fuerza el entrelazado: sin `FOR UPDATE` fallaría casi siempre, no siempre. Se acepta.
- **`updated_at` (CA-B-09-03):** `now()` es la hora de inicio de la transacción y el fixture `client` lo hace todo en una sola, así que `updated_at` saldría igual a `created_at`. El test retrasa antes `created_at` con un `UPDATE`. Es un efecto del fixture, no un fallo del código.
- **Plazo (CA-API-35):** doble con 1 s de retraso y `timeout_seconds = 0.1`; la respuesta llega en menos de 0,1 s más 0,3 s de margen.
- **Logs (CA-API-34):** `caplog` en DEBUG sobre los seis casos de la spec, más uno con el cliente real sobre `MockTransport` para cubrir P-04.
- **`401` (CA-API-32):** las cuatro rutas nuevas entran solas en `recruiter_operations()` porque la lista sale de OpenAPI; solo cambia su `assert len(operations) == 7` a 11.
- Cada test lleva el id del criterio en el nombre o el docstring.

## 12. Orden de implementación

Cada fase deja la suite en verde. Las tareas irán en `specs/002-postulaciones/backend/tasks.md`.

| Fase | Contenido | Depende de |
|---|---|---|
| 0 | Preparación: `httpx` a `dependencies` y `THIRD_PARTY.md`; `hide_parameters=True`; `X-Tracking-Token` en CORS; P-10; relaciones ORM; excepciones; `.env.example`; docstrings de H-30 y, en el mismo commit, regenerar `frontend/openapi/openapi.json` y `types.gen.ts` (`npm run generate:api`) para que no falle `frontend-contract`; `docker-compose.yml` si se aprueba A-01 | — |
| 1 | Integración: `core/ports.py`, `integrations/`, `get_code_host_verifier`, `tests/fakes.py`, tests con `MockTransport` | 0 |
| 2 | Crear la postulación: esquemas, repositorio, servicio, router y `on_application_created` | 1 |
| 3 | Seguimiento y `candidate_visible_stage` | 2 |
| 4 | Panel: listado con filtro y detalle | 2 |
| 5 | Etapas, descarte y `on_application_rejected` | 4 |
| 6 | Concurrencia (`committed_client`) y logs (CA-API-34) | 2, 5 |
| 7 | Cierre: `/openapi.json` y aviso al frontend, `Server-Timing` en producción (§17), `/security-review` | Todo lo anterior |

Conviene publicar `/openapi.json` al final de la fase 2 para que el frontend empiece a generar tipos (riesgo 1 de 001).

## 13. Cobertura de la spec

| RF | Criterios del backend | Fases |
|---|---|---|
| RF-B-07 | CA-B-07-01 a 12 (CA-B-07-02, parte API); CA-API-21 a 28, 34 y 35 | 1, 2, 6 |
| RF-B-08 | CA-B-08-01 a 05 | 0, 3 |
| RF-B-09 | CA-B-09-01 a 06; CA-API-29, 30, 32 y 33 | 4, 5, 6 |
| RF-F1-07 | CA-F1-07-01 y 02 | 2 |
| RF-F6-01 | CA-F6-01-01 y 02; CA-API-31 | 5 |

Frontend: CA-B-07-13, CA-B-07-14, CA-B-08-06, CA-B-08-07, CA-B-09-07 y CA-F6-01-03.

## 14. Riesgos

1. **Presupuesto de 2 s (RNF-BE-10).** El de §6.5 supone ~180 ms de base antes y después. Con P-05 hay unas tres idas y vueltas más (el `commit` de la lectura, el *pre-ping* al volver a tomar la conexión y el `BEGIN` aparte de asyncpg; ~180 ms en Supabase), lo que deja la estimación cerca de 1,98 s. Si la medición de la fase 7 se acerca a 2 s, se baja el plazo (§6.5), no se sube.
2. **Abuso del formulario público (H-03).** Aceptado en esta spec; F1 lo resuelve. Cada postulación con GitHub gasta una petición de las 5000/h del token.
3. **Conexiones del *session pooler* de Supabase.** P-05 reduce el tiempo que cada postulación ocupa una conexión, pero no limita las postulaciones simultáneas.
4. **Test de concurrencia de etapas no determinista** (sección 11). Si da falsos verdes, se añade un punto de espera en el servicio solo para tests; no lo propongo de entrada.
5. **`GITHUB_TOKEN` en producción** (A-02, Q-02).

## 15. Al cerrar la rama

- Borrar de `specs/000-mvp/rf.md` §10 la fila de RF-B-11 (docstrings de H-30), que esta rama resuelve. La propia fila dice que va con el código. Recomiendo hacerlo en este MR, en un commit `docs:` aparte, porque es una línea y depende del código.

## 16. Refactor: quitar GitLab (spec v0.5, 23 nov)

GitLab sale del MVP (spec v0.5; `docs/decisions.md`, 23 nov). Se hace en la rama `refactor/quitar-gitlab`, sacada de esta rama en `9c81bdf` (T-BE-05.01) y con `main` integrado, y vuelve a ella. Lo de las secciones anteriores sobre GitLab (§2 P-01, §5, §6, §8 y la tabla de GitLab) queda sustituido por lo que sigue; no se reescribe para no perder el motivo de lo decidido.

### 16.1 Código

| Qué | Cambio | Motivo |
|---|---|---|
| `CodeHostVerifier` | `verify(username)`, sin `provider`. Se mantienen el nombre, `get_code_host_verifier` y `CODE_HOST_VERIFY_TIMEOUT_SECONDS` | Con un solo proveedor, el argumento no decide nada. Renombrar el puerto o la variable obligaría a tocar la configuración de producción y todas las dependencias sin ganar nada; el plan de 003 ya cuenta con este nombre |
| `HttpCodeHostVerifier` | Llama directamente a `github.verify_user`; sin `match` por proveedor ni `ValueError` | El repartidor solo existía por tener dos proveedores (plan de 003 §16) |
| `integrations/gitlab.py`, `get_gitlab_base_url`, `GITLAB_BASE_URL` | Se borran (también de `.env.example`) | — |
| Servicio | `_check_accounts` + `_verify_before_deadline` pasan a `_check_github_account`: una comprobación dentro de `asyncio.timeout(verifier.timeout_seconds)`, sin `gather` ni plazo común (spec §6.5). El WARNING del timeout sigue sin el usuario | Spec v0.5 §6.4 y §6.5 |
| `ApplicationCreate`, `ApplicationSummary`, `ApplicationDetail` | Sin `gitlab_username` ni `GitLabUsername`. Con `extra="forbid"`, enviar `gitlab_username` da `422 validation_error` | Contrato (spec §9 y §10.1). Cambio incompatible aceptado: el formulario del frontend aún no existe |
| `CodeHostingProvider` | Solo `GITHUB` | La columna `skill_evidence.provider` se queda (spec 003 §7.4) |
| `FakeCodeHostVerifier` | `results` y `calls` por usuario; sin `delays`, que solo servía para las dos comprobaciones en paralelo. `barrier` se queda: lo usa T-BE-06.02 (dos postulaciones a la vez) | — |
| Tests | Se borran `test_gitlab.py`, los de `GITLAB_BASE_URL`, los del resultado combinado y los del paralelo (CA-B-07-06 y CA-API-27, eliminados en la spec). Los demás pasan a una sola cuenta | — |
| Contrato | `frontend/openapi/openapi.json` y `types.gen.ts` regenerados | `frontend-contract` |

### 16.2 Migración

`drop gitlab username`, sobre `1fac88b50e12`:
1. Las filas que solo tengan `gitlab_username` pasan a `not_applicable`, sin consentimiento ni datos de análisis, y se borran las evidencias con `provider = 'gitlab'`. En producción no hay ninguna (`main` no tiene endpoints que creen postulaciones, y el seed no las crea), pero así la migración también sirve en las bases locales.
2. Se reescriben `ck_applications_accounts_require_consent` y `ck_applications_analysis_not_applicable_without_accounts` para que solo miren `github_username`.
3. Se borra `gitlab_username`.
4. `ck_skill_evidence_provider` pasa a admitir solo `github`.

`downgrade` vuelve a crear la columna (vacía) y los tres `CHECK` anteriores. Lo borrado en el paso 1 no se recupera.

**Un solo paso, no dos.** La regla de `data-model.md` §5 pide que el código de la versión anterior siga funcionando con el esquema nuevo durante el despliegue y en una vuelta atrás. La versión anterior en producción es `main`, que mapea `gitlab_username` en el modelo pero nunca consulta ni inserta en `applications`: no tiene endpoints de 002 ni el seed crea postulaciones. Así que borrar la columna no rompe nada en esa versión. Dos pasos (dejar de usarla y borrarla en un despliegue posterior) solo harían falta si 002 llegara a producción con GitLab, y no va a llegar: este refactor se integra en `feat/002-postulaciones-backend` antes de su MR. **Condición:** si 002 se integrara en `main` sin este refactor, habría que pasar a dos pasos.

### 16.3 Integración en `feat/002-postulaciones-backend`

La fase 5 de 002 sigue en curso en paralelo (sin GitLab). Al integrar:
1. `git merge refactor/quitar-gitlab` en `feat/002-postulaciones-backend`.
2. Conflictos previsibles en `schemas/applications.py` (`ApplicationDetail`), el router del reclutador, los tests de etapas y el contrato. El contrato no se resuelve a mano: se regenera `frontend/openapi/openapi.json` (como el job `contract-export`) y se ejecuta `npm run generate:api`.
3. Suite completa, `ruff --no-cache` y `npm run test` en verde.
