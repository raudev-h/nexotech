# Tasks · 002 Postulaciones · Backend

Versión 0.1 · 20 de noviembre de 2026 · Raúl
Ruta en el repo: `specs/002-postulaciones/backend/tasks.md`

Fuente: `specs/002-postulaciones/backend/plan.md` (v0.1, sin decisiones pendientes) y `specs/002-postulaciones/spec.md` (v0.6; sin GitLab desde la v0.5).

Estado: **aprobadas por Raúl** (20 nov), en ejecución.

## Convenciones

- Cada tarea debe durar **menos de 30 min**.
- El orden es el de dependencia: no se empieza una tarea hasta que la anterior esté en verde.
- `[ ]` pendiente · `[x]` hecha.
- **RF**: requisito funcional y criterios `CA` de `spec.md` que cubre.
- **Hecho cuando**: condición verificable. Siempre incluye `uv run pytest` y `uv run ruff check . && uv run ruff format --check .` en verde.
- **Contrato:** toda tarea que cambie `/openapi.json` (rutas, esquemas o docstrings de routers) regenera en su mismo commit `frontend/openapi/openapi.json` y `frontend/src/lib/api/types.gen.ts` (`npm run generate:api`); si no, falla `frontend-contract`. Si la tarea añade una ruta `/v1`, también la añade a la lista de `frontend/src/lib/api/contract.test.ts`, o falla `frontend-test` (pipeline 403). Se marcan con **(contrato)**.
- Los tests nunca llaman a la red: verificador falso (`tests/fakes.py`) o `httpx.MockTransport`.
- Flujo por tarea (`.claude/WORKFLOW.md`): test-writer → implementer → code-reviewer → aprobación humana → un commit con el id de la tarea.

## Fase 0 · Preparación

- [x] **T-BE-00.01 · `GITHUB_TOKEN` en `docker-compose.yml`**
  - RF: RNF-BE-27 (A-01 del plan).
  - Hecha: commit `89c5984`.

- [x] **T-BE-00.02 · `httpx` a dependencias de ejecución**
  - RF: spec §16; RNF-BE-24, RNF-BE-25.
  - Depende de: —.
  - Hecho cuando: `httpx` está en `dependencies` de `pyproject.toml` y no en `dev`; `uv.lock` actualizado; `THIRD_PARTY.md` lista `httpx`, `httpcore` y `certifi` como de ejecución y la nota de `certifi` (MPL-2.0) ya no dice que no va en la imagen; el job de licencias pasa.

- [x] **T-BE-00.03 · Variables nuevas en `.env.example`**
  - RF: RNF-BE-01, RNF-BE-28; spec §6.6.
  - Depende de: —.
  - Hecho cuando: `.env.example` documenta `GITHUB_TOKEN` (vacío; cómo crearlo según spec §6.6), `GITLAB_BASE_URL` y `CODE_HOST_VERIFY_TIMEOUT_SECONDS` con su valor por defecto en el comentario.

- [x] **T-BE-00.04 · `hide_parameters=True` en el engine**
  - RF: RNF-BE-29; spec §12.
  - Depende de: —.
  - Hecho cuando: `build_engine` lo activa; un test provoca un error de base con un valor reconocible y comprueba que el valor no aparece en el texto de la excepción.

- [x] **T-BE-00.05 · `X-Tracking-Token` en CORS**
  - RF: RNF-BE-02; CA-B-08-05.
  - Depende de: —.
  - Hecho cuando: `app/cors.py` lo añade a `allow_headers`; un test de `test_cors.py` hace el *preflight* desde un origen permitido y la respuesta permite la cabecera.

- [x] **T-BE-00.06 · Docstrings de H-30** (contrato)
  - RF: RF-B-11 (H-30).
  - Depende de: —.
  - Hecho cuando: `app/services/job_openings.py`, `app/schemas/job_openings.py` y `app/api/routers/recruiter_job_openings.py` citan RF-B-11 donde decían RF-B-08 con el significado de 001; contrato regenerado.

