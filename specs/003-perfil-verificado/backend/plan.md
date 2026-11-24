# Plan backend · 003 Perfil verificado

Versión 0.2 · 23 de noviembre de 2026 · Raúl
Ruta en el repo: `specs/003-perfil-verificado/backend/plan.md`

Estado: **cerrado** (23 nov, Raúl). La spec v0.3 está aprobada e integrada en `main` (MR !35, 77dd71c). **Este plan ya es solo de GitHub**: GitLab sale del MVP (decisión del 23 nov, sección 4), lo que pide una v0.4 de la spec y un refactor previo (sección 16). C-04 está hecho (sección 3).

Fuente: `specs/003-perfil-verificado/spec.md` (v0.3, aprobada), su revisión QA (`archive/findings-r1.md`) y los cambios de la v0.4 de la sección 4. Precedencia: constitución → `docs/producto.md` y RNF → spec → este plan. Si algo del plan contradice la spec, manda la spec.

Sigue los patrones de 002 (`specs/002-postulaciones/backend/plan.md`) y cita el precedente en cada decisión.

**Rama:** `feat/003-perfil-verificado-backend`, sacada hoy de `feat/002-postulaciones-backend` (b591b8a, fase 3 de 002 hecha), porque F1 amplía su código. **Rebasada el 23 nov sobre `feat/002-postulaciones-backend` (`1c692da`)**, que ya incluye el refactor de la sección 16 y la migración `d968fa97e96f`; se rebasará sobre `main` cuando 002 se integre. La sección 12 marca qué fases esperan a 002.

## 1. Alcance

Backend de RF-F1-01, RF-F1-02, RF-F1-03, RF-F1-04, RF-F1-06 y RF-F1-07 (la vista), y la parte de F1 de RF-B-08 y RF-B-09:
- el análisis en segundo plano, con su lanzador y el barrido automático;
- la detección y los dos niveles de evidencia;
- el perfil en el seguimiento y en el panel;
- relanzar un análisis;
- la verificación de propiedad;
- la reserva de cuota;
- la migración y el seed de demo.

Fuera: la interfaz (spec §16) y la parte de interfaz de los criterios CA-F1-04-02 (la mitad "la interfaz debe mostrar"), CA-F1-04-07, CA-F1-04-08, CA-F1-04-09, CA-F1-04-10, CA-F1-06-09, CA-F1-06-11 y CA-F1-06-12.

Una migración (§7.1). Sin dependencias nuevas: `httpx` ya es de producción y la consulta GraphQL es un `POST` con `httpx`.

## 2. Decisiones de diseño (propuestas)

Lo que la spec deja al plan. Cada fila dice si es algo nuevo frente a la spec y, si lo es, si vale la pena.

