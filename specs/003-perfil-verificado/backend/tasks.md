# Tasks · 003 Perfil verificado · Backend

Versión 0.1 · 23 de noviembre de 2026 · Raúl
Ruta en el repo: `specs/003-perfil-verificado/backend/tasks.md`

Fuente: `specs/003-perfil-verificado/backend/plan.md` (v0.2, cerrado) y `specs/003-perfil-verificado/spec.md` (v0.4, sin GitLab, en revisión).

Estado: **aprobadas por Raúl** (23 nov), en ejecución.

## Convenciones

Las de `specs/002-postulaciones/backend/tasks.md`, y además:

- Cada tarea debe durar **menos de 30 min**. El orden es el de dependencia. `[ ]` pendiente · `[x]` hecha.
- **Hecho cuando** incluye siempre `uv run pytest` y `uv run ruff check --no-cache . && uv run ruff format --no-cache --check .` en verde.
- **(contrato):** la tarea cambia `/openapi.json` y regenera en su mismo commit `frontend/openapi/openapi.json` y `frontend/src/lib/api/types.gen.ts` (`npm run generate:api`). Si añade una ruta `/v1`, la añade también a `frontend/src/lib/api/contract.test.ts`.
- Los tests nunca llaman a la red: `FakeGitHubReader` (`tests/fakes.py`) o `httpx.MockTransport`.
- **Base de test propia:** en este worktree, `TEST_DATABASE_URL` apunta a `nexotech_003_test` en la IP del contenedor (`172.18.0.2:5432`; el puerto 5433 por loopback se cuelga). Cada worktree tiene su propia base, así que no choca con 002; dentro de esta rama, el test-writer y el implementer no corren pytest a la vez.
- **(espera a 002):** necesita una fase de 002 que aún no está en la rama.
- Flujo por tarea (`.claude/WORKFLOW.md`): test-writer → implementer → code-reviewer → aprobación humana → un commit con el id de la tarea.

## Orden de arranque

El 23 nov la rama se rebasó sobre `feat/002-postulaciones-backend` (`1c692da`), que ya incluye el refactor sin GitLab (plan §16) y la migración `d968fa97e96f`. Ya no hay que esperar al refactor: la migración de T-BE-00.01 cuelga de `d968fa97e96f`. Siguen esperando a 002 las partes marcadas de las fases 5, 9 y 10.

## Fase 0 · Preparación

- [x] **T-BE-00.01 · Migración y modelo**
  - RF: RF-F1-06 (CA-F1-06-01, formato); CA-API-40; spec §13.1; plan P-09, §7.1.
  - Depende de: —.
  - Hecho cuando: la migración `add verified profile columns` añade `ownership_challenge_code` (varchar(16) NN, valor por defecto de P-09), `github_ownership_verified_at` con `ck_applications_github_ownership_requires_username` y `analysis_attempts` (NN, 0); `downgrade` lo deshace; el modelo `Application` las declara con `server_default` y `eager_defaults`; `alembic check` limpio; tests: las filas creadas antes del `upgrade` reciben códigos distintos con el formato `xxxx-xxxx-xx` (hex, sin "nexotech"), un `INSERT` en SQL que no nombra las columnas recibe código, y `upgrade → downgrade → upgrade` funciona; la migración entra en la tabla de `data-model.md` §5 en el mismo MR.

- [x] **T-BE-00.02 · Enums nuevos**
  - RF: spec §5; constitución v0.6 (glosario).
  - Depende de: —.
  - Hecho cuando: `models/enums.py` define `EvidenceLevel` (`strong`, `weak`), `OwnershipStatus` (`verified`, `not_verified`) y `OwnershipCheckResult` (`verified`, `code_not_found`, `user_not_found`, `unavailable`); test de sus valores.

- [x] **T-BE-00.03 · Excepciones nuevas**
  - RF: spec §12; plan §9.
  - Depende de: —.
  - Hecho cuando: `core/exceptions.py` define `AnalysisNotRelaunchableException` (409 `analysis_not_relaunchable`), `ApplicationHasNoAccountsException` (409 `application_has_no_accounts`) y `TooManyOwnershipChecksException` (429 `too_many_ownership_checks`); entran en el test parametrizado de excepciones.

