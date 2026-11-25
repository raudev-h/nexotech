# Plan backend · 004 Matching explicable

Versión 0.1 · 24 de noviembre de 2026 · Raúl
Ruta en el repo: `specs/004-matching/backend/plan.md`

Estado: **borrador**. La spec v0.3 está en revisión en el MR de docs !41; este plan se escribe en paralelo y se ajusta si la aprobación cambia algo. El código no empieza hasta que !41 esté aprobado.

Fuente: `specs/004-matching/spec.md` (v0.3) y su revisión QA (`archive/findings-r1.md`). Precedencia: constitución → `docs/producto.md` y RNF → spec → este plan. Si algo del plan contradice la spec, manda la spec.

Sigue los patrones de 002 (`specs/002-postulaciones/backend/plan.md`) y de 003 (`specs/003-perfil-verificado/backend/plan.md`, en la rama de !36) y cita el precedente en cada decisión.

**Rama:** `feat/004-matching-backend`, sacada de `docs/004-spec-matching` (`4d9a462`) para tener la spec v0.3. El código usa lo que la 003 añade (`evidence_level`, `analysis_settings.py`, `save_analysis_result`, la carga de todas las evidencias), así que, antes de la fase 0, la rama se rebasa sobre `main` con la 003 integrada o, si se quiere adelantar, sobre `feat/003-perfil-verificado-backend` (sección 12).

## 1. Alcance

Backend de RF-F3-01, RF-F3-02, RF-F3-03 y RF-F3-04, y la parte de F3 de RF-B-09:
- `calculate_fit`, función pura: puntuación, cobertura y explicación por requisito;
- `recompute_fit` y su llamada al crear la postulación y al guardar un análisis (`on_analysis_saved` de la 003);
- el comando de recálculo;
- `fit_score` y `covers_all_required_skills` en el listado, con `sort` y `only_covering_required_skills`;
- `fit` en el detalle (y en `/stage`, `/reject` y `/analysis`, que devuelven el detalle).

Fuera: la interfaz (spec §10) y la parte de interfaz de CA-F3-02-04, CA-F3-02-07 a 11 y CA-F3-03-04 a 07.

Una migración (el índice de §7.1). Sin dependencias nuevas ni variables de entorno nuevas (spec §6).

## 2. Decisiones de diseño (propuestas)

Lo que la spec deja al plan. Cada fila dice si es algo nuevo frente a la spec y, si lo es, si vale la pena.