| ID | Tema | Propuesta | Precedente / motivo |
|---|---|---|---|
| P-01 | Forma del `Protocol` de lectura | `GitHubReader` en `app/core/ports.py`, **aparte** del verificador de 002. Métodos finos, uno por petición: `rate_limit_remaining`, `list_repositories`, `list_pinned_repositories`, `get_languages`, `get_tree`, `get_file`, `get_bio`. La implementación real, `HttpGitHubReader`, va en `app/integrations/github.py` y usa el cliente compartido de `code_hosts.py`. Sin repartidor: hay un solo proveedor. Los errores se lanzan como `GitHubReadError(kind)`, con `kind` en `repository`, `transient`, `rate_limited`, `token_rejected` y `unexpected`. Dependencia `get_github_reader` | Precedente del `Protocol` sustituible de 002 (P-01), sin su repartidor, que solo existía por tener dos proveedores. Métodos finos para que **el servicio** aplique en un solo sitio el reintento, las clases de fallo, el presupuesto y el plazo de spec §6.3. Así el doble del `Protocol` prueba esas reglas sin `MockTransport` |
| P-02 | Datos que devuelve el lector | `dataclass(frozen=True)` en `core/ports.py`: `RepositoryInfo` (`full_name`, `url`, `default_branch`, `last_activity_at`, `is_fork`, `is_archived`, `owner`), `TreeEntry` (`path`, `is_file`, `size_bytes \| None`) y `LanguageShares` (`dict[str, float]`, en porcentaje). GitHub devuelve bytes y el cliente los pasa a porcentaje | Mismo estilo que `AccountCheck` (002). Las funciones puras reciben estos tipos y no saben nada de HTTP |
| P-03 | Dónde van las funciones puras | `app/services/skill_detection.py`: `select_repositories`, `select_files_to_read`, `detect_skills` y los analizadores de `requirements.txt`, `pyproject.toml`, `package.json` y compose. `app/services/verified_profile.py`: `evidence_level` y `build_verified_profile` (perfil del reclutador y del candidato). Ninguna recibe sesión ni lector | `candidate_visible_stage` de 002 vive en `services/` como función pura. Spec §7.5 y RNF-BE-20 |
| P-04 | Orquestación del análisis | `app/services/analysis.py`. `run_analysis(application_id, started_at, reader, session_factory)` analiza la cuenta de GitHub dentro de `asyncio.timeout(60)`. Las peticiones van de una en una: reserva → listar → fijados → por repo, lenguajes, árbol y como mucho 5 archivos. Un reintento en `transient`; saltar en `repository`; cortar en el resto. Cuenta las peticiones y los saltos para el log | Spec §6.3 y §10. `session_factory` es `get_sessionmaker()` en producción (como el seed); los tests pasan una fábrica sobre la base de test |
| P-05 | Lanzador | `AnalysisLauncher` en `app/services/analysis_launcher.py`: `asyncio.Semaphore(3)`, un `set` con las tareas vivas (si no, el recolector puede borrar una tarea en curso), `launch(application_id, mode)` y `shutdown()`. Una instancia por proceso con `get_analysis_launcher()` (`lru_cache`). `on_application_created` llama a `launch(id, mode=created)` | El patrón de instancia por proceso de `get_engine` y del límite del login. En los tests, un fixture `autouse` lo cambia por `RecordingLauncher` (`tests/fakes.py`), que solo apunta los ids, como `reset_login_rate_limiter`. Así ninguna tarea sigue viva al acabar un test |
| P-06 | Quién reclama y cuándo | **El reclamo lo hace la tarea dentro del semáforo**, con un `UPDATE … WHERE … RETURNING analysis_started_at` condicional: `mode=created` exige `pending`; `mode=sweep` exige que siga atascado (spec §6.2). Si el `UPDATE` no devuelve fila, otro lo reclamó y la tarea termina sin hacer nada. **Excepción:** el relanzamiento manual reclama en el propio endpoint, para responder `202` en `running` y que el segundo relanzamiento reciba `409`; su tarea recibe el `started_at` y, antes de leer de GitHub, comprueba que sigue siendo el suyo | **Nuevo.** Si el barrido reclamara al encontrar el análisis, un análisis reclamado pero esperando en el semáforo más de 5 minutos parecería atascado y otra instancia lo duplicaría. Reclamar solo con hueco libre cumple CA-F1-01-18 sin estado compartido. ~20 líneas. **Vale la pena** |
| P-07 | Barrido | `sweep_stuck_analyses(session, now) -> list[UUID]` en `services/analysis.py`. En una transacción, primero pasa a `failed` / `unexpected_error` los atascados con `analysis_attempts >= 3`, y después devuelve hasta 20 ids atascados con menos intentos. El `lifespan` arranca un bucle que lo ejecuta al arrancar y cada 120 s, y lanza cada id con `mode=sweep`; al apagarse, cancela el bucle y llama a `launcher.shutdown()` | Spec §6.2. El tope de 20 por pasada evita una avalancha tras un corte largo. El barrido no llama a `on_analysis_saved`: una fila atascada no tiene evidencias detectadas (un guardado `failed` las deja en `[]` y solo `completed` las guarda), y si el hook fallara siempre, llamarlo revertiría cada pasada, que es justo por lo que la fila llegó al tope. El cliente ASGI de los tests (`ASGITransport` de `httpx`) no arranca el `lifespan`, así que el bucle no interfiere; los tests del `lifespan` lo prueban con `lifespan_context`; la función se prueba directamente. Decisiones de Raúl (24 nov): (1) el `lifespan` llama antes de arrancar a `validate_analysis_settings()`, que lee todos los ajustes y deja escapar su `RuntimeError`; los getters siguen leyendo el entorno en cada uso, así que la validación es una comprobación adicional que no cambia el «al primer uso» de §10.1; (2) `AnalysisLauncher.launch` ignora un id que ya tiene una tarea viva en el proceso (esperando el semáforo o corriendo), para que el barrido no duplique tareas (excepción: `relaunch` nunca se ignora, porque el endpoint ya reclamó la fila; su tarea sobrescribe la entrada y la antigua no libera la nueva); el id se libera al terminar la tarea, sea cual sea el motivo |
| P-08 | Guardado con comprobación (fencing) | `repositories/applications.py`: `get_for_analysis_save(id)` con `with_for_update(of=Application)`. El servicio compara `analysis_status == running` y `analysis_started_at == started_at`; si coincide, `DELETE` de las `detected`, `add_all` de las nuevas y el resultado, todo en un solo `commit` | Spec §6.1. `FOR UPDATE` como en las etapas (002 §8) |
| P-09 | Código de verificación en la migración | `server_default=sa.text("regexp_replace(substr(md5(gen_random_uuid()::text), 1, 10), '^(.{4})(.{4})(.{2})$', '\\1-\\2-\\3')")`. Un solo `gen_random_uuid()` por fila: llamar a `substr` varias veces sobre `md5(gen_random_uuid())` generaría un aleatorio distinto en cada trozo. En el modelo, `server_default` y `__mapper_args__ = {"eager_defaults": True}` (el `INSERT` con asyncpg ya usa `RETURNING` y trae el valor tras el `flush`, así que la respuesta `201` lo devuelve sin otra consulta; `True` se pone para refrescar también `updated_at` tras un `UPDATE` y que leerlo en async no dé `MissingGreenlet`) | Spec §13.1 y `data-model.md` M1. El `RETURNING` evita una ida y vuelta extra (RNF-BE-10). Coste de `eager_defaults=True`: los `UPDATE` de varias `Application` en un mismo `flush` no van en lote; irrelevante con este volumen |
| P-10 | Límite de la verificación | Una segunda instancia de `LoginRateLimiter` (`app/core/rate_limit.py`) con `max_failures=5`, `window=10 min` y `block_duration=10 min`, y clave `(str(application_id), "ownership")`. Cada comprobación que va a llamar a GitHub hace `acquire_attempt` y nunca `release_attempt`, así que cuentan todas | Reutiliza el limitador de 001 (CA-B-01-07) sin cambiarlo: sus parámetros ya son configurables. No lo renombro, para no tocar 001. Fixture `autouse` para limpiarlo, como `reset_login_rate_limiter` |
| P-11 | Repos fijados | `github.list_pinned_repositories`: `POST https://api.github.com/graphql` con `user(login:) { pinnedItems(first: 6, types: REPOSITORY) { nodes { ... on Repository { nameWithOwner url isFork isArchived pushedAt owner { login } defaultBranchRef { name } } } } }`. La respuesta pasa a `RepositoryInfo`, y el filtro de "propios" lo aplica `select_repositories` (`owner == usuario`). GraphQL responde `200` aunque falle (p. ej. usuario inexistente: `data.user = null` y `errors[].type = NOT_FOUND`, comprobado el 23 nov), así que el cliente mira `errors` además del código HTTP. Cualquier error → `GitHubReadError(unexpected)`, que el servicio convierte en "seguir sin fijados" con un WARNING (spec §6.3) | Spec §7.1 y §10. Mismas cabeceras y token que `verify_user`. Depende de C-01 |
| P-12 | Bio | `get_bio` reutiliza `GET /users/{login}` y lee `bio` (`null` → `""`): 1 petición por comprobación | Spec §8.2. La misma llamada que la comprobación de 002 |
| P-13 | Peticiones a GitHub | `GET /users/{u}/repos?type=owner&sort=pushed&per_page=100`; `GET /repos/{full}/languages`; `GET /repos/{full}/git/trees/{rama}?recursive=1` (trae `size` y `truncated`); `GET /repos/{full}/contents/{ruta}?ref={rama}` con `Accept: application/vnd.github.raw+json`; `GET /rate_limit` | Como en spec §10: como mucho 1 + 10 × (1 + 1 + 5) = 71 peticiones REST, más la consulta GraphQL de los fijados. `/rate_limit` no gasta cuota. Dentro de RNF-BE-11 (150) |
| P-14 | Perfil al leer | `_with_detail_relations()` deja de filtrar `source == declared` y carga **todas** las evidencias con su habilidad. El servicio arma el perfil con `build_verified_profile`. El mismo cambio sirve al seguimiento (fase 3 de 002), al detalle, `/stage` y `/reject` | **Cambia código de 002**, a propósito: su plan §7.2 filtraba las detectadas "hasta que D4 se decida", y D4 ya está decidida (spec §11.2). Decisión aplicada el 24 nov tras medir en producción: el detalle daba p95 328 ms (> 300 ms, RNF-BE-09) aunque Postgres ejecutaba la consulta en 0,16 ms. El único `JOIN` repetía la fila completa de la postulación (~1,9 KB) y la de la vacante (~1,3 KB) en cada fila de evidencia (~80 KB con 22 filas), unas 3 idas y vueltas de red (~63 ms cada una) en vez de 1. Ahora `joinedload(Application.job_opening)` limitado con `load_only` a `id`, `title` y `status`, y `selectinload(Application.skill_evidence).joinedload(SkillEvidence.skill)`: 2 sentencias, constantes en el número de evidencias (sin N+1). Vuelve al mecanismo de spec §21 (`selectinload`), la alternativa prevista en P-14, aprobada por Raúl, aprobada por Raúl. `FOR UPDATE OF applications` no alcanza a la sentencia de evidencias |
| P-15 | Configuración | `app/services/analysis_settings.py` con una función por variable de §10.1, que lee el entorno en cada uso y lanza `RuntimeError` si el valor no es un entero en rango | Mismo patrón que `get_verify_timeout_seconds` (`integrations/code_hosts.py`). Va en `services/` porque los umbrales son del dominio, no de la integración |
| P-16 | Timeout por petición | Los métodos del lector pasan `timeout=10` a cada `client.get` / `client.post`, sobre el cliente compartido de 002 (configurado a 1,5 s para la comprobación). `get_bio` usa el de 002 | `httpx` admite el timeout por petición. Un solo cliente por proceso (P-03 de 002) |
| P-17 | Seed de demo | `--with-demo-applications`. Crea la postulación de Aniel con su usuario de GitHub leído de `SEED_DEMO_GITHUB_USERNAME`, y tres candidatos solo con habilidades declaradas (nombres y emails sintéticos en el código). Si ya existe una postulación con ese email en la vacante, la deja como está y avisa de que su enlace no se puede recuperar. Los enlaces se escriben con `print()` (no con `logging`) como `{SEED_FRONTEND_URL}/tracking#<token>`, con `SEED_FRONTEND_URL` por defecto `https://nexotech-3ii.pages.dev` | Spec §13.2. El usuario de Aniel va en una variable, no en el repo: es de una persona del equipo y así se cambia sin tocar código. Idempotente como el resto del seed (`loader.py`) |