- [x] **T-BE-00.07 · `reject_html` y `blank_to_none` en `schemas/common.py`**
  - RF: spec §10.1 (P-10).
  - Depende de: —.
  - Hecho cuando: las dos funciones son públicas en `schemas/common.py`, `schemas/job_openings.py` las importa y los tests de 001 pasan sin cambios.

- [x] **T-BE-00.08 · Relaciones `Application.job_opening` y `SkillEvidence.skill`**
  - RF: plan §7.1.
  - Depende de: —.
  - Hecho cuando: las dos relaciones existen con `lazy="raise"`; `alembic check` no detecta cambios de esquema.

- [x] **T-BE-00.09 · Excepciones nuevas**
  - RF: RNF-BE-22; spec §11.
  - Depende de: —.
  - Hecho cuando: `core/exceptions.py` define las diez de la sección 10 del plan (`ApplicationNotFoundException` hereda de `NotFoundException`; `fields` en `InvalidDeclaredSkillsException`, `InvalidCodeHostAccountsException` y `CodeHostUnavailableException`); el test parametrizado de excepciones comprueba código y estado de cada una.

## Fase 1 · Integración con GitHub y GitLab

- [x] **T-BE-01.01 · Puerto y doble de prueba**
  - RF: spec §6.1 (P-01, P-02).
  - Depende de: —.
  - Hecho cuando: `app/core/ports.py` define `CodeHostVerifier` (`timeout_seconds` y `async verify(provider, username) -> AccountCheck`), `AccountCheck` y `AccountCheckOutcome`; `tests/fakes.py` define `FakeCodeHostVerifier` con resultados por `(provider, username)`, retraso opcional, `asyncio.Barrier` opcional y registro de llamadas; un test del doble cubre esas cuatro cosas.

- [x] **T-BE-01.02 · Cliente compartido y configuración**
  - RF: RNF-BE-15, RNF-BE-29; spec §6.2, §6.5, §6.6 (P-03, P-04).
  - Depende de: T-BE-01.01.
  - Hecho cuando: `app/integrations/code_hosts.py` crea un `httpx.AsyncClient` por proceso al primer uso (`follow_redirects=False`, timeout = `CODE_HOST_VERIFY_TIMEOUT_SECONDS`, 1,5 por defecto), el `lifespan` lo cierra, un valor no numérico o ≤ 0 lanza `RuntimeError`, `GITLAB_BASE_URL` vale `https://gitlab.com` por defecto y los loggers `httpx` y `httpcore` quedan en WARNING con comentario del porqué; tests de cada punto.

- [x] **T-BE-01.03 · GitHub: respuestas válidas**
  - RF: RF-B-07 (CA-B-07-04, CA-B-07-05); spec §6.2, §6.3.
  - Depende de: T-BE-01.02.
  - Hecho cuando: `github.verify_user` con `MockTransport` devuelve `valid` con el `login` canónico para `200 User`, `account_is_organization` para `200 Organization` y `user_not_found` para `404`; la petición lleva `Authorization: Bearer`, `Accept`, `X-GitHub-Api-Version` y `User-Agent`.

- [x] **T-BE-01.04 · GitHub: errores y token ausente**
  - RF: CA-API-26; RNF-BE-15; spec §6.3, §6.6 (Q-02).
  - Depende de: T-BE-01.03.
  - Hecho cuando: con `MockTransport` y `caplog`: `401` → `unavailable` + ERROR "GITHUB_TOKEN rechazado"; `403`/`429` con `x-ratelimit-remaining: 0` o `Retry-After` → `unavailable` + WARNING; `5xx`, timeout y error de red → `unavailable` + WARNING; `3xx`, otro `4xx` o JSON inesperado → `unavailable` + ERROR con el código HTTP; `GITHUB_TOKEN` ausente o vacío → `unavailable` + ERROR "GITHUB_TOKEN no configurado", sin petición. Ningún log contiene el usuario.

