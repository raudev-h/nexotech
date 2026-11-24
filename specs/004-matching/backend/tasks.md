# Tasks · 004 Matching explicable · Backend

Versión 0.1 · 24 de noviembre de 2026 · Raúl
Ruta en el repo: `specs/004-matching/backend/tasks.md`

Fuente: `specs/004-matching/backend/plan.md` (v0.1) y `specs/004-matching/spec.md` (v0.3, en revisión en !41).

Estado: **borrador**, pendiente de aprobar por Raúl. El código no empieza hasta que !41 esté aprobado y la rama esté rebasada sobre la 003 (plan §12).

## Convenciones

Las de `specs/003-perfil-verificado/backend/tasks.md`, y además:

- Cada tarea debe durar **menos de 30 min**. El orden es el de dependencia. `[ ]` pendiente · `[x]` hecha.
- **Hecho cuando** incluye siempre `uv run pytest` y `uv run ruff check --no-cache . && uv run ruff format --no-cache --check .` en verde.
- **(contrato):** la tarea cambia `/openapi.json` y regenera en su mismo commit `frontend/openapi/openapi.json` y `frontend/src/lib/api/types.gen.ts` (`npm run generate:api`). Esta spec no añade rutas, así que `contract.test.ts` no cambia.
- **Base de test propia:** en este worktree, `TEST_DATABASE_URL` apunta a `nexotech_004_test`. Dentro de esta rama, el test-writer y el implementer no corren pytest a la vez.
- **(espera a la 003):** necesita una tarea de la 003 que aún no está en la base de la rama.
- Flujo por tarea (`.claude/WORKFLOW.md`): test-writer → implementer → code-reviewer → aprobación humana → un commit con el id de la tarea.

## Orden de arranque

1. !41 aprobado (spec v0.3).
2. La rama rebasada sobre `main` con la 003 integrada o, para adelantar, sobre `feat/003-perfil-verificado-backend` (comprobación C-01 del plan).
3. Crear la base `nexotech_004_test`.

## Fase 0 · Preparación

- [x] **T-BE-00.01 · Enums nuevos**
  - RF: spec §5, §15 (M-32); plan P-17.
  - Depende de: —.
  - Hecho cuando: `models/enums.py` define `ApplicationSort` (`newest`, `best_fit`) y `MatchExplanation` (`met`, `partial`, `declared`, `no_evidence`); test de sus valores.

- [x] **T-BE-00.02 · Índice del filtro combinado**
  - RF: CA-F3-03-08; spec §15 (M-37); plan §7.1.
  - Depende de: —.
  - Hecho cuando: la migración `add fit filter index` crea `ix_applications_job_opening_id_covers_fit` sobre `(job_opening_id, covers_all_required_skills, fit_score DESC NULLS LAST)` y `downgrade` lo borra; cuelga de la última migración de la 003; el modelo lo declara en `__table_args__`; `alembic check` limpio; test de que el índice existe tras `upgrade` y `upgrade → downgrade → upgrade` funciona.

- [x] **T-BE-00.03 · `repository_key` público**
  - RF: plan P-04.
  - Depende de: —.
  - Hecho cuando: `verified_profile._repository_key` pasa a `repository_key`, sin cambiar su comportamiento; los tests de la 003 siguen en verde y uno nuevo fija que `Owner/Repo` y `owner/repo` dan la misma clave.

## Fase 1 · `calculate_fit` (espera a la 003)

Todo en `app/services/fit.py`, sin sesión, sin red y sin leer el entorno (RNF-BE-20). Los umbrales se pasan siempre explícitos.

- [x] **T-BE-01.01 · Estado de cada requisito**
  - RF: CA-F3-02-01, CA-F3-01-03, CA-F3-01-04; spec §6, §7.1; plan P-02, P-03.
  - Depende de: T-BE-00.01.
  - Hecho cuando: existen `FitRequirementInput`, `EvidenceThresholds` y `RequirementFit`; `calculate_fit` agrupa por `skill.slug` y asigna `met` (detectadas con `evidence_level` `strong`), `partial` (`weak`), `declared` (sin detectadas, con declarada) y `no_evidence`; con declarada y detectada a la vez manda la detectada; las evidencias de habilidades no pedidas no aparecen ni cuentan; `evidence_level` solo se llama con filas `detected` (test con un doble que falla si recibe la lista vacía).

- [x] **T-BE-01.02 · Puntuación y cobertura**
  - RF: CA-F3-01-01, CA-F3-01-09; spec §7.1 (Q-01 de la spec); plan P-05.
  - Depende de: T-BE-01.01.
  - Hecho cuando: con los candidatos A, B, C y D de spec §7.1, `score` es `Decimal("67.86")`, `25.00`, `57.14` y `0.00` y la cobertura la de la tabla; `required_covered`, `required_total`, `preferred_covered` y `preferred_total` cuadran; solo `met` y `partial` cubren; con requisitos vacíos, `0.00`, `0/0` y `covers_all_required_skills = False`; un caso de redondeo `ROUND_HALF_UP` en el límite (x,xx5).