- [x] **T-BE-00.04 · `analysis_settings.py`**
  - RF: spec §10.1; CA-API-41; plan P-15.
  - Depende de: —.
  - Hecho cuando: una función por variable (`ANALYSIS_MAX_REPOSITORIES`, `EVIDENCE_STRONG_MIN_REPOSITORIES`, `EVIDENCE_RECENT_ACTIVITY_MONTHS`, `EVIDENCE_LANGUAGE_MIN_SHARE`, `GITHUB_RATE_LIMIT_RESERVE`) lee el entorno en cada uso, devuelve el valor por defecto si falta o está vacía y lanza `RuntimeError` si no es entero o está fuera de rango (≥ 1; 1–100 para el porcentaje; ≥ 0 para la reserva); test parametrizado, con `GITHUB_RATE_LIMIT_RESERVE=0` válido.

- [x] **T-BE-00.05 · `.env.example`**
  - RF: spec §10.1; RNF-BE-01; plan P-17.
  - Depende de: T-BE-00.04.
  - Hecho cuando: documenta las cinco variables de §10.1 sin valor, con el valor por defecto en el comentario, y `SEED_DEMO_GITHUB_USERNAME` y `SEED_FRONTEND_URL` (fase 8).

- [x] **T-BE-00.06 · Alias del catálogo**
  - RF: RF-F1-02; spec §7.3 (H-11, H-30).
  - Depende de: —.
  - Hecho cuando: en `app/seed/skills.json`, `.csproj` → `*.csproj`, `.github/workflows` → `.github/workflows/`, Docker con los cuatro nombres de compose, y añadidos los nombres comunes que faltan (`mongo` como imagen, `google-cloud-storage`, etc.); las habilidades no detectables (p. ej. `git`) se listan en `plan.md` §7 (JSON no admite comentarios); un test del catálogo comprueba que cada alias tiene una de las tres formas de §7.3 o es un token en minúsculas, y que no hay alias repetidos entre habilidades. La habilidad `gitlab-ci` se queda.

## Fase 1 · Funciones puras

Todo en `app/services/skill_detection.py` y `app/services/verified_profile.py`, sin sesión, sin red y sin lector (RNF-BE-20). Los tipos de entrada (`RepositoryInfo`, `TreeEntry`, `LanguageShares`) se crean aquí en `core/ports.py` como `dataclass(frozen=True)` (plan P-02); el `Protocol` llega en la fase 2.

- [x] **T-BE-01.01 · Tipos de datos del lector**
  - RF: plan P-02.
  - Depende de: —.
  - Hecho cuando: `core/ports.py` define `RepositoryInfo` (`full_name`, `url`, `default_branch`, `last_activity_at`, `is_fork`, `is_archived`, `owner`), `TreeEntry` (`path`, `is_file`, `size_bytes | None`) y `LanguageShares`; son inmutables (test).

- [x] **T-BE-01.02 · `select_repositories`**
  - RF: RF-F1-01 (CA-F1-01-03); CA-F1-02-10; spec §7.1 (H-06, H-29).
  - Depende de: T-BE-01.01.
  - Hecho cuando: recibe listado, fijados, usuario y máximo; descarta forks, archivados y ajenos (`owner` distinto del usuario, sin distinguir mayúsculas); primero los fijados en su orden, luego por `last_activity_at` desc con desempate por `full_name`, sin repetir, hasta el máximo; tabla de casos y un test de determinismo (misma entrada en otro orden → misma salida).

- [x] **T-BE-01.03 · `select_files_to_read`**
  - RF: CA-F1-02-06 (5 archivos), CA-F1-02-07 (100 KB); spec §7.2.
  - Depende de: T-BE-01.01.
  - Hecho cuando: del árbol elige solo `requirements.txt`, `pyproject.toml`, `package.json` y los cuatro nombres de compose, en la raíz o en una carpeta de primer nivel; descarta los de más de 100 KB o sin tamaño; como mucho 5, primero los de la raíz y después por ruta; tabla de casos.

- [x] **T-BE-01.04 · Normalización y analizadores**
  - RF: CA-F1-02-02, CA-F1-02-04, CA-F1-02-05, CA-F1-02-07; spec §7.2, §7.3 (H-31).
  - Depende de: —.
  - Hecho cuando: `normalize_package` corta en el primer `[ < > = ! ~ ; @` (salvo el `@` inicial) o espacio, pasa `_` a `-` y a minúsculas; analizadores de `requirements.txt` (ignora líneas con `-` o `#` inicial, corta en `#`), `pyproject.toml` (`[project] dependencies`, `optional-dependencies`, `[dependency-groups]` solo cadenas, `[tool.poetry.*dependencies]`), `package.json` (claves de `dependencies`, `devDependencies`, `peerDependencies`) y compose (`image:` línea a línea, sin comillas, salta `$`, nombre tras la última `/` y antes de `:` o `@`); TOML/JSON inválido o `RecursionError` → "no interpretable" sin excepción; tabla de casos por analizador.