- [x] **T-BE-01.05 · GitLab**
  - RF: CA-API-27; spec §6.2, §6.3.
  - Depende de: T-BE-01.02.
  - Hecho cuando: `gitlab.verify_user` con `MockTransport`: lista vacía → `user_not_found`; un usuario `active` → `valid` con `username` canónico; otro `state` → `user_not_found`; `429`, `5xx`, timeout o red → `unavailable` + WARNING; cualquier otra → `unavailable` + ERROR con el código HTTP; el usuario va en `params` y no aparece en ningún log.

- [x] **T-BE-01.06 · `HttpCodeHostVerifier` y dependencia**
  - RF: spec §6.1.
  - Depende de: T-BE-01.04, T-BE-01.05.
  - Hecho cuando: `HttpCodeHostVerifier` reparte por proveedor; `get_code_host_verifier` y `CodeHostVerifierDep` están en `api/dependencies.py`; un test comprueba que `app.dependency_overrides` la sustituye por el doble.

## Fase 2 · Crear la postulación

- [x] **T-BE-02.01 · Esquema de entrada**
  - RF: RF-B-07; CA-API-23, CA-API-24 (formato); spec §10.1.
  - Depende de: T-BE-00.07.
  - Hecho cuando: `schemas/applications.py` define `CandidateName`, `CandidateEmail`, `GitHubUsername`, `GitLabUsername` y `ApplicationCreate` (`extra="forbid"`); tests del esquema: nombre vacío, de 101 caracteres o con HTML; email con espacios y mayúsculas → recortado y en minúsculas; usuario con `/` o espacios; `""` → `None`; `declared_skill_ids: null` y elemento no UUID rechazados; campo desconocido rechazado.

- [x] **T-BE-02.02 · Comprobaciones de vacante y de fuente de evidencia**
  - RF: RF-B-07 (CA-B-07-02, CA-B-07-03); CA-API-21, CA-API-25 (consentimiento omitido); spec §10.2, pasos 2–4.
  - Depende de: T-BE-00.09, T-BE-02.01, T-BE-01.01.
  - Hecho cuando: `services/applications.create` responde, en este orden, `404 job_opening_not_found` (inexistente, `draft` o id no UUID), `409 job_opening_not_accepting_applications` (`closed`), `422 application_requires_evidence_source` y `422 repo_analysis_consent_required`; tests de servicio de cada caso.

- [x] **T-BE-02.03 · Email duplicado y habilidades declaradas**
  - RF: RF-B-07 (CA-B-07-09, en secuencia); RF-F1-07 (CA-F1-07-02); CA-API-22; spec §10.2, pasos 5–6; §10.3.
  - Depende de: T-BE-02.02.
  - Hecho cuando: `repositories/applications.email_exists` existe; mismo email (sin distinguir mayúsculas) en la misma vacante → `409 application_already_exists`, en otra vacante no; más de 15, repetidas o inexistentes → `422 invalid_declared_skills` con todos los motivos y `unknown_skill_ids`; con más de 15 no se consulta el catálogo.

- [x] **T-BE-02.04 · Comprobación externa con plazo común**
  - RF: RF-B-07 (CA-B-07-06, CA-B-07-07, CA-B-07-08, CA-B-07-10); CA-API-35; spec §6.4, §6.5 (Q-01, P-05).
  - Depende de: T-BE-02.03, T-BE-01.01.
  - Hecho cuando: el servicio cierra la transacción de lectura antes de llamar al verificador; las cuentas se comprueban en paralelo, cada una con `asyncio.timeout_at` sobre un plazo común (`verifier.timeout_seconds`); alguna inválida → `422 invalid_code_host_accounts` con todos los motivos, `unavailable` incluido; solo `unavailable` → `503 code_host_unavailable` sin guardar nada; un timeout del plazo deja un WARNING solo con el proveedor; sin cuentas no se lee `timeout_seconds`; con el doble lento y `timeout_seconds = 0.1` responde en < 0,4 s; si falla cualquier paso anterior, el doble no registra llamadas.