- [x] **T-BE-01.03 · Recuentos y orden determinista**
  - RF: CA-F3-01-02, CA-F3-02-02 (orden); spec §7.1 (M-11, M-35); plan P-04.
  - Depende de: T-BE-01.02, T-BE-00.03.
  - Hecho cuando: `repository_count` cuenta repos distintos con `repository_key` (dos archivos del mismo repo → 1; mayúsculas distintas → 1); `latest_activity_at` es el máximo o `None` si todas son `NULL`; `evidence_count` es el total de detectadas; requisitos ordenados `required` antes que `preferred` y por `slug`; evidencias por `last_activity_at` desc con `NULL` al final, `repository_full_name`, `file_path` con `NULL` primero, `repository_url` y `evidence_url` (en lugar del `id`, plan P-04); el resultado es igual con las listas de entrada barajadas (varias semillas fijas, con empates).

- [x] **T-BE-01.04 · Rendimiento de `calculate_fit`**
  - RF: CA-F3-01-08; RNF-BE-12.
  - Depende de: T-BE-01.03.
  - Hecho cuando: con 20 requisitos y 300 evidencias, `calculate_fit` tarda menos de 100 ms (`time.perf_counter`, la mejor de 5 ejecuciones).

## Fase 2 · La caché (espera a la 003)

- [x] **T-BE-02.01 · `recompute_fit`**
  - RF: CA-F3-01-06, CA-F3-04-01, CA-F3-04-02; spec §7.2; plan P-06, P-07, §7.2.
  - Depende de: T-BE-01.03, T-BE-05.01.
  - Hecho cuando: `repositories/applications.get_fit_inputs` carga requisitos y evidencias con su habilidad en dos consultas (reutilizando las consultas de T-BE-05.01 si encajan); `fit_scores.recompute_fit(session, application_id, *, now)` escribe `fit_score`, `covers_all_required_skills` y `fit_computed_at = now` sin hacer commit (tras un `rollback` del test, nada queda guardado); no cambia `stage`, `rejection_reasons`, `rejection_internal_note`, `feedback_text` ni `feedback_published_at` (comparación de columnas antes y después); `updated_at` cambia por `onupdate` (cubierto en T-BE-05.02, que comparte la escritura de la caché); usa `fit_scores.thresholds()` de T-BE-05.01.

- [x] **T-BE-02.02 · Puntuación al crear**
  - RF: CA-F3-01-05; spec §7.2; plan P-08.
  - Depende de: T-BE-02.01.
  - Hecho cuando: `applications.create` llama a `recompute_fit` tras `add` y antes del commit, con `now = application.created_at`; con la vacante de demo, el candidato B (solo declaradas) queda con `25.00` y sin declaradas con `0.00`; `fit_computed_at == created_at`; con cuenta de GitHub queda la provisional (solo declaradas); un `IntegrityError` del email sigue respondiendo `409` sin caché a medias.

- [x] **T-BE-02.03 · Rellenar `on_analysis_saved`**
  - RF: CA-F3-01-11, CA-F3-01-12; spec 003 §4, §6.1 (v0.6); plan P-09, §12.
  - Depende de: T-BE-02.01.
  - Hecho cuando: la 003 ya llama a `on_analysis_saved(session, application_id)` dentro de la transacción del guardado, con `completed` y con `failed` (su T-BE-03.07, 24 nov); la 004 lo rellena: lee la postulación con `session.get` y llama a `recompute_fit` con `now = analysis_finished_at`; tests: un `completed` deja `fit_computed_at == analysis_finished_at` y la puntuación con las detectadas; un `failed` tras un `completed` baja la puntuación a la de solo declaradas; si `recompute_fit` lanza, ni las evidencias, ni el estado (`running`), ni la caché cambian y el error va al log sin datos del candidato.

- [x] **T-BE-02.04 · Verificar la cuenta no cambia la puntuación** (espera a la 003, T-BE-07.03)
  - RF: CA-F3-01-13; spec §6 (Q-09).
  - Depende de: T-BE-02.03.
  - Hecho cuando: tras un análisis guardado, verificar la cuenta por `POST /v1/applications/tracking/ownership-verification` deja `fit_score`, `covers_all_required_skills` y `fit_computed_at` como estaban.

## Fase 3 · Listado