## 3. Comprobaciones previas

La spec las deja al plan (§8.2 y §10). El 22 nov se comprobó con el lector web lo que se pudo; el 23 nov, ya con red, desde el terminal. C-02 y C-03 ya no aplican, porque GitLab sale del MVP; se quedan como registro de por qué salió.

| ID | Qué | Cómo | Si falla | Resultado (22 nov) |
|---|---|---|---|---|
| C-01 | El token *fine-grained* funciona con la API GraphQL | `! curl -s -H "Authorization: bearer $GITHUB_TOKEN" -X POST https://api.github.com/graphql -d '{"query":"{ user(login:\"<usuario>\") { pinnedItems(first:6) { totalCount } } }"}'` con el token en la variable, sin escribirlo en la línea | Sin fijados en GitHub (solo los recientes). Se anota en la spec como limitación; no hace falta otro token | **Confirmado** (23 nov, desde el terminal con el token del `.env`). `user(login:)` devuelve `pinnedItems` de un usuario ajeno con `nameWithOwner`, `owner`, `isFork`, `isArchived`, `pushedAt` y `defaultBranchRef`. Un usuario inexistente da `200` con `errors[].type = NOT_FOUND` (P-11) |
| C-02 | GitLab tiene repos fijados en su API | Buscarlo en la documentación de la API de usuarios y proyectos | GitLab usa solo los recientes (spec §10) | **Ya no aplica.** No existe, hasta donde se pudo leer: las páginas de la API de usuarios y de proyectos no mencionan proyectos fijados (la de proyectos no se leyó entera). GitLab usa solo los recientes |
| C-03 | Qué endpoint de GitLab devuelve `bio` | `curl -s "https://gitlab.com/api/v4/users?username=<usuario>"` y, si no trae `bio`, `curl -s https://gitlab.com/api/v4/users/<id>` | Si hace falta `/users/{id}`, la verificación de GitLab cuesta 2 peticiones | **Ninguno, sin token** (23 nov, desde el terminal). `users?username=` no trae `bio`; `/users/{id}` responde `403 Not authorized` sin autenticar para cualquier usuario (probados id 1 y 444), y GraphQL `user { bio }` también lo deniega. Sí son públicos `/users/{usuario}/projects`, `/users/{usuario}/status`, lenguajes, árbol y archivos. **Es el motivo de que GitLab salga del MVP** (sección 4) |
| C-04 | Las cuentas de la demo tienen sus repos fijados | Raúl y Aniel fijan los repos a enseñar | Sin esto no se puede preparar el fixture de CA-F1-02-11 (fase 1) | **Hecho** (comprobado el 23 nov por GraphQL). Raúl: `raudev-h`, 6 fijados. Aniel: `printaniel`, 1 fijado (`printaniel/restaurante-pedidos-api`, propio y no fork) |