- [x] **T-BE-02.05 · Guardar la postulación**
  - RF: RF-B-07 (CA-B-07-01, CA-B-07-04); RF-F1-07 (CA-F1-07-01); CA-API-25 (sin cuentas); spec §7, §9.1.
  - Depende de: T-BE-02.04.
  - Hecho cuando: en una transacción se guarda la postulación (`stage = received`, usuarios canónicos, `analysis_status` `pending` o `not_applicable`, `repo_analysis_consent = false` sin cuentas, solo el SHA-256 del token) y una fila `skill_evidence` `declared` por habilidad; un `IntegrityError` de `uq_applications_job_opening_id_candidate_email` → `409 application_already_exists` y cualquier otro se relanza; el servicio devuelve el token en claro una sola vez. Añadido en la revisión (21 nov): `build_engine` quita el `DETAIL` de los errores del driver, para que un `IntegrityError` inesperado (p. ej. un `CHECK`) no deje datos del candidato en la traza (spec §12, RNF-BE-29).

- [x] **T-BE-02.06 · `on_application_created`**
  - RF: RF-B-07 (CA-B-07-11, CA-B-07-12); spec §4.
  - Depende de: T-BE-02.05.
  - Hecho cuando: se llama después del commit solo si hay alguna cuenta; si lanza una excepción, `create` termina con éxito y el log registra el error con el id de la postulación, sin nombre, email ni usuarios.

- [x] **T-BE-02.07 · `POST /v1/job-openings/{id}/applications`** (contrato)
  - RF: RF-B-07; CA-API-23 (sin llamar al proveedor), CA-API-28.
  - Depende de: T-BE-02.06, T-BE-01.06.
  - Hecho cuando: router en `api/routers/applications.py` con `ApplicationCreated` y `error_responses`; `201` con `Cache-Control: no-store`; un `422` de formato no llama al doble; contrato regenerado.

## Fase 3 · Seguimiento

- [x] **T-BE-03.01 · `candidate_visible_stage`**
  - RF: RF-B-08 (CA-B-08-04); spec §8.1.
  - Depende de: —.
  - Hecho cuando: función pura en `services/applications.py`; test parametrizado sin base con las cinco filas de la tabla de §8.1.

- [x] **T-BE-03.02 · Buscar por token**
  - RF: RF-B-08 (CA-B-08-03); RNF-BE-05; spec §7, §10.4.
  - Depende de: T-BE-02.05, T-BE-00.08.
  - Hecho cuando: `repositories/applications.get_by_tracking_token_hash` carga la vacante (`joinedload`) y solo las habilidades `declared` (`selectinload`); el servicio responde `404 application_not_found` sin cabecera o vacía (sin consultar la base), con una cadena corta, de 500 caracteres o con caracteres no válidos.

- [x] **T-BE-03.03 · `GET /v1/applications/tracking`** (contrato)
  - RF: RF-B-08 (CA-B-08-01, CA-B-08-02).
  - Depende de: T-BE-03.01, T-BE-03.02.
  - Hecho cuando: lee `X-Tracking-Token` (declarada en OpenAPI); `200 ApplicationTracking` con vacante, `applied_at`, etapa visible y habilidades declaradas, y `Cache-Control: no-store`; un test comprueba que la respuesta no tiene nombre, email, usuarios, idioma, motivos, nota ni puntuación; un middleware pone `Cache-Control: no-store` en toda respuesta de `/v1` sin su propio `Cache-Control` (plan, fila "Caché"), con tests del `404` del seguimiento, de una ruta del reclutador y de que se respeta la cabecera de una ruta; contrato regenerado y la ruta añadida a `frontend/src/lib/api/contract.test.ts`.

## Fase 4 · Panel del reclutador

- [x] **T-BE-04.01 · Listado por vacante**
  - RF: RF-B-09 (CA-B-09-01, CA-B-09-02, CA-B-09-06 listar); CA-API-29.
  - Depende de: T-BE-02.05.
  - Hecho cuando: `list_for_job_opening` ordena por `created_at DESC, id DESC`, pagina y filtra por `stage`; el servicio responde `404 job_opening_not_found` para una vacante inexistente y `items: []` para una `draft`; solo salen postulaciones de la vacante pedida.