- [x] **T-BE-01.05 · Coincidencia de rutas con alias**
  - RF: CA-F1-02-03, CA-F1-02-05 (primer nivel); spec §7.3.
  - Depende de: T-BE-01.01.
  - Hecho cuando: `nombre` coincide con el nombre del archivo en minúsculas, `*.ext` con la extensión, `carpeta/` con cualquier archivo bajo esa carpeta desde la raíz; solo rutas de la raíz o de primer nivel, más `.github/workflows/`; tabla de casos; compara el nombre de archivo y la carpeta sin distinguir mayúsculas, con la misma comparación que `select_files_to_read` (revisión de T-BE-01.03).

- [x] **T-BE-01.06 · `detect_skills` y la evidencia**
  - RF: RF-F1-02 (CA-F1-02-01 a 05, 08, 09, 10); spec §7.2 a §7.4.
  - Depende de: T-BE-01.02 a T-BE-01.05.
  - Hecho cuando: con lenguajes (umbral `EVIDENCE_LANGUAGE_MIN_SHARE` como parámetro), rutas, contenidos leídos y el catálogo, devuelve evidencias `(skill, repo, file_path | None, evidence_url, last_activity_at)` sin duplicados (misma habilidad, repo y archivo); el enlace al archivo es `…/blob/<rama>/<ruta>` codificado por segmentos (rama con `/`, ruta con espacios) y el del lenguaje es el repo; una prueba que no cabe en su columna (255/500/1000) se salta; coincidencias exactas, nunca subcadenas; misma entrada → misma salida; el lenguaje `Dockerfile` que informa GitHub no cuenta como lenguaje (spec §7.2), aunque `dockerfile` sea alias de `docker` (que se detecta por el archivo). Ordena las evidencias (los analizadores devuelven `set`) para que el resultado no dependa de `PYTHONHASHSEED` (CA-F1-02-10; revisión de T-BE-01.04).

- [x] **T-BE-01.07 · Datos de la demo**
  - RF: CA-F1-02-11 (spec v0.5); plan §3 (C-04).
  - Depende de: T-BE-01.06, T-BE-01.09, T-BE-00.06.
  - Hecho cuando: `tests/data/demo_repositories.json` copia lo que lee la detección de los repos fijados de `raudev-h` y `printaniel` (lenguajes, rutas de la raíz, del primer nivel y de `.github/workflows/`, y los archivos que elige `select_files_to_read`; nada más); con el catálogo real, la detección devuelve FastAPI y PostgreSQL, y en el perfil con Docker declarado, Docker sale en `declared_only_skills` (no hay prueba de Docker en esos repos).

- [x] **T-BE-01.08 · `evidence_level`**
  - RF: RF-F1-03 (CA-F1-03-01 a 03); spec §9.
  - Depende de: T-BE-00.02.
  - Hecho cuando: recibe las evidencias de una habilidad, la fecha actual y los umbrales; `strong` con ≥ N repos distintos y alguno con actividad en los últimos M meses, si no `weak`; varias evidencias del mismo repo cuentan una vez; tabla de casos con los umbrales por defecto y con otros, incluidos los bordes de la fecha.

- [x] **T-BE-01.09 · `build_verified_profile`**
  - RF: RF-F1-03 (CA-F1-03-04); RF-F1-04 (CA-F1-04-01, 02, 05); RF-F1-07 (CA-F1-07-03, 04); spec §9, §11.1, §11.2.
  - Depende de: T-BE-01.08.
  - Hecho cuando: con el estado del análisis, la cuenta (o ninguna), si está verificada, las evidencias detectadas y declaradas y los umbrales, devuelve una estructura interna con `account`, `detected_skills` (ordenadas por categoría y nombre, con `repository_count`, `last_activity_at`, los dos niveles y como mucho 5 pruebas de los repos más recientes) y `declared_only_skills`; `verified_evidence_level` es `null` sin verificar e igual a `evidence_level` verificada; sin `completed` → `detected_skills: []`; sin cuenta → `account: None`; una declarada detectada solo sale en `detected_skills`.

## Fase 2 · Lectura de GitHub

- [x] **T-BE-02.01 · `GitHubReader`, `GitHubReadError` y el doble**
  - RF: spec §10; plan P-01.
  - Depende de: T-BE-01.01.
  - Hecho cuando: `core/ports.py` define el `Protocol` con `rate_limit_remaining`, `list_repositories`, `list_pinned_repositories`, `get_languages`, `get_tree`, `get_file` y `get_bio`, y `GitHubReadError(kind)` con `repository`, `transient`, `rate_limited`, `token_rejected` y `unexpected` (el `404` del usuario no es error: el listado devuelve `[]` y la bio `None`, spec §6.3 H-10); `tests/fakes.py` define `FakeGitHubReader` con respuestas y errores por llamada, retraso opcional, `remaining` por respuesta y registro de llamadas; test del doble.