| ID | Tema | Propuesta | Precedente / motivo |
|---|---|---|---|
| P-01 | Dónde van las funciones | `app/services/fit.py`: `calculate_fit`, `FitResult` y `RequirementFit` (`dataclass(frozen=True)`), puras. `app/services/fit_scores.py`: `recompute_fit` y `recompute_job_opening`, con sesión | 003 separa las puras (`verified_profile.py`, `skill_detection.py`) de la orquestación con sesión (`analysis.py`). Spec §1 y RNF-BE-20 |
| P-02 | Entrada de `calculate_fit` | `requirements: Sequence[FitRequirementInput]` (`skill: ProfileSkill`, `requirement_type`) y `evidence: Sequence[ProfileEvidence]`, los tipos de `verified_profile.py`. `thresholds` es un `EvidenceThresholds(min_repositories, recent_months)` pequeño en `fit.py`, que se construye con los getters de `analysis_settings.py` | `evidence_level` de la 003 ya recibe `ProfileEvidence`; reutilizar el tipo evita convertir dos veces. La spec v0.3 quitó la dataclass de umbrales de `app/core/evidence.py`; esta es solo un contenedor de los dos valores de la 003, sin validar ni leer el entorno |
| P-03 | Agrupar por habilidad | `calculate_fit` agrupa `evidence` por `skill.slug`; si un requisito tiene filas `detected`, llama a `evidence_level` solo con ellas (la de la 003 devuelve `weak` con la lista vacía, spec §6); si no, mira si hay una `declared` | Spec §7.1. Las de habilidades que la vacante no pide se descartan al agrupar (CA-F3-01-04) |
| P-04 | Recuentos y orden | `repository_count` con la misma clave que la 003 (`repository_full_name` en minúsculas). Para no duplicar la regla, `verified_profile.py` expone `repository_key()` (hoy `_repository_key`). Orden de evidencias de spec §7.1 con una clave de tupla, como `_link_sort_key` de la 003. `ProfileEvidence` no tiene `id`, así que el último desempate es `repository_url` y después `evidence_url` en lugar del `id` de spec §7.1: dentro de un requisito, `repository_url` con `file_path` es único (índice único), así que el orden es total y no cambia nada visible (24 nov) | **Cambia una línea de la 003** (renombrar a público). Si se copiara la regla, un cambio en la 003 desalinearía el recuento y el nivel. **Vale la pena** |
| P-05 | `Decimal` | `score = (Σ peso × valor / max(Σ peso, 1) × 100).quantize(Decimal("0.01"), ROUND_HALF_UP)` con valores `Decimal("1")`, `Decimal("0.5")`, `Decimal("0.25")` y `0` | Spec §7.1. La columna es `Numeric(5, 2)` |
| P-06 | `recompute_fit(session, application_id, *, now)` | Lee la postulación con `session.get` (en los dos llamadores ya está en la sesión, así que no consulta la base), carga sus entradas con una consulta por tabla (P-07), llama a `calculate_fit` con `reference_time = now` y asigna `fit_score`, `covers_all_required_skills` y `fit_computed_at = now`. Sin `commit` ni `flush` propio: se escribe en el commit del llamador | Spec §7.2. Mismo contrato que los repositorios de 002: el servicio que abre la transacción hace el commit |
| P-07 | Consultas de `recompute_fit` | `repositories/applications.py`: `get_job_opening_fit_inputs(session, job_opening_id, [application_id])` (la misma que el comando, P-10) hace dos `SELECT`: los requisitos de la vacante con su habilidad (`joinedload`) y las evidencias de la postulación con su habilidad (`joinedload`). Dos idas y vueltas (~126 ms en producción) | El autoflush de la sesión hace que la segunda consulta vea las evidencias recién insertadas, tanto al crear como al guardar el análisis |
| P-08 | `now` en cada llamador | **Al crear:** `application.created_at`, que ya está tras el `flush` (`RETURNING`) y es el `now()` de Postgres de esa transacción. **Al guardar el análisis:** el mismo `now` que la 003 escribe en `analysis_finished_at`, así que `fit_computed_at == analysis_finished_at`. **En el comando:** un `SELECT now()` por transacción | Spec §7.2 (M-24) pide `CURRENT_TIMESTAMP` para que `fit_computed_at` no quede antes ni después de `analysis_finished_at`. Al guardar el análisis, la 003 usa la hora de la aplicación, así que usar ese mismo valor cumple mejor el objetivo de M-24 que leer la de la base. Q-01, decidido |
| P-09 | `on_analysis_saved` | En `services/applications.py` (donde están los otros puntos de extensión): `application = await session.get(Application, application_id)` y `await fit_scores.recompute_fit(session, application_id, now=application.analysis_finished_at)`. `save_analysis_result` lo llama tras `replace_detected_evidence` y antes del `commit`, con `completed` y con `failed`. Si lanza, la excepción sube, la sesión hace `rollback` y `run_analysis` lo registra (la postulación sigue `running` y la recoge el barrido) | Spec 003 §4 y §6.1 (v0.6). La 003 ya llama a `on_analysis_saved` dentro de la transacción (su T-BE-03.07); la 004 solo lo rellena, sección 12 |
| P-10 | Comando | `app/scripts/recompute_fit_scores.py`, con el patrón de `create_recruiter.py` (`get_sessionmaker`, `dispose_engine`, `asyncio.run`). Una transacción por vacante: `SELECT now()` y `recompute_job_opening`, que bloquea las postulaciones de la vacante (`SELECT … FOR UPDATE`, por `id`, devolviendo las filas), carga **una vez** los requisitos y las evidencias de **todas** sus postulaciones (dos consultas) y calcula cada una en memoria. Un fallo hace `rollback` de esa vacante, se registra su id y sigue | **Nuevo frente a la spec** (la spec solo pide una transacción por vacante). Recalcular postulación a postulación son 2 idas y vueltas por postulación: con 200 postulaciones y la conexión desde Cuba (~200 ms), más de un minuto; por vacante son 3 lecturas más un `UPDATE` por postulación (SQLAlchemy no agrupa los `UPDATE` con `RETURNING` en asyncpg, por `eager_defaults` y `onupdate`), es decir, la mitad de idas y vueltas, con los bloqueos de la vacante retenidos mientras tanto. Para los volúmenes del MVP basta; un `UPDATE` masivo quedaría para medirlo si hiciera falta. Unas 15 líneas más. **Vale la pena**. El `FOR UPDATE` evita que un análisis guardado a la vez quede pisado por una caché calculada con las evidencias anteriores |
| P-11 | Listado | `list_for_job_opening` recibe `sort: ApplicationSort` y `only_covering: bool`. `best_fit`: `order_by(fit_score.desc().nulls_last(), created_at.desc(), id.desc())`; `newest`: el orden actual. El filtro añade `covers_all_required_skills.is_(True)`. Sigue siendo una ida y vuelta (`COUNT(*) OVER ()`) | Spec §8.1. T-BE-07.03 de 002 dejó el listado en una consulta; no se añade ninguna |
| P-12 | Booleanos estrictos | `only_covering_required_skills: Literal["true", "false"] = "false"` en el router, convertido a `bool` antes del servicio. `sort: ApplicationSort = ApplicationSort.NEWEST` | Spec §8.1 (CA-API-49): FastAPI acepta `1`, `yes` y `on` para `bool`. Con `Literal`, el manejador global de 001 ya devuelve `422 validation_error` con `fields.<parámetro>` |
| P-13 | `fit_score` como número | En `ApplicationSummary` y en `fit.score`, el tipo del esquema es `float` y `from_model` convierte el `Decimal`. OpenAPI lo publica como `number` | Spec §8.1 (CA-API-43). Pydantic v2 serializa `Decimal` como cadena |
| P-14 | Detalle | `ApplicationDetail.fit: FitDetail \| None`. El servicio lo arma con `calculate_fit(..., reference_time=fit_computed_at)` desde la postulación ya cargada. Para eso, la carga del detalle añade los requisitos de la vacante: `joinedload(Application.job_opening).selectinload(JobOpening.requirements).joinedload(JobOpeningRequirement.skill)`, una consulta más. Las evidencias con su habilidad ya llegan con P-14 de la 003 (carga de todas las evidencias) | Spec §8.2. La consulta extra cuesta ~63 ms: el detalle (264 ms en producción tras 002) se acerca a los 300 ms de CA-F3-02-12. Ver riesgo 1 |
| P-15 | Esquemas del `fit` | `FitDetail` (`score`, `covers_all_required_skills`, `computed_at`, `required: FitCount`, `preferred: FitCount`, `requirements: list[FitRequirement]`); `FitCount` (`covered`, `total`); `FitRequirement` (`skill: ProfileSkill`, `requirement_type`, `status: MatchExplanation`, `repository_count`, `latest_activity_at`, `evidence_count`, `evidence: list[EvidenceItem]`, máx. 5). `ProfileSkill` y `EvidenceItem` son los de la 003 | Reutilizar los esquemas de la 003. `EvidenceItem` trae además `repository_url`, que el JSON de spec §8.2 no muestra. Q-02, decidido |
| P-16 | `/stage`, `/reject` y `/analysis` | Devuelven `ApplicationDetail`, así que también llevan `fit`. Usan la misma carga que el detalle (`get`, con `for_update=True` en `/stage` y `/reject`), sin cambios aparte. `/analysis` (relanzar, 003) se añadió al implementar la fase 4 | Spec §8.2 no los nombra, pero cambiar el modelo de respuesta en unos endpoints y no en otros rompería el contrato. Mismo criterio que P-14 de la 003 |
| P-17 | Enums | `ApplicationSort` (`newest`, `best_fit`) y `MatchExplanation` (`met`, `partial`, `declared`, `no_evidence`) en `models/enums.py`. `EvidenceLevel` ya existe (003) | Spec §5 y §15 (M-32) |