- [x] **T-BE-04.02 · `GET /v1/recruiter/job-openings/{id}/applications`** (contrato)
  - RF: RF-B-09; CA-API-29 (filtro), CA-API-32 (parte).
  - Depende de: T-BE-04.01.
  - Hecho cuando: router en `api/routers/recruiter_applications.py` con sesión obligatoria; filtro `stage` como `Annotated[ApplicationStage | None, Query()]` (desconocido → `422`); `ApplicationSummary` sin email; la ruta entra en el test de `401`; contrato regenerado.

- [x] **T-BE-04.03 · Detalle de la postulación** (contrato)
  - RF: RF-B-09; CA-API-30, CA-API-32 (parte).
  - Depende de: T-BE-04.02, T-BE-00.08.
  - Hecho cuando: `GET /v1/recruiter/applications/{id}` devuelve `ApplicationDetail` con email, habilidades declaradas, motivos y nota interna; inexistente o id no UUID → `404 application_not_found`; contrato regenerado.

## Fase 5 · Etapas y descarte

- [x] **T-BE-05.01 · Cambio de etapa en el servicio**
  - RF: RF-B-09 (CA-B-09-03, CA-B-09-04, CA-B-09-06); RF-F3-04; CA-API-33; spec §8.
  - Depende de: T-BE-04.03.
  - Hecho cuando: `change_stage` lee con `FOR UPDATE` y solo avanza (se pueden saltar etapas); retroceder, repetir o mover una `rejected` → `409 invalid_stage_transition`; funciona con la vacante `closed`; `updated_at` posterior a `created_at` (el test retrasa antes `created_at`, plan §11).

- [x] **T-BE-05.02 · `POST /v1/recruiter/applications/{id}/stage`** (contrato)
  - RF: RF-B-09 (CA-B-09-04, parte API).
  - Depende de: T-BE-05.01.
  - Hecho cuando: `StageChangeRequest` solo acepta `in_review`, `interview` y `offer` (`rejected` → `422 validation_error`); devuelve el detalle; contrato regenerado.

- [x] **T-BE-05.03 · Descarte en el servicio**
  - RF: RF-F6-01 (CA-F6-01-01, CA-F6-01-02); CA-API-31; spec §8, §10.1 (P-06, P-07).
  - Depende de: T-BE-05.01.
  - Hecho cuando: `RejectRequest` rechaza motivos desconocidos o repetidos (`duplicate_value`) y una nota de 2001 caracteres; nota solo con espacios → `NULL`; motivos vacíos → `422 rejection_reason_required` antes de leer la postulación; guarda `stage`, motivos y nota con `FOR UPDATE`; descartar dos veces → `409`.

- [x] **T-BE-05.04 · `on_application_rejected` y `POST …/reject`** (contrato)
  - RF: RF-F6-01 (CA-F6-01-01); CA-API-32; spec §4.
  - Depende de: T-BE-05.03.
  - Hecho cuando: el punto de extensión se llama tras el commit y, si falla, la respuesta sigue siendo `200` y el log no tiene datos del candidato; la ruta devuelve el detalle; el test de `401` cuenta 11 rutas; contrato regenerado.

## Fase 6 · Concurrencia y logs

- [x] **T-BE-06.01 · Fixture `committed_client`**
  - RF: RNF-BE-19 (P-11).
  - Depende de: T-BE-05.04.
  - Hecho cuando: el fixture usa un engine propio sobre la base `_test`, una sesión por petición con commits reales y `TRUNCATE` de las tablas de datos al terminar; un test comprueba que una fila escrita por una petición la ve otra y que el siguiente test empieza vacío.

- [x] **T-BE-06.02 · Email duplicado a la vez**
  - RF: RF-B-07 (CA-B-07-09).
  - Depende de: T-BE-06.01.
  - Hecho cuando: dos postulaciones con el mismo email se lanzan con `asyncio.gather` y un `asyncio.Barrier(2)` en el doble; una recibe `201` y la otra `409 application_already_exists`, nunca `500`.