## 4. Preguntas sobre la spec

Lo demás que la spec deja abierto está en la sección 2 (P-06 aclara §6.2 sin cambiarla).

- **Q-01 · GitLab sale del MVP (decidido el 23 nov, Raúl).** C-03 mostró que GitLab.com no deja leer la bio sin token, así que sus cuentas no se podrían verificar. Una evidencia que nunca se puede verificar va contra D1, y GitHub cubre a la gran mayoría de candidatos. Se descartaron leer el estado de GitLab y usar un `GITLAB_TOKEN`. El candidato que solo tiene GitLab se postula con sus habilidades declaradas. Volver a añadir GitLab queda para después del MVP (`rf.md` §10).

**Cambios que necesita la spec 003 (v0.4).** Se proponen aquí y se aplican en la rama del refactor (sección 16), con el MR de docs y la aprobación de Aniel. Este plan ya los da por hechos:

| # | Sección de la spec | Cambio propuesto |
|---|---|---|
| V-01 | Título, §1, §2, §10 | Solo GitHub. Desaparecen las reglas propias de GitLab: sin fijados, el límite por IP y el `429` |
| V-02 | §6.3, CA-F1-01-10 | Una sola cuenta: sin análisis en paralelo ni "resultado combinado". El plazo de 60 s es del análisis |
| V-03 | §8 | Solo la bio de GitHub. La postulación sin cuenta de GitHub no tiene código (`null`). La verificación tiene un solo resultado: `verified`, `code_not_found`, `user_not_found` → `200`; `unavailable` → `503 code_host_unavailable`. Se mantiene `409 application_has_no_accounts`: sin GitLab, "sin cuentas" equivale a "sin cuenta de GitHub" |
| V-04 | §11 (contrato) | `accounts: list` → `account: RecruiterAccount \| null` (y lo mismo en la versión del candidato). Se quita `provider` de `account`, `EvidenceItem` y `OwnershipCheck`, porque siempre valdría `github` (como H-16 de 002: sin campos que no aportan nada). Si GitLab vuelve, se añade de nuevo; el único cliente es nuestro frontend |
| V-05 | §13 | Sin `gitlab_ownership_verified_at` ni su `CHECK` |
| V-06 | Criterios | CA-F1-01-10 se elimina. CA-F1-06-02 y CA-F1-06-03 pasan a hablar de una cuenta. CA-API-38 queda solo con GitHub |

El glosario de la constitución no cambia: `OwnershipStatus` sigue con `verified` y `not_verified`.

## 5. Módulos

```text
backend/app/
  api/
    dependencies.py                 # + get_github_reader, GitHubReaderDep
    routers/
      applications.py               # + POST /applications/tracking/ownership-verification
      recruiter_applications.py     # (de 002) + POST /recruiter/applications/{id}/analysis
  core/
    ports.py                        # + GitHubReader, RepositoryInfo, TreeEntry, LanguageShares, GitHubReadError
    exceptions.py                   # + 3 excepciones (sección 9)
  integrations/
    code_hosts.py                   # (de 002) cliente compartido, sin cambios
    github.py                       # + HttpGitHubReader: listado, fijados (GraphQL), lenguajes, árbol, archivo, rate_limit, bio
  models/
    application.py                  # + 4 columnas, eager_defaults
    enums.py                        # + OwnershipStatus, OwnershipCheckResult
  schemas/
    applications.py                 # + VerifiedProfile (dos versiones), OwnershipCheck, campos nuevos
  services/
    analysis.py                     # nuevo: run_analysis, sweep_stuck_analyses, relaunch
    analysis_launcher.py            # nuevo: AnalysisLauncher
    analysis_settings.py            # nuevo: variables de §10.1
    skill_detection.py              # nuevo: funciones puras de selección y detección
    verified_profile.py             # nuevo: niveles y perfil
    ownership.py                    # nuevo: verificación de propiedad
    applications.py                 # on_application_created relleno; on_analysis_saved
  repositories/
    applications.py                 # + reclamar, guardar con FOR UPDATE, barrido; carga de todas las evidencias
  seed/
    __main__.py, loader.py          # + --with-demo-applications
    skills.json                     # alias revisados (spec §7.3)
  main.py                           # lifespan: bucle del barrido y shutdown del lanzador
backend/migrations/versions/
  2026_11_XX_XXXX-<rev>_add_verified_profile_columns.py
backend/tests/
  fakes.py                          # + FakeGitHubReader, RecordingLauncher
  data/demo_repositories.json       # copia de los datos de los repos de la demo (C-04)
  test_skill_detection.py           # funciones puras
  test_verified_profile.py          # niveles y perfil
  test_github_reader.py             # HttpGitHubReader con httpx.MockTransport
  test_analysis.py                  # orquestación, clases, reserva, fencing, barrido
  test_ownership.py                 # verificación
  test_verified_profile_api.py      # campos nuevos en seguimiento y panel, relanzar
```