## 3. Comprobaciones previas

| ID | Qué | Cómo | Si falla |
|---|---|---|---|
| C-01 | Estado de la 003 al empezar el código | `git log` de `main` o de `feat/003-perfil-verificado-backend`: hechas T-BE-03.06 y la fase 5 (carga de todas las evidencias, esquemas `ProfileSkill` y `EvidenceItem`) | Sin la fase 5 de la 003, el detalle de la 004 no tiene las evidencias detectadas cargadas; la fase 4 de este plan espera |
| C-02 | Valor de `fit_score` de las postulaciones de producción | `SELECT count(*) FILTER (WHERE fit_score IS NULL) FROM applications` | Solo informa de cuántas rellena el comando tras desplegar |

## 4. Preguntas sobre la spec

Ninguna cambia la spec; las dos son interpretaciones, ya confirmadas.

- **Q-01 · `now` al guardar el análisis (P-08).** Spec §7.2 dice que `now` es el `CURRENT_TIMESTAMP` de Postgres. Al guardar el análisis, la 003 escribe `analysis_finished_at` con la hora de la aplicación. Propuesta: usar ese mismo valor como `fit_computed_at`. Así los dos son idénticos, que es lo que M-24 busca, y no hace falta otra consulta. Al crear sí es el `now()` de Postgres (`created_at`). **Decidido (24 nov, Raúl):** se usa la hora que ya usa la 003.
- **Q-02 · `repository_url` en las evidencias del `fit` (P-15).** Reutilizar `EvidenceItem` de la 003 añade `repository_url` a cada evidencia, un campo que el ejemplo de spec §8.2 no tiene. Es aditivo y el frontend ya lo conocerá por el perfil. Propuesta: reutilizarlo y no crear un esquema casi igual. **Decidido (24 nov, Raúl):** se reutiliza `EvidenceItem`.