- [x] **T-BE-06.03 · Cambio de etapa a la vez**
  - RF: RF-B-09 (CA-B-09-05).
  - Depende de: T-BE-06.01.
  - Hecho cuando: dos `/stage` a la vez sobre la misma postulación dan un `200` y un `409 invalid_stage_transition`, nunca `500`. Las dos piden la misma etapa (p. ej. `interview`): con destinos crecientes las dos dan `200` legítimamente (revisión de la fase 5).

- [x] **T-BE-06.04 · Logs sin datos del candidato**
  - RF: RNF-BE-29; CA-API-34; spec §12.
  - Depende de: T-BE-05.04.
  - Hecho cuando: con `caplog` en DEBUG, crear con éxito, `422`, `503` del proveedor, email duplicado, seguimiento y descarte con nota no dejan el token, el email, el nombre, los usuarios ni la nota; un caso más con el cliente real sobre `MockTransport` cubre los logs de `httpx` (P-04); las respuestas `422` no devuelven el valor enviado; un `IntegrityError` inesperado (`CHECK`) no deja el `DETAIL` en el log de `uvicorn.error` ni en el de la app. El email duplicado simultáneo ya tiene su test de logs en `test_applications_concurrency.py` (T-BE-06.02); aquí, el secuencial (revisión de T-BE-06.02).

## Fase 7 · Cierre

- [x] **T-BE-07.01 · Contrato y aviso al frontend**
  - RF: RNF-BE-21; constitución XI.
  - Depende de: todas las anteriores.
  - Hecho cuando: las rutas nuevas declaran modelo de respuesta y `ErrorResponse` en sus errores; el contrato versionado coincide con `/openapi.json`; Aniel tiene la lista de rutas, esquemas y códigos (plan §6 y §10) para su plan del frontend; el aviso incluye que el esquema de `ApplicationCreate` publica `minLength` en `github_username` aunque la API acepta `""` como `null` (CA-API-24), por si el formulario valida contra el esquema (revisión de T-BE-02.07), y que el tipo generado marca `declared_skill_ids` y `repo_analysis_consent` como obligatorios (tienen valor por defecto), así que el formulario debe enviarlos siempre (revisión de la fase 2); y que desde T-BE-03.03 todas las respuestas de `/v1` llevan `Cache-Control: no-store` por defecto, también las de 001 (`/v1/skills`, `/v1/job-openings`), así que el navegador ya no las cachea (plan, fila "Caché"). También, que `RejectRequest` no publica `uniqueItems` en `reasons` aunque la API rechaza los repetidos (`duplicate_value`), y que el `maxLength` de `internal_note` se aplica después de recortar los espacios (revisión de T-BE-05.04).

- [x] **T-BE-07.02 · Revisión final**
  - RF: RNF-BE-01, RNF-BE-25.
  - Depende de: T-BE-07.01.
  - Hecho cuando: `.env.example` y `THIRD_PARTY.md` están al día; `/security-review` y un code-reviewer sobre el diff completo contra `main` no dejan blockers; la fila de RF-B-11 (H-30) está borrada de `specs/000-mvp/rf.md` §10 en un commit `docs:` aparte (plan §15).
  - Hecha (23 nov): `/security-review` sin hallazgos; el code-reviewer contra `origin/main` aprobó sin blockers. Su SHOULD-FIX (crear cargaba los requisitos de la vacante sin usarlos, dos consultas de más en el endpoint de 2 s) está corregido con su test; los NIT de documentación, aplicados. La errata de la spec §12, punto 3 (`hide_parameters` no basta), está corregida en la spec v0.6.