- [x] **T-BE-02.02 · Listado y `rate_limit`**
  - RF: CA-API-38 (listado); CA-F1-01-07, CA-F1-01-08; plan P-13, P-16.
  - Depende de: T-BE-02.01.
  - Hecho cuando: `HttpGitHubReader` en `integrations/github.py` sobre el cliente compartido; `GET /users/{u}/repos?type=owner&sort=pushed&per_page=100` con `timeout=10` → `RepositoryInfo`; `404` → `[]`; `GET /rate_limit` → restantes; cada respuesta expone `x-ratelimit-remaining`; con `MockTransport`: `401` → `token_rejected` + ERROR «GitHub rejected GITHUB_TOKEN», como en 002, límite agotado → `rate_limited`, `5xx`/timeout/red → `transient`, inesperado → `unexpected` con el código HTTP; el usuario va codificado con `quote(…, safe="")` y no aparece en el log; un repo con `pushed_at` o `default_branch` a `null` (p. ej. vacío) se descarta en el cliente, con un caso en su tabla de tests (revisión de T-BE-01.01).

- [x] **T-BE-02.03 · Lenguajes, árbol y archivo**
  - RF: CA-API-38 (repo vacío, redirección); CA-F1-01-05; plan P-13.
  - Depende de: T-BE-02.02.
  - Hecho cuando: `get_languages` pasa bytes a porcentaje; `get_tree` (`recursive=1`) devuelve rutas y tamaños y acepta `truncated`; `get_file` usa `Accept: application/vnd.github.raw+json`; `404`, `409` y `3xx` → `repository`; resto de clases como en 02.02; rutas codificadas por segmentos; ningún log con repo, ruta ni URL. El contenido se decodifica con `utf-8` (no `utf-8-sig`) y un `UnicodeDecodeError` cuenta como archivo no interpretable (se salta), no como `unexpected` (revisión de T-BE-01.04).

- [x] **T-BE-02.04 · Fijados por GraphQL**
  - RF: CA-API-38 (GraphQL); CA-F1-01-11; plan P-11.
  - Depende de: T-BE-02.02.
  - Hecho cuando: `POST https://api.github.com/graphql` con la consulta de P-11 y el token; `200` con `errors` (p. ej. `NOT_FOUND`) → `unexpected`; nodos → `RepositoryInfo`; un nodo con `pushedAt` o `defaultBranchRef` a `null` (p. ej. repo vacío) se descarta en el cliente, con un caso en su tabla de tests (revisión de T-BE-01.01); resto de clases como en 02.02.

- [x] **T-BE-02.05 · Bio y dependencia**
  - RF: RF-F1-06 (CA-F1-06-10); spec §8.2; plan P-12.
  - Depende de: T-BE-02.02.
  - Hecho cuando: `get_bio` usa `GET /users/{login}` con el timeout de 002 (`null` → `""`, `404` → `None`); la bio no aparece en ningún log; `get_github_reader` y `GitHubReaderDep` en `api/dependencies.py`, sustituibles con `app.dependency_overrides` (test).

## Fase 3 · Análisis

- [x] **T-BE-03.01 · Reclamar**
  - RF: spec §6.1; plan P-06, §7.2.
  - Depende de: T-BE-00.01.
  - Hecho cuando: `repositories/applications.claim_for_analysis(id, mode, now)` con el `UPDATE … RETURNING analysis_started_at` condicional (`created` exige `pending`; `sweep` exige atascado); fija `running`, `started_at`, borra `finished_at` y `error` y suma `analysis_attempts`; si no hay fila devuelve `None`; tests de cada modo y de que un segundo reclamo de `created` devuelve `None`.

- [x] **T-BE-03.02 · Guardar con comprobación**
  - RF: CA-F1-01-17; spec §6.1; plan P-08.
  - Depende de: T-BE-03.01.
  - Hecho cuando: `get_for_analysis_save` con `FOR UPDATE` solo de `applications` y `replace_detected_evidence`; el servicio guarda en un solo `commit` si sigue `running` con el mismo `started_at` (borra las `detected`, inserta las nuevas, fija `finished_at`, estado y motivo) y, si no, descarta y deja un log sin datos del candidato; las `declared` no se tocan; test de reclamar dos veces y guardar el primero.