## 5. Módulos

```text
backend/app/
  api/routers/
    recruiter_applications.py     # listado: sort y only_covering_required_skills
  models/
    enums.py                      # + ApplicationSort, MatchExplanation
  schemas/
    applications.py               # ApplicationSummary + fit_score, covers_all_required_skills; ApplicationDetail + fit; FitDetail, FitCount, FitRequirement
  services/
    fit.py                        # nuevo, puro: calculate_fit, FitResult, RequirementFit, EvidenceThresholds
    fit_scores.py                 # nuevo: recompute_fit, recompute_job_opening, thresholds()
    applications.py               # create llama a recompute_fit; on_analysis_saved; fit en el detalle; listado con sort y filtro
    analysis.py                   # (003) save_analysis_result llama a on_analysis_saved antes del commit
    verified_profile.py           # (003) _repository_key → repository_key
  repositories/
    applications.py               # get_fit_inputs; listado con sort y filtro; requisitos en la carga del detalle; consultas del comando
  scripts/
    recompute_fit_scores.py       # nuevo
backend/migrations/versions/
  2026_11_XX_XXXX-<rev>_add_fit_filter_index.py
backend/tests/
  test_fit.py                     # calculate_fit: casos A–D, vacío, orden, umbrales
  test_fit_scores.py              # recompute_fit, crear, guardar el análisis, rollback
  test_recompute_fit_scores.py    # comando
  test_recruiter_applications_fit.py  # listado y detalle por la API
```

| Módulo | Responsabilidad | RF / RNF |
|---|---|---|
| `fit.py` | Reglas de spec §7.1 sin red ni base | RF-F3-01, RF-F3-02, RNF-BE-12, RNF-BE-20 |
| `fit_scores.py` | La caché y sus llamadores | RF-F3-01, RF-F3-04 |
| `recompute_fit_scores.py` | Rellenar y refrescar la caché | RF-F3-01 (§7.4) |
| `repositories/applications.py` | Orden, filtro y cargas sin N+1 | RF-F3-03, RNF-BE-09 |

## 6. Contrato de la API

### 6.1 Cambios en endpoints