| Módulo | Responsabilidad | RF / RNF |
|---|---|---|
| `skill_detection.py`, `verified_profile.py` | Reglas de §7 y §9 sin red ni base | RF-F1-02, RF-F1-03, RNF-BE-20 |
| `analysis.py` | Estados, clases de fallo, reintento, plazo, reserva, guardado con comprobación, barrido | RF-F1-01, RNF-BE-11, RNF-BE-15 |
| `analysis_launcher.py` | Tareas, semáforo, apagado | RF-F1-01 |
| `ownership.py` | Orden de §8.2, límite, resultado de la comprobación | RF-F1-06 |
| `integrations/github.py` | Una petición por método, su clasificación y el log con el código HTTP | RNF-BE-15, RNF-BE-29 |

## 6. Contrato de la API

### 6.1 Cambios en endpoints de 002

| Endpoint | Campos nuevos |
|---|---|
| `POST /v1/job-openings/{id}/applications` | `ownership_challenge_code: str \| None` |
| `GET /v1/applications/tracking` | `analysis_status`, `analysis_error`, `ownership_challenge_code`, `verified_profile: CandidateVerifiedProfile` |
| `GET /v1/recruiter/job-openings/{id}/applications` | `analysis_status` en `ApplicationSummary` |
| `GET /v1/recruiter/applications/{id}`, `/stage`, `/reject` | `analysis_status`, `analysis_error`, `analysis_finished_at`, `verified_profile: RecruiterVerifiedProfile` en `ApplicationDetail` |

### 6.2 Endpoints nuevos

| Método y ruta | Respuesta | Errores |
|---|---|---|
| `POST /v1/applications/tracking/ownership-verification` (cabecera `X-Tracking-Token`) | `200 OwnershipVerification` (el seguimiento + `ownership_check`) | `404 application_not_found`, `409 application_has_no_accounts`, `429 too_many_ownership_checks`, `503 code_host_unavailable` |
| `POST /v1/recruiter/applications/{id}/analysis` | `202 ApplicationDetail` | `401`, `404 application_not_found`, `409 analysis_not_relaunchable` |

### 6.3 Esquemas

| Esquema | Campos |
|---|---|
| `ProfileSkill` | `slug`, `name`, `category` |
| `EvidenceItem` | `repository_full_name`, `repository_url`, `file_path`, `evidence_url` |
| `RecruiterDetectedSkill` | `skill: ProfileSkill`, `evidence_level`, `verified_evidence_level: EvidenceLevel \| None`, `repository_count`, `last_activity_at`, `evidence: list[EvidenceItem]` (máx. 5) |
| `CandidateDetectedSkill` | Lo mismo sin `evidence` |
| `RecruiterAccount` / `CandidateAccount` | `ownership_status` y, solo el del reclutador, `username` y `ownership_verified_at` |
| `RecruiterVerifiedProfile` / `CandidateVerifiedProfile` | `account` (`null` sin cuenta de GitHub), `detected_skills`, `declared_only_skills: list[ProfileSkill]` |
| `OwnershipCheck` | `result: OwnershipCheckResult` |

Forma según V-04 (sección 4). `EvidenceLevel` y `OwnershipStatus` se publican como enums en OpenAPI. Dos esquemas en vez de uno con campos opcionales: así el contrato del candidato no tiene campos que nunca llegan (H-16 de 002).

## 7. Persistencia y consultas

### 7.1 Migración

`add verified profile columns`, sobre `applications`:
- `ownership_challenge_code` varchar(16) `NOT NULL` con el valor por defecto de P-09. Postgres lo evalúa fila a fila al añadir la columna.
- `github_ownership_verified_at` timestamptz `NULL`, con `ck_applications_github_ownership_requires_username` (`github_ownership_verified_at IS NULL OR github_username IS NOT NULL`).
- `analysis_attempts` integer `NOT NULL DEFAULT 0`.
- Sin tabla nueva, así que no hace falta RLS (`data-model.md` §4). `downgrade` borra las tres columnas y el `CHECK`.
- Cumple la regla de `data-model.md` §5: el código de 002 inserta sin conocer las columnas y la base las rellena. CA-API-40 lo prueba con un `INSERT` en SQL que no las nombra.

### 7.2 Consultas (`repositories/applications.py`)

| Función | Consulta |
|---|---|
| `claim_for_analysis(id, mode, now)` | `UPDATE … SET status=running, started_at=:now, finished_at=NULL, error=NULL, attempts=attempts+1 WHERE id=:id AND <condición del modo> RETURNING analysis_started_at` (`:now` es el `now` del llamador, no `now()` de la base) |
| `claim_for_relaunch(id)` | `get(for_update=True)`; `failed` → `attempts=0` y lo mismo que arriba; si no, el servicio lanza `409` |
| `get_for_analysis_save(id)` | `SELECT … FOR UPDATE` solo de `applications` (sin relaciones) |
| `replace_detected_evidence(id, rows)` | `DELETE … WHERE application_id=:id AND source='detected'` + `add_all` |
| `fail_exhausted_stuck(now)` | `UPDATE … SET status=failed, error=unexpected_error, finished_at=now() WHERE <atascado> AND attempts >= 3` |
| `list_stuck_ids(now, limit=20)` | `SELECT id … WHERE <atascado> AND attempts < 3 ORDER BY created_at LIMIT 20` |
| `verify_ownership(id, now)` | `UPDATE … SET github_ownership_verified_at = now() WHERE id=:id AND github_ownership_verified_at IS NULL` (vale la primera, spec §8.2) |