- [x] **T-BE-03.03 · Orquestación feliz**
  - RF: CA-F1-01-02, CA-F1-01-04, CA-F1-02-06; spec §6.3; plan P-04, §7.3.
  - Depende de: T-BE-03.02, T-BE-02.01, T-BE-01.06.
  - Hecho cuando: `run_analysis` con `FakeGitHubReader` y la base de test: reserva → listar → fijados → por repo lenguajes, árbol y como mucho 5 archivos → `detect_skills` con el catálogo cargado una vez → `completed` con evidencias; sin repos analizables o usuario inexistente → `failed` / `no_public_repos`; con 10 repos, como mucho 73 llamadas al doble (`rate_limit`, listado, fijados y 10 × 7); durante la ejecución el estado es `running` sin `finished_at`; el servicio descarta un archivo cuyo texto supere `MAX_FILE_BYTES` en bytes UTF-8 antes de interpretarlo (el árbol y el archivo se piden en dos peticiones y el contenido pudo cambiar entre ambas; revisión de T-BE-02.03).

- [x] **T-BE-03.04 · Clases de fallo y reintento**
  - RF: CA-F1-01-05, 06, 07, 11; CA-F1-02-07, 08; spec §6.3.
  - Depende de: T-BE-03.03.
  - Hecho cuando: `_call_with_retry` reintenta una vez `transient` y después `failed` / `network_error`; `repository` salta el repo o el archivo y lo cuenta; `rate_limited` → `rate_limited`; `token_rejected` y `unexpected` al listar → `unexpected_error`; fallo de fijados → sigue con recientes y WARNING; ningún `failed` guarda evidencias detectadas; tabla de casos con el doble.

- [x] **T-BE-03.05 · Reserva y plazo**
  - RF: CA-F1-01-08, CA-F1-01-09; spec §6.5, §10.
  - Depende de: T-BE-03.04, T-BE-00.04.
  - Hecho cuando: `remaining` por debajo de `GITHUB_RATE_LIMIT_RESERVE` antes de empezar → `rate_limited` sin otras llamadas; si baja durante el análisis, se detiene igual; con reserva 0 no se comprueba; `asyncio.timeout(60)` (parámetro de prueba pequeño, doble lento) → `network_error`.

- [x] **T-BE-03.06 · Log final y `on_analysis_completed`**
  - RF: CA-F1-01-19, CA-F1-01-20; spec §4, §6.3.
  - Depende de: T-BE-03.05.
  - Hecho cuando: un INFO con id, duración, peticiones, repos y archivos saltados, sin usuario, repos ni rutas; test de que los archivos saltados cuentan por fallo del repo, por `None` y por tamaño (revisión de T-BE-03.04); `on_analysis_completed` se llama tras el `commit` solo con `completed`; si lanza, el análisis sigue `completed` y el error va al log sin datos del candidato. *Sustituido por T-BE-03.07 (spec v0.6).*

- [x] **T-BE-03.07 · `on_analysis_saved` en la transacción del guardado**
  - RF: CA-F1-01-02, CA-F1-01-20; spec v0.6 §4, §6.1; spec 004 Q-10; plan §7.3.
  - Depende de: T-BE-03.06.
  - Hecho cuando: `on_analysis_completed` desaparece; `on_analysis_saved(session, application_id)` (vacío, en `app/services/applications.py`) se llama desde `save_analysis_result` con la sesión del guardado, antes del `commit`, con `completed` y con `failed`, y no si se descarta; si lanza, se revierte todo (estado, motivo, evidencias detectadas) y la fila sigue `running` con su `started_at`; `run_analysis` no relanza: ERROR solo con el id e INFO final con `saved=False`; tests de cada caso, incluido que el hook ve dentro de la transacción las evidencias nuevas.

## Fase 4 · Lanzador y barrido

- [x] **T-BE-04.01 · `AnalysisLauncher`**
  - RF: CA-F1-01-18; spec §6.2; plan P-05.
  - Depende de: T-BE-03.06.
  - Hecho cuando: `Semaphore(3)`, `set` de tareas vivas, `launch(id, mode, started_at=None)` y `shutdown()` que cancela y espera; con 4 tareas que esperan un `asyncio.Event`, la cuarta no reclama hasta que acaba una; `get_analysis_launcher` con `lru_cache`; fixture `autouse` con `RecordingLauncher` en `tests/fakes.py`.

- [x] **T-BE-04.02 · `on_application_created`**
  - RF: CA-F1-01-01; spec §4.
  - Depende de: T-BE-04.01.
  - Hecho cuando: llama a `launch(id, mode=created)`; el `201` de crear con cuenta registra el id en `RecordingLauncher` y sin cuenta no; la respuesta no espera al análisis.