| Endpoint | Cambio |
|---|---|
| `GET /v1/recruiter/job-openings/{id}/applications` | Parámetros `sort` y `only_covering_required_skills`; campos `fit_score: float \| None` y `covers_all_required_skills: bool \| None` en `ApplicationSummary` |
| `GET /v1/recruiter/applications/{id}`, `/stage`, `/reject`, `/analysis` | `fit: FitDetail \| None` en `ApplicationDetail` |
| `GET /v1/applications/tracking` | Nada (CA-API-45) |

Sin rutas nuevas, así que `contract.test.ts` no cambia; sí se regeneran `openapi.json` y `types.gen.ts` (tareas de contrato).

### 6.2 Esquemas

Los de P-15. `ApplicationSort`, `MatchExplanation` y `EvidenceLevel` se publican como enums en OpenAPI (CA-API-47).

### 6.3 Diferencias con el contrato provisional del frontend (para T-FE-101 y T-FE-102)

Anotado el 24 de noviembre de 2026 al cerrar T-BE-06.03. El frontend de la 004 (fases 0 a 4) tipa F3 a mano en `frontend/src/lib/api/pendingContract.ts`, a partir de una v0.3 de la spec que el merge `c95c90c` dejó en `main` en lugar de la v0.3 de !41. El contrato real, el que publica este backend en `frontend/openapi/openapi.json`, es el de la spec v0.3 de !41 (alineada con el código de la 003). Las diferencias son estas, y cada una debe tener su cambio en `wire.ts`, en los handlers de MSW o en `fitFixtures.ts` (T-FE-102):

| Concepto | Contrato real (backend) | `pendingContract.ts` | Qué cambia en el frontend |
|---|---|---|---|
| Fecha de la última actividad del requisito | `FitRequirement.latest_activity_at` | `last_activity_at` | Renombrar en el mapeo de `wire.ts` y en los fixtures |
| Filas de cuentas sin verificar | No hay campo. La puntuación y el estado usan el `evidence_level` de la 003 (spec Q-09); `evidence` lleva las filas detectadas sin filtrar por verificación | `unverified_evidence_count`, y esas filas no cuentan | Quitar `unverified_evidence_count`, `unverifiedEvidenceCount` y el aviso `fit.unverifiedEvidenceNotice`, salvo que Raúl y Aniel decidan otra regla (pendiente, ver abajo) |
| Nombres de esquema | `FitDetail`, `FitCount`, `FitRequirement` | `ApplicationFit`, `FitCoverageCount`, `FitRequirement` | Derivar los tipos de `types.gen.ts`; los tipos de dominio (`camelCase`) pueden conservar sus nombres |
| Puntuación en el detalle | Solo dentro de `fit` (`fit.score`, `fit.covers_all_required_skills`); `ApplicationDetail` no tiene `fit_score` ni `covers_all_required_skills` | Los dos campos también en el nivel superior del detalle, opcionales | Leerlos de `fit` |
| Obligatoriedad | `fit_score` y `covers_all_required_skills` del resumen y `fit` del detalle son obligatorios y nulables | Opcionales (`?`) con valor por defecto en `wire.ts` | Quitar los valores por defecto |
| `only_covering_required_skills` | Solo los literales `true` y `false`; cualquier otro valor, `422` con `fields.only_covering_required_skills = ['literal_error']` | El panel solo envía `true` | Nada |

Sin rutas ni códigos de error nuevos: `contract.test.ts` no cambia.

**Pendiente de decidir entre Raúl y Aniel:** si el código de una cuenta sin verificar cuenta para la puntuación (Q-09 de la v0.3 de !41: sí, con su `evidence_level`) o no cuenta (D1 de la otra v0.3). Si se adopta la segunda, cambia el backend (`calculate_fit`, `FitRequirement`) y esta tabla, no el frontend.

## 7. Persistencia y consultas

### 7.1 Migración

`add fit filter index`: `CREATE INDEX ix_applications_job_opening_id_covers_fit ON applications (job_opening_id, covers_all_required_skills, fit_score DESC NULLS LAST)` (spec §15, M-37). Sin columnas nuevas, así que no aplica la regla de despliegue de `data-model.md` §5. `downgrade` borra el índice. Cuelga de la última migración de la 003 (`a3c5e7f19b24` hoy). El modelo declara el índice en `__table_args__`, junto al que ya existe, para que `alembic check` quede limpio.