`<atascado>` = `(status = 'running' AND started_at < now - 5 min) OR (status = 'pending' AND created_at < now - 5 min)`. Sin índice nuevo: con unas 200 postulaciones, la consulta cada 2 minutos recorre la tabla en milisegundos.

### 7.3 Análisis de una cuenta (`analysis.py`)

1. `rate_limit_remaining` → por debajo de la reserva, `rate_limited`.
2. `list_repositories` (primera página) y `list_pinned_repositories` (si falla, sin fijados y WARNING).
3. `select_repositories(listado, fijados, usuario, máximo)` → como mucho 10.
4. Por repo: `get_languages`, `get_tree`, `select_files_to_read(árbol)` → como mucho 5; `get_file` de cada uno (se descarta si pasa de 100 KB). 100 KB = 102400 bytes y los nombres se comparan sin distinguir mayúsculas (T-BE-01.03).
5. Cada llamada pasa por `_call_with_retry`: `transient` → un reintento → `network_error`. `repository` salta el repo o el archivo. `rate_limited`, `token_rejected` y `unexpected` cortan la cuenta.
6. Usuario `404` al listar → la cuenta cuenta como sin repos (spec §6.3, H-10).
7. `detect_skills` con lo leído y el catálogo (cargado una vez por análisis).

El resultado y el guardado siguen spec §6.3 y P-08. Si el guardado no se descarta, `save_analysis_result` llama a `on_analysis_saved(session, application_id)` dentro de la transacción, antes del `commit`, con `completed` y con `failed` (spec v0.6). Si lanza, la sesión revierte todo; `run_analysis` lo captura, registra un ERROR solo con el id y escribe el INFO final con `saved=False`, sin relanzar la excepción. El análisis sigue `running` y lo recoge el barrido.

### 7.4 Catálogo (alias de detección)

Los alias de `seed/skills.json` siguen las tres formas de spec §7.3 (T-BE-00.06). Añadidos:

- Exigidos por la spec: `csharp` `*.csproj` (sustituye a `.csproj`); `github-actions` `.github/workflows/` (sustituye a `.github/workflows`); `docker` `docker-compose.yml`, `docker-compose.yaml`, `compose.yml`; `mongodb` `mongo`; `gcp` `google-cloud-storage`.
- Nombres comunes: `python` `requirements.txt`, `pyproject.toml`; `csharp` `*.sln`; `java` `build.gradle.kts`; `angular` `angular.json`; `nextjs` `next.config.js`, `next.config.mjs`; `kubernetes` `k8s/`, `chart.yaml`; `pytest` `pytest.ini`; `sqlalchemy` `flask-sqlalchemy`; `postgresql` `psycopg2-binary`, `psycopg-binary` (revisión de T-BE-01.07: el repo de la demo de Aniel usa `psycopg2-binary`); `mysql` `mysqlclient`, `mysql-connector-python`; `mongodb` `motor`; `sqlite` `aiosqlite`, `better-sqlite3`; `aws` `botocore`; `gcp` `@google-cloud/storage`; `azure` `azure-storage-blob`, `@azure/storage-blob`, `azure-identity`.
- Quitado: `azure` `@azure`, un ámbito de npm sin paquete que no tiene ninguna de las tres formas y, con la comparación exacta, nunca coincidía.

No detectables, aparecen como "sin evidencia": `git` (no deja rastro legible) y `spring-boot` (solo aparece en `pom.xml` o `build.gradle`, cuyo contenido no se lee).

### 7.5 Analizadores de archivos

Decisiones de T-BE-01.04: líneas URL/VCS de requirements sin trato especial; `python` de Poetry se devuelve; cuentan también `[tool.poetry.group.<g>.dependencies]`; solo cuentan líneas que empiezan por `image:` (no `- image:` ni comentadas) y se quita el comentario final ` #…`; claves de package.json con recorte y minúsculas; en listas de dependencias se ignoran los no-cadena y los nombres vacíos (un tipo de sección inesperado da `None`); un BOM inicial se quita.

Decisiones de T-BE-01.05 y 01.06: cuentan los archivos de la raíz, de primer nivel y los de `.github/workflows/` (profundidad como máximo 1, o 2 bajo esa carpeta); `files` no se vuelve a comprobar en profundidad ni en tamaño (eso ya lo hizo `select_files_to_read`); el repo se salta entero si su `full_name` o su URL no caben en la columna; la salida se ordena por `skill_slug`, `repository_full_name` y `file_path`, con `None` primero; el árbol se filtra una vez por repo antes del bucle de alias, por rendimiento (árboles de 100.000 entradas).

Decisiones de T-BE-01.08 y 01.09: "últimos M meses" son meses de calendario (corte = `now` en UTC menos M meses, mismo día y hora; si el día no existe, el último del mes; inclusivo; `now` naive da `ValueError`); las "como mucho 5 pruebas" son 5 filas de evidencia (no 5 repos), ordenadas por `last_activity_at` desc, `repository_full_name` y `file_path` con `None` primero; se agrupa por `slug`; una actividad futura cuenta como reciente; una evidencia detectada sin `last_activity_at` no cuenta como reciente y va al final del orden; las categorías siguen el orden de declaración de `SkillCategory` y el nombre se compara sin distinguir mayúsculas (desempate por `slug`).