- [x] **T-BE-04.03 · `sweep_stuck_analyses`**
  - RF: CA-F1-01-15; spec §6.2; plan P-07, §7.2.
  - Depende de: T-BE-03.01.
  - Hecho cuando: en una transacción, `fail_exhausted_stuck` pasa a `failed` / `unexpected_error` los atascados con `analysis_attempts >= 3` y `list_stuck_ids` devuelve hasta 20 con menos intentos (`running` > 5 min o `pending` creado > 5 min); los no atascados no salen; el modo `sweep` de `claim_for_analysis` también exige `analysis_attempts < 3` (un análisis esperando en el semáforo más de 5 min no debe superar el tope; revisión de T-BE-03.01); tests con fechas retrasadas.

- [x] **T-BE-04.04 · Bucle en el `lifespan`**
  - RF: spec §6.2; plan P-07.
  - Depende de: T-BE-04.02, T-BE-04.03.
  - Hecho cuando: el `lifespan` arranca una tarea que barre al arrancar y cada 120 s y lanza cada id con `mode=sweep`; un error en una pasada va al log y no para el bucle; al apagarse cancela el bucle y llama a `launcher.shutdown()`; test del bucle con intervalo pequeño y lanzador falso.

## Fase 5 · Perfil en las respuestas

- [x] **T-BE-05.01 · Cargar todas las evidencias**
  - RF: plan P-14; spec §21.
  - Depende de: T-BE-01.09, T-BE-00.01.
  - Hecho cuando: `_with_detail_relations()` carga todas las evidencias con su habilidad ; `declared_skills` del seguimiento y del detalle sigue con solo las declaradas (test); sin N+1 (número de sentencias constante con 1 y con 20 evidencias). Se hizo con un solo `joinedload` (1 sentencia, como T-BE-07.03 de 002); el 24 nov, tras medir en producción (T-BE-10.03), pasó a 2 sentencias con `selectinload`, la alternativa de P-14.

- [x] **T-BE-05.02 · Esquemas del perfil** (contrato)
  - RF: spec §11.1, §11.2; plan §6.3.
  - Depende de: T-BE-05.01.
  - Hecho cuando: `ProfileSkill`, `EvidenceItem`, `RecruiterDetectedSkill`, `CandidateDetectedSkill`, `RecruiterAccount`, `CandidateAccount`, `RecruiterVerifiedProfile`, `CandidateVerifiedProfile` y `OwnershipCheck`; `EvidenceLevel` y `OwnershipStatus` publicados como enums; las versiones del candidato no tienen `username`, `ownership_verified_at` ni `evidence`.

- [x] **T-BE-05.03 · Crear y seguimiento** (contrato)
  - RF: CA-F1-06-01; CA-F1-04-02, 04, 05; spec §11.3.
  - Depende de: T-BE-05.02.
  - Hecho cuando: el `201` devuelve `ownership_challenge_code` (`null` sin cuenta); el seguimiento añade `analysis_status`, `analysis_error`, `ownership_challenge_code` y `verified_profile` del candidato; un test comprueba que el cuerpo no tiene usuarios, nombres de repo, enlaces ni fechas de verificación.

- [x] **T-BE-05.04 · Listado y detalle** (contrato)
  - RF: CA-F1-04-01, 02, 03, 05; CA-F1-07-04.
  - Depende de: T-BE-05.02.
  - Hecho cuando: `ApplicationSummary` añade `analysis_status`; `ApplicationDetail` añade `analysis_status`, `analysis_error`, `analysis_finished_at` y `verified_profile` del reclutador; con evidencias sembradas en `completed`, el detalle devuelve el orden, los niveles y como mucho 5 pruebas.

- [x] **T-BE-05.05 · `/stage` y `/reject`** (espera a 002, fase 5)
  - RF: CA-F1-04-06.
  - Depende de: T-BE-05.04 y T-BE-05.04 de 002.
  - Hecho cuando: las dos rutas devuelven el detalle con los campos nuevos (test de cada una).

## Fase 6 · Relanzar

- [x] **T-BE-06.01 · Relanzar en el servicio**
  - RF: CA-F1-01-12, CA-F1-01-13; spec §6.4; plan P-06, §7.2.
  - Depende de: T-BE-04.01, T-BE-05.04.
  - Hecho cuando: `claim_for_relaunch` con `FOR UPDATE`: `failed` → `attempts = 0` y reclamo; otro estado → `409 analysis_not_relaunchable`; después del `commit`, `launch(id, mode=relaunch, started_at)`; la tarea comprueba antes de leer que el `started_at` sigue siendo el suyo; al terminar, las `detected` son las nuevas y las `declared` siguen.