### 7.2 Consultas (`repositories/applications.py`)

| Función | Consulta |
|---|---|
| `get_job_opening_fit_inputs(job_opening_id, application_ids)` con una sola postulación | Lo mismo que para el comando, filtrado a esa postulación (usado por `recompute_fit`) |
| `list_for_job_opening(..., sort, only_covering)` | El `SELECT … COUNT(*) OVER ()` actual con el orden y el filtro de P-11 |
| `lock_job_opening_applications(job_opening_id)` | `SELECT applications … WHERE job_opening_id = :id ORDER BY id FOR UPDATE OF applications`, con `populate_existing`: devuelve las filas para escribir la caché sin otra consulta |
| `get_job_opening_fit_inputs(job_opening_id, application_ids)` | Los requisitos (como arriba) y las evidencias de las postulaciones bloqueadas (`application_id IN …`) con su habilidad, agrupadas en Python por `application_id` |
| `list_job_opening_ids_with_applications()` | `SELECT DISTINCT job_opening_id FROM applications` |
| Carga del detalle | `_with_detail_relations()` añade los requisitos de la vacante (P-14) |

## 8. Seguridad y privacidad

- Logs de `recompute_fit` y del comando: solo ids y recuentos (RNF-BE-29, CA-API-46). El comando registra el id de la vacante que falla y el tipo de la excepción, no su mensaje: un error de Postgres puede traer datos en el `DETAIL` (precedente de 002 §12, punto 3).
- El guardado del análisis (`run_analysis`) registra el id de la postulación, el tipo de la excepción y las líneas del stack sin el mensaje (`traceback.format_tb`); el comando registra solo el id y el tipo. El stack conserva fichero y línea para diagnosticar un guardado en segundo plano que nadie más registra; el mensaje podría llevar datos del candidato.
- `fit` solo sale en endpoints de reclutador; el test de seguimiento comprueba que no está (CA-API-45).
- RF-F3-04: `recompute_fit` solo asigna las tres columnas de la caché; un test compara el resto de columnas antes y después (CA-F3-04-01).

## 9. Excepciones nuevas

Ninguna (spec §8.3).

## 10. Estrategia de tests

- **Base propia:** `TEST_DATABASE_URL` apunta a `nexotech_004_test`, como el worktree de la 003. El test-writer y el implementer de esta rama no corren pytest a la vez.
- **`calculate_fit`** sin base ni red: los candidatos A a D de spec §7.1, la lista vacía, la declarada y detectada a la vez, las habilidades que no se piden, el orden con entradas barajadas y empates, el tope de 5 y el recuento de repos. Los umbrales se pasan explícitos, sin `monkeypatch` del entorno.
- **Rendimiento** (CA-F3-01-08): 20 requisitos y 300 evidencias en menos de 100 ms, con `time.perf_counter`.
- **`recompute_fit`** contra la base de test: crear (CA-F3-01-05), guardar un análisis `completed` y uno `failed` tras otro `completed` (CA-F3-01-11), un `recompute_fit` que lanza deja todo como estaba (CA-F3-01-12, con `monkeypatch` del módulo, como los puntos de extensión de 002), sin commit propio (CA-F3-01-06).
- **Verificar la cuenta** no cambia la caché (CA-F3-01-13): cuando exista el endpoint de la 003, un test por la API.
- **Comando** con `committed_session_factory` (el comando hace commit): rellena los `NULL`, es idempotente, una vacante que falla no detiene a las demás (CA-F3-01-07, CA-F3-01-10).
- **API** con `client`: orden, filtro combinado con `stage` y `total`, `422` de los parámetros, `fit` en el detalle, `/stage` y `/reject`, nada en el seguimiento.
- **Bloqueo** (CA-F3-04-03) con `committed_client`, como CA-F1-01-14 de la 003: un guardado de análisis con la fila bloqueada y un `/stage` a la vez.
- **Logs** (CA-API-46) con el fixture `debug_logging`.