- [x] **T-BE-07.03 · Rendimiento en producción**
  - RF: RNF-BE-09, RNF-BE-10; spec §17.
  - Depende de: despliegue de la rama.
  - Hecho cuando: con `Server-Timing` y unas pocas postulaciones hechas con cuentas del equipo, crear ≤ 2 s y seguimiento y listado del panel ≤ 300 ms en el p95 (evidencia aquí, como en 001 T-BE-07.01). Si crear se acerca a 2 s, se baja `CODE_HOST_VERIFY_TIMEOUT_SECONDS`.
  - Primera medición (producción, 23 nov, tras el merge de !33; 5 postulaciones en «Backend Python semi-senior», 1 con la cuenta `raudev-h` y 4 con habilidades declaradas; 30 peticiones por ruta del panel y del seguimiento; `app;dur` de `Server-Timing`): crear con GitHub 1216 ms; crear con habilidades declaradas ~830 ms; seguimiento p95 320,5 ms; listado del panel p95 386,3 ms; detalle del panel p95 385,7 ms. Cada ida y vuelta a Supabase cuesta 63 ms: el tiempo es (1 + consultas) × 63 ms, como en 001.
  - Corrección (rama `fix/002-rendimiento-produccion`, decidido por Raúl el 23 nov): seguimiento y detalle en una sola consulta con `joinedload` (3 → 1) y el listado con `COUNT(*) OVER ()` (página y total en una, 3 → 2 contando el `SELECT 1` de la vacante). El pre-ping se mantiene. Además, `CODE_HOST_VERIFY_TIMEOUT_SECONDS=1` en FastAPI Cloud (paso de Raúl; spec §6.5: "se baja, no se sube"), para que el peor caso de crear (~0,9 s de base + plazo) quede por debajo de 2 s. Desplegado en el MR !37.
  - Segunda medición (producción, 23 nov, tras !37; 2 postulaciones más, 1 con `raudev-h`; 30 peticiones por ruta): crear con GitHub 1273 ms; crear con habilidades declaradas 920 ms; seguimiento p95 197,7 ms; detalle del panel p95 263,7 ms; listado del panel p95 329,3 ms (autenticación + `SELECT 1` de la vacante + página). Hecha con una desviación que Raúl acepta: el listado supera los 300 ms (`docs/decisions.md`, 23 nov). Pendiente, si hiciera falta: pedir la página antes y comprobar la vacante solo si sale vacía (~265 ms). En producción quedan 7 postulaciones de prueba con emails `perf-…@example.com`.

- [x] **T-BE-07.04 · Test de modelos frente a migraciones**
  - RF: RNF-BE-23; constitución VII.
  - Depende de: T-BE-07.01 (con todos los modelos de 002 ya escritos).
  - Hecho cuando: un test de `tests/test_db.py` compara los modelos con la base de test migrada (`alembic.autogenerate.compare_metadata`, lo mismo que hace `alembic check`) y falla si hay diferencias, para detectarlas con `pytest` en local y no solo en el job de migraciones del CI. Hoy ningún test lo cubre (lo vio el test-writer en T-BE-00.08; aprobado por Raúl el 20 nov).

## Cobertura

| RF | Criterios | Tareas |
|---|---|---|
| RF-B-07 | CA-B-07-01 a 12 (sin el 06, eliminado en la v0.5) | 01.03, 02.02 a 02.07, 06.02 |
| RF-B-08 | CA-B-08-01 a 05 | 00.05, 03.01 a 03.03 |
| RF-B-09 | CA-B-09-01 a 06 | 04.01, 05.01, 05.02, 06.03 |
| RF-F1-07 | CA-F1-07-01, 02 | 02.03, 02.05 |
| RF-F6-01 | CA-F6-01-01, 02 | 05.03, 05.04 |
| API | CA-API-21 a 35 | 21: 02.02 · 22: 02.03 · 23, 24: 02.01, 02.07 · 25: 02.02, 02.05 · 26: 01.04 · 27: eliminado en la v0.5 · 28: 02.07 · 29: 04.01, 04.02 · 30: 04.03 · 31: 05.03 · 32: 04.02, 04.03, 05.04 · 33: 05.01 · 34: 06.04 · 35: 02.04 |

Del frontend: CA-B-07-13, CA-B-07-14, CA-B-08-06, CA-B-08-07, CA-B-09-07, CA-F6-01-03 y la parte de interfaz de CA-B-07-02.