- [x] **T-BE-06.02 · `POST /v1/recruiter/applications/{id}/analysis`** (contrato)
  - RF: CA-F1-01-12; CA-API-36.
  - Depende de: T-BE-06.01.
  - Hecho cuando: `202 ApplicationDetail` en `running`; inexistente o id no UUID → `404 application_not_found`; sin sesión → `401` (el test parametrizado de `401` sube en 1); ruta añadida a `contract.test.ts`.

## Fase 7 · Verificación de propiedad

- [x] **T-BE-07.01 · Límite de comprobaciones**
  - RF: CA-F1-06-06; spec §8.2; plan P-10.
  - Depende de: T-BE-00.03.
  - Hecho cuando: segunda instancia de `LoginRateLimiter` (5 en 10 min, bloqueo 10 min, clave `(str(id), "ownership")`) con su getter y un fixture `autouse` que la limpia; la sexta comprobación → `TooManyOwnershipChecksException`; el bloqueo de 10 min sale de una constante y un test comprueba que el mensaje de la excepción la cita (revisión de T-BE-00.03).

- [x] **T-BE-07.02 · `ownership.verify` en el servicio**
  - RF: CA-F1-06-02, 03, 04, 05, 07, 10; spec §8.2, §8.3.
  - Depende de: T-BE-07.01, T-BE-02.05, T-BE-00.01.
  - Hecho cuando: sigue el orden de §8.2 (token → sin cuenta `409` → límite → ya verificada `200` sin llamar → bio); bio con el código → `verify_ownership` (solo si la fecha es `NULL`) y `verified`; sin código → `code_not_found`; usuario inexistente → `user_not_found`; no se pudo leer → `503 code_host_unavailable`; los pasos que no llaman a GitHub no cuentan para el límite; verificar una postulación deja `not_verified` otra con la misma cuenta; la bio no se guarda ni sale en el log.

- [x] **T-BE-07.03 · `POST /v1/applications/tracking/ownership-verification`** (contrato)
  - RF: CA-API-37; spec §11.4.
  - Depende de: T-BE-07.02, T-BE-05.03.
  - Hecho cuando: lee `X-Tracking-Token`; `200 OwnershipVerification` (seguimiento + `ownership_check`, `null` si no se llamó a GitHub); token ausente, vacío o inexistente → `404 application_not_found`; sin cuenta → `409`; todas con `Cache-Control: no-store`; ruta añadida a `contract.test.ts`.

## Fase 8 · Seed de demo

- [x] **T-BE-08.01 · `--with-demo-applications`**
  - RF: spec §13.2; plan P-17; RNF-BE-31.
  - Depende de: T-BE-04.02.
  - Hecho cuando: crea en `pending` la postulación con `SEED_DEMO_GITHUB_USERNAME` (consentimiento `true`) y tres candidatos sintéticos solo con declaradas distintas; no marca nada verificado; si ya existe el email en la vacante, la deja y avisa; imprime con `print()` `{SEED_FRONTEND_URL}/tracking#<token>` una vez por postulación nueva y nunca con `logging`; idempotente; sin `SEED_DEMO_GITHUB_USERNAME` crea solo las tres declaradas y avisa.

## Fase 9 · Concurrencia y logs (espera a 002, fase 6)

- [x] **T-BE-09.01 · Relanzar a la vez**
  - RF: CA-F1-01-14.
  - Depende de: T-BE-06.02 y `committed_client` (T-BE-06.01 de 002).
  - Hecho cuando: dos `POST …/analysis` con `asyncio.gather` → un `202` y un `409`, nunca `500`.

- [x] **T-BE-09.02 · Barrido en dos instancias**
  - RF: CA-F1-01-16.
  - Depende de: T-BE-04.03, `committed_client`.
  - Hecho cuando: dos barridos y reclamos con `mode=sweep` a la vez sobre los mismos atascados (sesiones distintas) → cada análisis se reclama una sola vez.

- [x] **T-BE-09.03 · Verificar a la vez**
  - RF: CA-F1-06-08.
  - Depende de: T-BE-07.03, `committed_client`.
  - Hecho cuando: dos verificaciones con `asyncio.Barrier(2)` en el doble → la fecha guardada es la de la primera y ninguna da `500`.

- [x] **T-BE-09.04 · Logs sin datos del candidato**
  - RF: CA-API-39; CA-F1-06-10; spec §14.
  - Depende de: T-BE-07.03, T-BE-03.06.
  - Hecho cuando: con `caplog` en DEBUG, un análisis completo, uno fallido (con `HttpGitHubReader` sobre `MockTransport`, para cubrir los logs de `httpx`), una verificación con éxito y otra con `code_not_found` no dejan el usuario, nombres de repo, rutas, URL, la bio, el código de verificación ni el token.