## 11. Contrato con el frontend

- Las tareas que cambian esquemas regeneran en su commit `frontend/openapi/openapi.json` y `types.gen.ts` (`npm run generate:api`), con la 003 ya en la base (spec §13.3).
- Al cerrar la fase 4, aviso a Aniel con los campos y parámetros de la sección 6 para el plan del frontend.

## 12. Orden de implementación

Cada fase deja la suite en verde. Las tareas irán en `specs/004-matching/backend/tasks.md`.

| Fase | Contenido | Depende de | ¿Espera a la 003? |
|---|---|---|---|
| 0 | Enums, migración del índice, `repository_key` público | — | Sí: el rebase sobre la 003 |
| 1 | `calculate_fit` y sus tests | 0 | Sí (`evidence_level`, `ProfileEvidence`) |
| 2 | `recompute_fit`, llamada al crear, `on_analysis_saved` | 1 | Sí, ya cumplido: `on_analysis_saved` dentro del guardado (T-BE-03.07 de la 003); la 004 no cambia código de la 003 |
| 3 | Listado: `sort`, filtro, campos | 2 | No, más allá del rebase |
| 4 | Detalle, `/stage` y `/reject` con `fit` | 1 | Sí: fase 5 de la 003 (carga de evidencias, `ProfileSkill`, `EvidenceItem`) |
| 5 | Comando | 2 | No |
| 6 | Bloqueo, logs, cierre (contrato, `/security-review`, medición en producción, `rf.md` §10) | Todo | Sí: la 003 en `main` |

**Cambio en la 003 (fase 2).** El 24 nov se decidió que lo hiciera la 004, pero la 003 lo hizo antes en su T-BE-03.07 (spec 003 v0.6): `on_analysis_saved(session, application_id)` ya se llama dentro de la transacción del guardado, con `completed` y con `failed`. La 004 solo lo rellena (T-BE-02.03).

## 13. Cobertura de la spec

| RF | Criterios del backend | Fases |
|---|---|---|
| RF-F3-01 | CA-F3-01-01 a 13 | 1, 2, 5 |
| RF-F3-02 | CA-F3-02-01 a 03, 05 (API), 06 (comando), 08 (API), 12 | 1, 4, 5 |
| RF-F3-03 | CA-F3-03-01 a 03, 08 | 0, 3 |
| RF-F3-04 | CA-F3-04-01 a 03 | 2, 5, 6 |
| API | CA-API-43 a 49 | 3, 4, 6 |

Frontend: CA-F3-02-04, CA-F3-02-07, CA-F3-02-09 a 11 y CA-F3-03-04 a 07.

## 14. Riesgos

1. **Detalle por encima de 300 ms (CA-F3-02-12).** Hoy son 264 ms; la 003 añade las evidencias detectadas y la 004 una consulta para los requisitos (~63 ms). Si en producción pasa de 300 ms, la alternativa es cargar los requisitos en la misma consulta con `joinedload` (producto cartesiano con las evidencias; con los volúmenes del MVP, unas cientos de filas). Se mide en la fase 6; si no basta, se propone añadirlo a la desviación aceptada del 23 nov.
2. **Crear se alarga ~190 ms**: las dos consultas de `recompute_fit` (P-07) y un `UPDATE` de la caché en el commit, porque las columnas se escriben después del `INSERT`. Crear está en ≤ 1,3 s frente a 2 s (RNF-BE-10), así que hay margen.
3. **Rebase sobre la 003.** Los dos tocan `services/applications.py`, `repositories/applications.py`, `schemas/applications.py` y `analysis.py`. Mitigación: el código de la 004 empieza sobre la 003 ya rebasada, no a la vez.
4. **Caché vieja con el paso del tiempo** (spec §7.3): aceptada; el comando la refresca.

## 15. Al cerrar la rama

- Borrar de `specs/000-mvp/rf.md` §10 las filas que esta rama cierre, en un commit `docs:` aparte dentro del MR del código.
- Añadir la migración a la tabla de `data-model.md` §5.
- Ejecutar el comando tras desplegar (spec §7.4, Q-08) y anotarlo en la tarea de cierre.