- [x] **T-BE-03.01 · Orden y filtro en el repositorio**
  - RF: CA-F3-03-01, CA-F3-03-02, CA-F3-03-03; spec §8.1; plan P-11.
  - Depende de: T-BE-00.01.
  - Hecho cuando: `list_for_job_opening` recibe `sort` y `only_covering`; `best_fit` ordena por `fit_score` desc con `NULL` al final, luego `created_at` desc e `id` desc; `newest` mantiene el orden de 002; el filtro deja solo `covers_all_required_skills = true`, combinado con `stage`, y `total` cuenta solo esas; sigue siendo una consulta por página (test que cuenta las sentencias, como T-BE-07.03 de 002).

- [x] **T-BE-03.02 · Parámetros y campos del listado** (contrato)
  - RF: CA-API-43, CA-API-44, CA-API-49; spec §8.1; plan P-12, P-13.
  - Depende de: T-BE-03.01.
  - Hecho cuando: el router acepta `sort: ApplicationSort = newest` y `only_covering_required_skills: Literal["true", "false"] = "false"`; `ApplicationSummary` añade `fit_score: float | None` y `covers_all_required_skills: bool | None`; en el JSON, `fit_score` es un número (`25.0`, no `"25.00"`) y `null` sin caché; un `sort` desconocido y `1`, `0`, `yes`, `no`, `on`, `off` responden `422 validation_error` con el motivo en `fields.sort` o `fields.only_covering_required_skills`.

## Fase 4 · Detalle (espera a la 003, fase 5)

- [x] **T-BE-04.01 · Requisitos en la carga del detalle**
  - RF: CA-F3-02-12; spec §16; plan P-14, riesgo 1.
  - Depende de: T-BE-02.01.
  - Hecho cuando: `_with_detail_relations()` carga los requisitos de la vacante con su habilidad (`selectinload` + `joinedload`); el detalle, `/stage` y `/reject` no hacen consultas por requisito ni por evidencia (test que cuenta las sentencias con 10 requisitos y 30 evidencias).

- [x] **T-BE-04.02 · `fit` en el detalle** (contrato)
  - RF: CA-F3-02-02, CA-F3-02-03, CA-F3-02-05, CA-API-48; spec §8.2, §7.3; plan P-14, P-15, P-16.
  - Depende de: T-BE-04.01, T-BE-01.03.
  - Hecho cuando: `ApplicationDetail` añade `fit: FitDetail | None` con `FitCount` y `FitRequirement` (`ProfileSkill` y `EvidenceItem` de la 003, como mucho 5 evidencias); `null` si `fit_score` es `NULL`; `score` y `covers_all_required_skills` son los de la caché y el resto se calcula con `reference_time = fit_computed_at` (test que mueve el reloj más allá del límite de actividad reciente y comprueba que los estados no cambian); `evidence_count` es el total aunque se recorte a 5; `/stage` y `/reject` devuelven también `fit`.

- [x] **T-BE-04.03 · Nada de F3 en el seguimiento**
  - RF: CA-API-45; spec §8.3.
  - Depende de: T-BE-04.02.
  - Hecho cuando: `GET /v1/applications/tracking` no incluye `fit_score`, `covers_all_required_skills` ni `fit`, ni en el JSON ni en el esquema publicado.

## Fase 5 · Comando de recálculo

- [x] **T-BE-05.01 · Recalcular una vacante**
  - RF: CA-F3-01-07 (parte del servicio); spec §7.4; plan P-10, §7.2.
  - Depende de: T-BE-01.03. Se adelanta a la fase 2 para no tocar todavía los archivos que la 003 sigue cambiando (24 nov); por eso `fit_scores.thresholds()` nace aquí y T-BE-02.01 lo reutiliza.
  - Hecho cuando: `fit_scores.thresholds()` construye `EvidenceThresholds` con los getters de `analysis_settings.py`; `fit_scores.recompute_job_opening(session, job_opening_id, *, now)` bloquea las postulaciones de la vacante (`FOR UPDATE`), carga requisitos y evidencias de todas en dos consultas y escribe la caché de cada una, sin commit; cada postulación queda con lo que da `calculate_fit` con sus requisitos y evidencias (test con varias postulaciones, entre ellas una sin evidencias); no toca las columnas de decisión (CA-F3-04-01).

- [x] **T-BE-05.02 · `app.scripts.recompute_fit_scores`**
  - RF: CA-F3-01-07, CA-F3-01-10, CA-F3-02-06; spec §7.4; plan P-10, §8.
  - Depende de: T-BE-05.01.
  - Hecho cuando: el módulo, con el patrón de `create_recruiter.py`, recorre las vacantes con postulaciones con una transacción y un commit por vacante y `now` = `SELECT now()`; rellena los `fit_score` a `NULL`; dos ejecuciones seguidas dejan las mismas puntuaciones y, si una evidencia cruza el límite de actividad reciente entre ellas, la recalcula; si una vacante falla, registra su id y el tipo de error sin datos del candidato, sigue con las demás y termina con un log de recalculadas y fallidas; tests con `committed_session_factory`, incluido que `updated_at` cambia por `onupdate` (CA-F3-04-02, que no se puede observar dentro de una sola transacción de test); el docstring dice cómo ejecutarlo (spec §7.4).