## 8. Seguridad y privacidad

| Qué | Cómo | Requisito |
|---|---|---|
| Logs | El cliente registra el código HTTP y la clase; el análisis, el id de la postulación, la duración, las peticiones y los saltos. Nunca el usuario, los repos, las rutas, las URL, la bio ni el código. `httpx` ya está en WARNING (P-04 de 002) | RNF-BE-29, spec §14 |
| Token de GitHub | Solo en las peticiones a GitHub, también en GraphQL. El cliente compartido no lleva cabeceras por defecto (002) | spec §10 |
| Rutas en las URL | `quote(…, safe="")` para el usuario y las rutas. Las URL de evidencia se codifican por segmentos (spec §7.4) | CA-F1-02-09 |
| Contenido no confiable | Solo `json` y `tomllib`, con el tamaño ya limitado a 100 KB, y `RecursionError` y `ValueError` (enteros enormes, UTF-8) capturados como "no se puede interpretar". Nunca se ejecuta | spec §7.2 |
| Seguimiento | La versión del candidato no tiene campos de repos ni de usuario (§6.3) | H-16 de 002 |
| Caché | El middleware `no-store` de `/v1` (fase 3 de 002) ya cubre las dos rutas nuevas | RNF-BE-05 |

## 9. Excepciones nuevas

```text
├── AnalysisNotRelaunchableException      409 analysis_not_relaunchable
├── ApplicationHasNoAccountsException     409 application_has_no_accounts
└── TooManyOwnershipChecksException       429 too_many_ownership_checks
```

`CodeHostError` no es una `AppException`: es un error interno del lector, que el servicio convierte en motivo de fallo y nunca llega al cliente.

## 10. Estrategia de tests

- **Base propia para esta rama:** las dos ramas no pueden usar la misma base de test, porque cada ejecución recrea el esquema. En el worktree de 003, `TEST_DATABASE_URL` apunta a `nexotech_003_test` (con el problema de loopback, por `172.18.0.1:5433`). El test-writer y el implementer de esta rama no se ejecutan a la vez que los de 002.
- **Funciones puras** sin base ni red: selección, detección (una tabla de casos por regla de §7.2 y §7.3), niveles, perfil. CA-F1-02-11 con `tests/data/demo_repositories.json` (C-04).
- **Clientes** con `httpx.MockTransport`: una fila por clase de fallo y por endpoint, más GraphQL (CA-API-38), con `caplog` para que no aparezcan usuario, repos ni URL.
- **Análisis** con `FakeGitHubReader` (respuestas y errores configurables por petición, registra las llamadas) contra la base de test: estados, clases, reintento, reserva, plazo (doble lento y plazo de prueba pequeño, como CA-API-35) y fencing (reclamar dos veces y guardar el primero).
- **Lanzador:** semáforo con 4 tareas que esperan un `asyncio.Event` (CA-F1-01-18); `shutdown` cancela.
- **API** con el fixture `client` y `RecordingLauncher`: el `201` pide el análisis (CA-F1-01-01), relanzar, verificación y campos nuevos.
- **Concurrencia real** (CA-F1-01-14, CA-F1-01-16, CA-F1-06-08) con `committed_client` de la fase 6 de 002 (P-11 de 002).
- **Migración** (CA-API-40) con un test que aplica `upgrade` sobre filas creadas antes, como el test de modelos frente a migraciones de 002 (T-BE-07.04).
- `assert len(operations) == …` del test parametrizado de `401` sube en 1 (la ruta nueva del reclutador).

## 11. Contrato con el frontend

- Las dos rutas nuevas se añaden a la lista de rutas de `frontend/src/lib/api/contract.test.ts` **en el mismo commit** que la tarea que las publica, junto con `frontend/openapi/openapi.json` regenerado y `npm run generate:api` (precedente de 002; si no, falla `frontend-contract`).
- Conviene publicar `/openapi.json` en cuanto estén los esquemas de la fase 5, para que el frontend genere tipos.

## 12. Orden de implementación

Cada fase deja la suite en verde. Las tareas irán en `specs/003-perfil-verificado/backend/tasks.md`.

| Fase | Contenido | Depende de | ¿Espera a 002? |
|---|---|---|---|
| 0 | Preparación: migración y modelo (P-09), enums, excepciones, `analysis_settings.py`, `.env.example`, alias de `skills.json` | — | No |
| 1 | Funciones puras: selección, detección, niveles y perfil | 0 | No |
| 2 | Lectura: `GitHubReader`, `HttpGitHubReader` (REST, GraphQL, `rate_limit`, bio), `FakeGitHubReader`, tests con `MockTransport` | 0 | No |
| 3 | Análisis: orquestación, clases, reintento, reserva, plazo, guardado con fencing, log | 1, 2 | No |
| 4 | Lanzador y barrido: `AnalysisLauncher`, `on_application_created`, bucle en `lifespan` | 3 | No |
| 5 | Perfil en las respuestas: P-14, seguimiento, y listado, detalle, `/stage` y `/reject` | 1 | **Sí**, solo `/stage` y `/reject` (fase 5 de 002). El seguimiento, el listado y el detalle ya existen (fases 3 y 4 de 002, 23 nov) |
| 6 | Relanzar: `POST …/analysis` | 4, 5 | No: el router del reclutador ya existe (fase 4 de 002) |
| 7 | Verificación de propiedad: `ownership.py`, endpoint, límite | 2 | No: el seguimiento (fase 3 de 002) ya existe |
| 8 | Seed de demo | 4 | No |
| 9 | Concurrencia y logs (CA-F1-01-14, CA-F1-01-16, CA-F1-06-08, CA-API-39) | 6, 7 | **Sí**: `committed_client` de la fase 6 de 002 |
| 10 | Cierre: `/openapi.json` y aviso al frontend, medición en producción (spec §21), `/security-review`, filas de `rf.md` §10 | Todo | **Sí**: 002 integrada en `main` |