## Fase 10 · Cierre (espera a 002 en `main`)

- [x] **T-BE-10.01 · Contrato y aviso al frontend**
  - RF: RNF-BE-21; constitución XI.
  - Depende de: todas las anteriores.
  - Hecho cuando: las rutas nuevas declaran modelo y `ErrorResponse`; el contrato versionado coincide con `/openapi.json`; Aniel tiene la lista de campos, esquemas y códigos (plan §6 y §9) para el plan del frontend.

- [x] **T-BE-10.02 · Revisión final**
  - RF: RNF-BE-01, RNF-BE-25.
  - Depende de: T-BE-10.01.
  - Hecho cuando: `.env.example` al día; `/security-review` y un code-reviewer sobre el diff completo contra `main` sin blockers; filas de `rf.md` §10 cerradas y añadidas (spec §19) y `data-model.md` §3.5, §5 y §6 al día, en un commit `docs:` aparte.

- [x] **T-BE-10.03 · Rendimiento en producción**
  - RF: RNF-BE-09, RNF-BE-10, RNF-BE-11; spec §21; plan §14 (riesgos 2 y 5).
  - Depende de: despliegue de la rama.
  - Hecho cuando: con el seed en producción, el log de §6.3 muestra análisis de 10 repos en ≤ 60 s y ≤ 150 peticiones; detalle y seguimiento ≤ 300 ms y crear ≤ 2 s en el p95 (`Server-Timing`), también con una postulación sintética de unas 300 evidencias (la consulta del detalle es un solo JOIN con todas las evidencias: si pasa de 300 ms, `selectinload` para `skill_evidence`, alternativa de P-14; revisión final, 24 nov); evidencia anotada aquí.
  - Medición (producción, 24 nov, tras el merge de !36; seed con `--with-demo-applications` y la cuenta `raudev-h`, análisis `completed` con 9 habilidades detectadas y 22 evidencias; 30 peticiones por ruta, `app;dur` de `Server-Timing`): detalle p95 328,0 ms; seguimiento p95 260,9 ms; listado p95 328,5 ms (desviación ya aceptada en 002); crear con GitHub 972 ms y con declaradas 974 ms. En local, con 300 evidencias y 63 ms por sentencia: detalle p95 181,9 ms y seguimiento 128,0 ms (no mide el coste de red de las filas). Postgres ejecuta la consulta del detalle en 0,16 ms: el exceso son idas y vueltas por el tamaño del JOIN (~3,6 KB por fila). Raúl acepta la desviación (24 nov). El arreglo con `selectinload` queda en la rama `fix/003-rendimiento-detalle` (~3,6 → ~2,2 idas y vueltas medidas contra producción). La duración y las peticiones del análisis no se midieron: Raúl decide no medir más (24 nov). Se borraron de producción las postulaciones de prueba y la de demo con la cuenta de Raúl, que queda reservada para la demo en vivo; quedan las 3 de demo con habilidades declaradas.

## Cobertura

| RF | Criterios | Tareas |
|---|---|---|
| RF-F1-01 | CA-F1-01-01 a 20 (sin 10) | 01: 04.02 · 02: 03.03 · 03: 01.02 · 04: 03.03 · 05, 06, 07, 11: 03.04 · 08, 09: 03.05 · 12, 13: 06.01, 06.02 · 14: 09.01 · 15: 04.03 · 16: 09.02 · 17: 03.02 · 18: 04.01 · 19, 20: 03.06 |
| RF-F1-02 | CA-F1-02-01 a 11 | 01.02 a 01.07, 03.03, 03.04 |
| RF-F1-03 | CA-F1-03-01 a 04 | 01.08, 01.09 |
| RF-F1-04 | CA-F1-04-01 a 06 | 01.09, 05.03 a 05.05 |
| RF-F1-06 | CA-F1-06-01 a 08, 10 | 00.01, 05.03, 07.01 a 07.03, 09.03, 09.04 |
| RF-F1-07 | CA-F1-07-03, 04 | 01.09, 05.04 |
| API | CA-API-36 a 41 | 36: 06.02 · 37: 07.03 · 38: 02.02 a 02.04 · 39: 09.04 · 40: 00.01 · 41: 00.04 |

Del frontend: CA-F1-04-02 (interfaz), CA-F1-04-07 a 10, CA-F1-06-09, CA-F1-06-11 y CA-F1-06-12.