## Fase 6 · Concurrencia, logs y cierre (espera a la 003 en `main`)

- [x] **T-BE-06.01 · Guardar el análisis y cambiar la etapa a la vez**
  - RF: CA-F3-04-03; spec §13.2.
  - Depende de: T-BE-02.03.
  - Hecho cuando: con `committed_client`, un guardado de análisis que mantiene la fila bloqueada y un `/stage` simultáneo terminan los dos: el `/stage` espera y aplica su cambio, y la caché queda la del análisis; el bloqueo no abarca las llamadas a GitHub (el doble del lector se detiene antes del guardado sin bloquear el `/stage`).

- [x] **T-BE-06.02 · Logs sin datos del candidato**
  - RF: CA-API-46; RNF-BE-29; plan §8.
  - Depende de: T-BE-05.02.
  - Hecho cuando: con `debug_logging`, crear, guardar un análisis, un fallo de `recompute_fit` y el comando (con una vacante que falla) no dejan nombres, emails, usuarios ni URLs de evidencia.

- [x] **T-BE-06.03 · Contrato y aviso al frontend**
  - RF: CA-API-47; RNF-BE-21; constitución XI.
  - Depende de: T-BE-03.02, T-BE-04.02.
  - Hecho cuando: `/openapi.json` declara `ApplicationSort`, `EvidenceLevel`, `MatchExplanation`, `fit` y sus modelos; el contrato versionado coincide y `frontend-contract` pasa; Aniel tiene la lista de parámetros, campos y esquemas (plan §6) para el plan del frontend.

- [x] **T-BE-06.04 · Revisión final**
  - RF: RNF-BE-01, RNF-BE-25; plan §15.
  - Depende de: T-BE-06.03.
  - Hecho cuando: `/security-review` y un code-reviewer sobre el diff completo contra `main` sin blockers; filas de `rf.md` §10 cerradas y la migración en `data-model.md` §5, en un commit `docs:` aparte.
  - Hecha el 24 nov 2026: revisión de seguridad sin hallazgos y code-reviewer APPROVE sin blockers (nits aplicados). `rf.md` §10 ya quedó así con !41 y la migración se anotó en `data-model.md` §5 dentro del commit del índice (`f338588`), no en uno `docs:` aparte; no se reescribe el historial. Pendiente para el MR de docs: el último desempate de las evidencias es la URL y no el `id` (plan P-04 frente a spec §7.1 y CA-F3-02-02).

- [ ] **T-BE-06.05 · Rendimiento en producción y recálculo inicial**
  - RF: RNF-BE-09, RNF-BE-10, CA-F3-02-12, CA-F3-03-08; spec §7.4, §16; plan §14 (riesgos 1 y 2).
  - Depende de: despliegue de la rama.
  - Hecho cuando: se ejecuta el comando en producción y se anota cuántas postulaciones recalculó; el p95 (`Server-Timing`) del detalle es ≤ 300 ms (si no, se aplica la alternativa del riesgo 1 o se propone la desviación), el del listado con `sort=best_fit` y el filtro no empeora frente a los 329 ms aceptados y crear sigue ≤ 2 s; evidencia anotada aquí.

## Cobertura

| RF | Criterios | Tareas |
|---|---|---|
| RF-F3-01 | CA-F3-01-01 a 13 | 01: 01.02 · 02: 01.03 · 03, 04: 01.01 · 05: 02.02 · 06: 02.01 · 07: 05.01, 05.02 · 08: 01.04 · 09: 01.02 · 10: 05.02 · 11, 12: 02.03 · 13: 02.04 |
| RF-F3-02 | CA-F3-02-01 a 03, 05, 06, 08 (API), 12 | 01: 01.01 · 02: 01.03, 04.02 · 03, 05: 04.02 · 06: 05.02 · 08: 04.02 · 12: 04.01, 06.05 |
| RF-F3-03 | CA-F3-03-01 a 03, 08 | 01 a 03: 03.01 · 08: 00.02, 06.05 |
| RF-F3-04 | CA-F3-04-01 a 03 | 01, 02: 02.01 · 03: 06.01 |
| API | CA-API-43 a 49 | 43, 44, 49: 03.02 · 45: 04.03 · 46: 06.02 · 47: 06.03 · 48: 04.02 |

Del frontend: CA-F3-02-04, CA-F3-02-07, CA-F3-02-09 a 11 y CA-F3-03-04 a 07.