**Antes de la fase 0**, el refactor de la sección 16 tiene que estar hecho y esta rama rebasada sobre él.

**Antes de que 002 termine** se pueden hacer las fases 0 a 4 y 6 a 8, y la parte de la fase 5 que no toca `/stage` ni `/reject`. Las fases 9 y 10 esperan a las fases 6 y 7 de 002.

## 13. Cobertura de la spec

| RF | Criterios del backend | Fases |
|---|---|---|
| RF-F1-01 | CA-F1-01-01 a 20 | 3, 4, 6, 9 |
| RF-F1-02 | CA-F1-02-01 a 11 | 0, 1, 3 |
| RF-F1-03 | CA-F1-03-01 a 04 | 1 |
| RF-F1-04 | CA-F1-04-01 a 06 (02, parte API) | 5 |
| RF-F1-06 | CA-F1-06-01 a 08 y 10 | 0, 7, 9 |
| RF-F1-07 | CA-F1-07-03 y 04 | 1, 5 |
| API | CA-API-36 a 42 | 0, 2, 6, 7, 9 |

Frontend: CA-F1-04-02 (interfaz), CA-F1-04-07 a 10, CA-F1-06-09, CA-F1-06-11 y CA-F1-06-12.

## 14. Riesgos

1. ~~**C-01: GraphQL con el token *fine-grained*.**~~ Resuelto el 23 nov: funciona. Queda vigilar que el token no caduque antes de la demo: `docs/checklist-entrega.md` comprueba que está configurado y con cuota, pero no su fecha de caducidad.
2. **FastAPI Cloud y las tareas en segundo plano.** No sé si la plataforma frena la CPU de una instancia después de responder, ni cada cuánto la pausa. El barrido recupera lo que se corte, pero un análisis podría tardar más de lo esperado. Se mide en la fase 10.
3. **Rebase sobre 002 y sobre el refactor.** El refactor toca casi los mismos archivos que esta rama. Por eso se hace antes de empezar, y no a la vez. Archivos compartidos: `services/applications.py`, `repositories/applications.py`, `schemas/applications.py`, `tests/fakes.py`, `tests/conftest.py`, `main.py` y el contrato. Mitigación: rebasar en cuanto 002 cierre cada fase, no solo al final.
4. **Pool de conexiones.** Cada análisis abre la sesión dos veces (reclamar y guardar), y el barrido una cada 2 minutos por instancia. Con 3 análisis por proceso no se acerca al límite del *session pooler*.
5. **Peticiones de GitHub más lentas de lo supuesto.** Los 21 s por análisis suponen 300 ms por petición. Si en producción se acerca a 60 s, se bajan los archivos por repo antes que los repos.

## 15. Al cerrar la rama

- Borrar de `specs/000-mvp/rf.md` §10 las filas que esta rama cierre y añadir lo que se aplace (regla de `docs/AGENTS.md`), en un commit `docs:` aparte dentro del MR del código.
- Añadir la migración nueva a la tabla de `data-model.md` §5.

## 16. Refactor previo: quitar GitLab

Va en su propia rama y su propio plan. Aquí solo queda lo que este plan necesita de él, y el alcance medido el 23 nov.

**Lo que este plan da por hecho:**
- Ya no existen `integrations/gitlab.py`, el repartidor por proveedor de `code_hosts.py`, `gitlab_username` en los esquemas, el modelo y el servicio, ni el valor `gitlab` del enum `Provider`.
- La spec 003 v0.4 (sección 4) está aprobada.

**Alcance medido** (el código de la rama de 002 que menciona GitLab):
- **Backend:** unos 10 archivos de `app/`, incluido `gitlab.py`, que se borra, y unos 12 de tests, entre ellos `test_gitlab.py`, que se borra, y `test_applications_service.py`, con 46 menciones. La habilidad `gitlab-ci` de `skills.json` **se queda**, porque es una habilidad y no un proveedor.
- **Base de datos:** la columna `gitlab_username`, los dos `CHECK` que la nombran (`not_applicable` y consentimiento) y el valor `gitlab` del `CHECK` de `skill_evidence.provider`. Por la regla de `data-model.md` §5, borrar la columna en el mismo despliegue que deja de usarla rompe la versión anterior mientras convive con la nueva. El plan del refactor decide (acordado el 23 nov) si se hace en dos pasos o si basta uno, porque `main` aún no tiene los endpoints de 002.
- **Frontend:** solo regenerar `types.gen.ts`. El formulario de postulación todavía no existe.
- **Docs:** spec 002, spec 003 (v0.4), `rf.md`, `data-model.md`, `rnf-backend.md` (RNF-BE-10, 15 y 31), `producto.md`, `README.md`, `docs/AGENTS.md` y una entrada en `decisions.md`. La constitución nombra GitLab en dos frases de ejemplo (secciones de datos y de tests). Cambiarlas es opcional y pediría la aprobación de Aniel.

**Orden acordado** (23 nov, Raúl):
1. Un MR de docs con las specs 002 y 003 y los documentos compartidos, que Aniel aprueba (constitución I).
2. El refactor de código, en una rama sacada de `feat/002-postulaciones-backend` que vuelve a ella, para que 002 siga ya sin GitLab y no rehaga tests de GitLab en sus fases 5 a 7.
3. Rebasar esta rama sobre el resultado.

