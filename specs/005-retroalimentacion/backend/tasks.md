# Tasks · 005 Retroalimentación al candidato descartado (F6) · Backend

Versión 0.1 · 24 de noviembre de 2026 · Raúl
Ruta en el repo: `specs/005-retroalimentacion/backend/tasks.md`

Fuente: `specs/005-retroalimentacion/backend/plan.md` (v0.1) y `specs/005-retroalimentacion/spec.md` (v0.3).

Estado: **borrador**, pendiente de aprobar por Raúl.

## Convenciones

Las de `specs/004-matching/backend/tasks.md`, y además:

- Cada tarea debe durar **menos de 30 min**. El orden es el de dependencia. `[ ]` pendiente · `[x]` hecha.
- **Hecho cuando** incluye siempre `uv run pytest` y `uv run ruff check --no-cache . && uv run ruff format --no-cache --check .` en verde.
- Cada criterio de aceptación lleva su id (`CA-F6-…`) en el nombre o en el docstring del test.
- **(contrato):** la tarea cambia `/openapi.json` y regenera en su mismo commit `frontend/openapi/openapi.json` y `frontend/src/lib/api/types.gen.ts` (`npm run generate:api`). Si añade una ruta, la añade también a la lista de `frontend/src/lib/api/contract.test.ts`.
- **Base de test propia:** en este worktree, `TEST_DATABASE_URL` apunta a `nexotech_005_test` (ya en `.env`). El test-writer y el implementer no corren pytest a la vez.
- **Sin red:** ningún test llama a un LLM real. Se usa `FakeLLMProvider` (`tests/fakes.py`) o `httpx.MockTransport`.
- Flujo por tarea: test-writer → implementer → code-reviewer → un commit con el id de la tarea en cuanto el reviewer aprueba sin bloqueos. Las tareas pequeñas y de poco riesgo se agrupan en un ciclo (se indica en cada fase). Al cerrar cada fase: push, CI en el MR en borrador y resumen a Raúl.

## Orden de arranque

1. Rama con la 004 fusionada (hecho: merge `b332fe3`).
2. Base `nexotech_005_test` (la crea `conftest.py` la primera vez).
3. Tras la fase 0: push y MR en borrador.

## Fase 0 · Preparación

Ciclo agrupado: T-BE-00.01 + T-BE-00.04. El resto, un ciclo cada una.

- [x] **T-BE-00.01 · Enums nuevos**
  - RF: spec §6 ("Datos que añade la 005"), RF-F6-02.17; plan P-27.
  - Depende de: —.
  - Hecho cuando: `models/enums.py` define `FeedbackSource` (`llm`, `template`) y `FeedbackFallbackReason` (`no_llm_configured`, `llm_error`, `llm_timeout`, `output_rejected`); test de sus valores.

- [x] **T-BE-00.02 · Migración y columnas**
  - RF: spec §6 (R-05, R-06), RF-F6-05.3; plan §7.1.
  - Depende de: T-BE-00.01.
  - Hecho cuando: la migración `add feedback columns` cuelga de `b7d2f4a68c13` (índice de la 004) y añade las 7 columnas de plan §7.1 sin `CHECK`, con `server_default false` en las tres booleanas; rellena `rejected_at = updated_at` solo en las `rejected`; `downgrade` las borra; el modelo las declara (`String` sin `string_enum`); `alembic check` limpio; tests: `upgrade → downgrade → upgrade`, relleno de `rejected_at` (una `rejected` y una `in_review` creadas antes de la migración) y un `INSERT` sin las columnas nuevas (código anterior) funciona.

- [x] **T-BE-00.03 · `FEEDBACK_OVERDUE_DAYS`**
  - RF: RF-F6-05.2, CA-F6-05-02; plan P-28, §9.
  - Depende de: —.
  - Hecho cuando: `services/feedback_settings.get_feedback_overdue_days()` devuelve 3 sin la variable o vacía, el entero si es ≥ 1, y `RuntimeError` con `0`, `-1`, `abc` y `1.5` (mismo `_read_int` que `analysis_settings`, sin duplicarlo: se mueve a un sitio común o se importa); `validate_feedback_settings()` se llama en el `lifespan` junto a `validate_analysis_settings()`; `.env.example` documenta la variable.

- [x] **T-BE-00.04 · Errores nuevos**
  - RF: spec §10, RF-F6-04.6, RF-F6-02.21; plan §6.2.
  - Depende de: —.
  - Hecho cuando: `core/exceptions.py` define `ApplicationNotRejectedException` (`409 application_not_rejected`), `FeedbackAlreadyPublishedException` (`409 feedback_already_published`) y `FeedbackHasEditsException` (`409 feedback_has_edits`); test de código y estado de cada una con el patrón de `test_exceptions.py`.

- [x] **T-BE-00.05 · `/reject` fija `rejected_at`**
  - RF: spec §4 (cambio en la 002), §5; plan P-19.
  - Depende de: T-BE-00.02.
  - Hecho cuando: `applications.reject` asigna `rejected_at = func.now()` (reloj de la base) en la misma transacción que el descarte; test: tras `/reject`, `rejected_at` no es nulo y es igual a `updated_at` de esa transacción; `/stage` no lo toca; el contrato no cambia.

## Fase 1 · Lógica pura

Todo en `services/feedback.py` y `services/feedback_texts.py`, sin sesión, sin red y sin leer el entorno (RNF-BE-20, RF-F6-T.2). Ciclos agrupados: T-BE-01.02 + T-BE-01.03; T-BE-01.04 + T-BE-01.05.

- [x] **T-BE-01.01 · Textos en dos idiomas**
  - RF: RF-F6-T.1, RF-F6-02.12, .13, CA-F6-T-01 (backend); plan P-11.
  - Depende de: T-BE-00.01.
  - Hecho cuando: `feedback_texts.py` define `FeedbackTexts` (`dataclass(frozen=True)`) con todos los títulos, frases fijas (sin fortalezas, sin brechas, no se pudo analizar, sin evidencia, obligatoria/deseable, una por motivo con `other` genérica, publicar evidencia de lo declarado, recursos del puesto, marca de idioma) y la prosa de la plantilla, y `TEXTS` con `es` y `en`; test de paridad: los dos idiomas tienen todos los campos no vacíos, los marcadores de formato (`{name}`, `{count}`…) coinciden entre idiomas, y ningún texto contiene el nombre de un placeholder de candidato ni una expresión prohibida ("no sabe", "doesn't know", "lacks the skill"…).

- [x] **T-BE-01.02 · Partes del borrador**
  - RF: RF-F6-02.4, .5, .7, .13, CA-F6-02-03 (orden de motivos), CA-F6-02-04; spec §5; plan P-02, P-03, P-12.
  - Depende de: T-BE-01.01.
  - Hecho cuando: `build_feedback_parts(requirements: Iterable[RequirementFit], reasons, analysis_status)` (el nombre de catálogo ya viene en `RequirementFit.skill.name`) devuelve `FeedbackParts` con fortalezas (`met`), brechas (`partial` y `no_evidence`, con nº de repos y última actividad), solo declarados (`declared`), motivos en el orden del enum y `generated_without_analysis` (`pending`, `running`, `failed` → `true`; `not_applicable` y `completed` → `false`); obligatorios antes que deseables y, dentro, por `name_sort_key` del nombre (test con "C#" y `csharp` donde el orden por slug sería otro); habilidades que la vacante no pide no aparecen.

- [x] **T-BE-01.03 · Ruta de aprendizaje**
  - RF: RF-F6-03.1 a .4, RF-F6-02.5, .19, CA-F6-03-01 a 03, CA-F6-02-14 (parte pura); plan P-08, P-12.
  - Depende de: T-BE-01.02.
  - Hecho cuando: `build_learning_path(parts, resources_by_slug, language)` da, por brecha y en orden, sus recursos con título y URL del catálogo, primero los del idioma del candidato y los del otro marcados (`ES`/`EN`); una línea de "publica evidencia" por cada `declared` (sin enlace); sin brechas, la frase fija y ningún enlace; sin datos de F1, solo los recursos de los **obligatorios** con la frase de "recursos del puesto" y los declarados citados como "declarados"; test: toda URL del resultado está en `resources_by_skill`.

- [x] **T-BE-01.04 · Plantilla y montaje**
  - RF: RF-F6-02.2, .3, .6, .7, .8, .12, RF-F6-T.4, CA-F6-02-02 (parte pura), CA-F6-02-03, 05, 06, 07 (parte pura), CA-F6-T-04; plan P-05, P-08, P-10.
  - Depende de: T-BE-01.03.
  - Hecho cuando: existen `FeedbackProse` y `template_prose(parts, texts)`; `assemble_feedback(parts, path, prose, texts, language) -> str` produce las cinco partes en orden con sus títulos, la prosa, las listas y las frases fijas; con cada combinación de los 4 motivos (15) las cinco partes aparecen en orden; `no_evidence` dice "sin evidencia"/"no evidence" y nunca una expresión prohibida; sin fortalezas o sin brechas, su frase fija; sin datos de F1, "no se pudo analizar el código" en fortalezas y brechas; el texto sale en `es` y en `en` según `texts`; `template_prose` con la misma entrada dos veces da el mismo texto; ninguna función recibe la nota interna (revisión: no hay parámetro para ella).

- [x] **T-BE-01.05 · Acortar la ruta**
  - RF: RF-F6-03.5, CA-F6-03-04; plan P-09.
  - Depende de: T-BE-01.04.
  - Hecho cuando: `render_feedback(parts, path, prose, texts, language) -> RenderedFeedback(text, learning_path_shortened)` monta y, si pasa de 8 000 caracteres (`len`), reintenta con un recurso por habilidad (el del idioma del candidato si lo hay) y, si sigue sin caber, sin recursos para las brechas deseables; con 20 brechas de 3 recursos de títulos largos el texto cabe y `learning_path_shortened = true`; con un caso pequeño, `false` y la ruta completa; un caso en que basta el primer paso no aplica el segundo.

- [x] **T-BE-01.06 · Entrada del LLM (lista blanca)**
  - RF: RF-F6-02.9, spec §6.1, CA-F6-02-08 (parte del objeto), RNF-BE-08; plan P-04.
  - Depende de: T-BE-01.02.
  - Hecho cuando: `core/ports.py` define `FeedbackPromptInput` y `PromptRequirement` (campos de plan P-04, `last_activity_at` como `date`); `build_prompt_input(requirements, parts, language, job_title, seniority_level)` los arma; test: el conjunto de campos (recursivo) es exactamente el de la lista blanca, y con una postulación de centinelas (nombre, email, usuario, repo, ruta, URL, nota, descripción) ninguno aparece en `dataclasses.asdict` serializado a JSON.

- [x] **T-BE-01.07 · Validar la prosa del LLM**
  - RF: RF-F6-02.16, CA-F6-02-13 (parte pura); plan P-05, P-06, P-07, P-16 (bloque de código).
  - Depende de: T-BE-01.06.
  - Hecho cuando: `validate_llm_prose(raw, prompt_input, catalog_terms) -> FeedbackProse | ProseRejection` devuelve la regla estable (`invalid_json`, `missing_part`, `contains_url`, `foreign_skill`) para: texto no JSON, JSON que no es objeto, clave que falta, parte vacía o no texto, `https://…`, `www.…`, `ejemplo.com`, el nombre o un alias de una habilidad del catálogo que no está en la entrada; acepta la misma habilidad si está en la entrada; solo cuentan el nombre con la grafía del catálogo ("Go", "AWS", "Django") y los alias con algún carácter que no es letra ("c#", "boto3"); "go", "django", "next" o "express" no cuentan (plan P-07); acepta el JSON envuelto en ```` ```json … ``` ````; una respuesta de más de 8 000 caracteres da `too_long` antes de analizarla; el carácter nulo, un sustituto suelto o HTML dan `unsafe_text`; JSON anidado sin límite da `invalid_json`; una respuesta con miles de espacios o guiones se valida en menos de 0,5 s. (El `too_long` del borrador ya montado con prosa del LLM pasa a T-BE-03.01.)

## Fase 2 · Proveedor LLM

Ciclo agrupado: T-BE-02.01 + T-BE-02.02.

- [x] **T-BE-02.01 · Puerto, doble y configuración**
  - RF: RF-F6-02.14, RF-F6-T.2, CA-F6-T-02 (doble); plan P-13, P-14, P-17, §9.
  - Depende de: T-BE-01.06.
  - Hecho cuando: `core/ports.py` define `LLMProvider` (`write_feedback_prose(prompt_input) -> str`) y `LLMProviderError(code)` (mensaje solo con el código); `tests/fakes.py` añade `FakeLLMProvider` con modos éxito, error, espera (un `asyncio.Event` o un `sleep` largo), JSON inválido, URL y habilidad inventada, y que registra las entradas recibidas (test de sus modos en `test_fakes.py`).

- [x] **T-BE-02.02 · Variables del LLM e inyección**
  - RF: D-01 (v0.3), RNF-BE-28; plan P-14, P-17, P-28, §9.
  - Depende de: T-BE-02.01.
  - Hecho cuando: `integrations/llm.py` lee `LLM_API_KEY`, `LLM_MODEL` y `LLM_BASE_URL` en cada uso; con la clave vacía, `get_llm_provider()` (en `api/dependencies.py`) devuelve `None`; con clave y sin modelo o sin URL `https`, `RuntimeError`, también desde `llm.validate_llm_settings()`, que el `lifespan` llama junto a las otras validaciones; `LLMProviderDep` existe; `.env.example` documenta las tres sin valor real.

- [x] **T-BE-02.03 · Cliente compatible con la API de OpenAI**
  - RF: RF-F6-02.14, RF-F6-T.3, CA-F6-02-08 (petición), RNF-BE-08; plan P-16.
  - Depende de: T-BE-02.02.
  - Hecho cuando: `OpenAICompatibleProvider` hace `POST {LLM_BASE_URL}/chat/completions` con el cliente compartido, `Authorization: Bearer`, `model`, `response_format` JSON, `stream = false`, `timeout = 15`, y devuelve `choices[0].message.content`; con `httpx.MockTransport`: el cuerpo tiene el mensaje de sistema fijo y como mensaje de usuario solo el JSON de `FeedbackPromptInput` (con centinelas, ninguno aparece); `4xx`, `5xx`, error de red y respuesta sin `choices` lanzan `LLMProviderError` con `llm_http_error` o `llm_invalid_response`, sin el cuerpo de la respuesta en el mensaje; la clave no aparece en ningún log (`caplog` en DEBUG).

## Fase 3 · Generación

- [x] **T-BE-03.01 · Prosa con respaldo**
  - RF: RF-F6-02.14 a .17, RNF-BE-14, CA-F6-02-11, 12, 13 (con el doble), CA-F6-T-03 (parte); plan P-15.
  - Depende de: T-BE-01.07, T-BE-02.01.
  - Hecho cuando: `feedback_drafts.write_draft(parts, resources, prompt_input, catalog_terms, provider) -> DraftResult(text, source, fallback_reason, learning_path_shortened)` (sin sesión): con el doble en éxito, `source = llm` y su prosa en el texto; sin proveedor `no_llm_configured`; error `llm_error`; tiempo agotado `llm_timeout` (el test baja `LLM_TIMEOUT_SECONDS` del módulo con `monkeypatch`, no espera 15 s); JSON inválido, URL, habilidad ajena y prosa que hace pasar el borrador montado de 8 000 caracteres (`too_long`, sin acortar la ruta: plan P-09) dan `output_rejected` y texto de la plantilla; el log lleva solo el código de la regla o del error, nunca la prosa ni el mensaje de la excepción del doble (que contiene un centinela).

- [x] **T-BE-03.02 · `generate_draft` con sesión**
  - RF: RF-F6-02.18, .20, .21, .23, CA-F6-02-14, 15, 16 (servicio); plan P-18, §7.2.
  - Depende de: T-BE-03.01, T-BE-00.02, T-BE-00.04.
  - Hecho cuando: `repositories/applications.lock` (solo la fila, `FOR UPDATE`) y `repositories/skills.list_catalog_terms` existen; la lectura reutiliza `applications.get`, que ya trae vacante, requisitos y evidencias; `generate_draft(session, application_id, provider, *, discard_edits)` comprueba `application_not_rejected`, `feedback_already_published` y `feedback_has_edits` antes del LLM, cierra la transacción de lectura, llama a `write_draft`, bloquea la fila con `FOR UPDATE`, vuelve a comprobar los tres y escribe `feedback_text`, `feedback_source`, `feedback_fallback_reason`, `feedback_generated_without_analysis`, `feedback_learning_path_shortened`, `feedback_generated_at = now()` de la base y `feedback_edited = false`; usa `calculate_fit` con las evidencias actuales (test: añadir una evidencia y regenerar cambia el borrador); con análisis `pending`, `running` y `failed`, `generated_without_analysis = true` y solo recursos de obligatorios; con `not_applicable`, normal; editado sin `discard_edits` → `409` sin tocar nada; con `discard_edits` → regenera.

- [x] **T-BE-03.03 · `/reject` genera el borrador**
  - RF: RF-F6-02.1, .2, .8, .10, CA-F6-02-02, 07, 09 (columnas); plan P-19.
  - Depende de: T-BE-03.02, T-BE-00.05.
  - Hecho cuando: `on_application_rejected(session, application_id, provider)` llama a `generate_draft(..., discard_edits=False)`; el router de `/reject` recibe `LLMProviderDep`; tras `/reject`, la fila tiene el borrador en el `preferred_language` (`es` y `en`); la nota interna con un centinela no aparece en el borrador ni en lo que recibe el doble; si `generate_draft` lanza (doble que rompe la plantilla con `monkeypatch`), `/reject` responde `200`, la postulación queda `rejected`, `feedback_text` es `NULL` y el log lleva el id y un código estable, sin traceback con datos; los tests de la 002 sobre `/reject` siguen en verde.

## Fase 4 · API

Ciclo agrupado: T-BE-04.01 + T-BE-04.02.

- [x] **T-BE-04.01 · `feedback` en el detalle y en el seguimiento (contrato)**
  - RF: RF-F6-04.3, .8, .10, .12 (API), CA-F6-02-01, CA-F6-04-03, 08 (API), 10; plan P-26.
  - Depende de: T-BE-03.03.
  - Hecho cuando: `RecruiterFeedback` y `PublishedFeedback` existen; `ApplicationDetail.feedback` es `null` si la postulación no está `rejected` y lleva los 8 campos si lo está (también en `/stage` y `/reject`); la respuesta de `/reject` trae el borrador y `generated_at`; `ApplicationTracking.feedback` (y `OwnershipVerification`) es `null` antes de publicar, con `stage = in_review`, y tras publicar (fila preparada en el test) `{text, published_at}` con `stage = rejected`; el bloque del seguimiento tiene exactamente esas dos claves; `FeedbackSource` y `FeedbackFallbackReason` aparecen como enums en OpenAPI.

- [x] **T-BE-04.02 · `feedback_overdue` (contrato)**
  - RF: RF-F6-05.1, .3, .4, CA-F6-05-01, 03, 04; plan P-25.
  - Depende de: T-BE-04.01, T-BE-00.03.
  - Hecho cuando: `Application.database_now` es un `query_expression` que el listado y `get` cargan con `func.now()` sin consulta extra (test con el contador de consultas de `db_timing` o `echo`); `is_feedback_overdue` es pura y sus tests cubren: 72 h + 1 min → `true`, exactamente 72 h → `false`, sin `rejected_at` → `false`, publicada → `false`, no `rejected` → `false`, con N leído de `FEEDBACK_OVERDUE_DAYS`; `ApplicationSummary` y `ApplicationDetail` llevan `feedback_overdue`, también en una vacante cerrada; ningún camino escribe `feedback_text` ni `feedback_published_at` por el plazo.

- [x] **T-BE-04.03 · Guardar el texto (contrato, ruta nueva)**
  - RF: RF-F6-04.1, .2, .6, .11, .12, RF-F6-02.11, CA-F6-02-10, CA-F6-04-01, 02, 06 (guardar), 11, 12 (API); plan P-21, P-23, P-24.
  - Depende de: T-BE-04.01.
  - Hecho cuando: `PUT /v1/recruiter/applications/{id}/feedback` con `FeedbackTextRequest` guarda el texto tal cual (saltos de línea y espacios iniciales incluidos) bajo `FOR UPDATE`; `feedback_edited = true` solo si cambia; un texto sobre un borrador vacío se acepta; vacío, solo espacios, 8 001 caracteres, con `<b>` o con `\x00` → `422` (`validation_error` o `html_not_allowed`) y el texto anterior sigue; 8 000 caracteres con emojis (puntos de código) se acepta; `409 application_not_rejected` y `409 feedback_already_published` sin cambios; `401` sin token; otro reclutador puede guardar; los avisos (`source`, `fallback_reason`, marcas) siguen tras editar; ruta añadida a `contract.test.ts`.

- [x] **T-BE-04.04 · Generar y regenerar (contrato, ruta nueva)**
  - RF: RF-F6-02.10, .20, .21, RF-F6-04.6, .11, .12, CA-F6-02-09 (Generar), 15, 16, CA-F6-04-06 (generar), 11, 12 (cambian al regenerar); plan P-18, P-20, P-23.
  - Depende de: T-BE-04.03.
  - Hecho cuando: `POST …/feedback/generate` con `{discard_edits}` (por defecto `false`) llama a `generate_draft` con `LLMProviderDep`; sobre un borrador vacío (tras el fallo total de `/reject`) genera; sobre uno editado sin confirmar, `409 feedback_has_edits` y el texto no cambia; confirmando, regenera con `feedback_edited = false`, avisos y `generated_at` nuevos; un cuerpo con claves de más → `422`; `409` de no descartada y de publicada; `401`; ruta añadida a `contract.test.ts`.

- [x] **T-BE-04.05 · Publicar (contrato, ruta nueva)**
  - RF: RF-F6-04.2, .4, .6, .8, CA-F6-04-02 (publicar), 04, 06 (publicar), 08 (API); plan P-22, P-23.
  - Depende de: T-BE-04.03.
  - Hecho cuando: `POST …/feedback/publish` con `{text}` valida, bloquea, guarda **el texto enviado** (distinto del guardado) y `feedback_published_at = now()` de la base en una transacción; después, el seguimiento muestra `rejected`, ese texto y la fecha; volver a publicar, guardar o generar → `409 feedback_already_published` sin cambiar texto ni fecha; un texto inválido → `422` y nada publicado; `401`; ruta añadida a `contract.test.ts`.

## Fase 5 · Concurrencia, congelación y cierre

- [x] **T-BE-05.01 · Concurrencia**
  - RF: RF-F6-02.23, RF-F6-04.6, CA-F6-02-18, CA-F6-04-06 (simultáneas); plan P-18, P-22, §10.
  - Depende de: T-BE-04.05.
  - Hecho cuando: con `committed_client`, una regeneración cuyo `FakeLLMProvider` espera un `asyncio.Event` mientras otra petición publica termina en `409 feedback_already_published` y el texto publicado no cambia; dos publicaciones simultáneas: una `200` y otra `409`, y queda el texto de la primera; la regeneración no retiene la conexión mientras espera (el pool de test no se agota con una espera larga y una lectura a la vez).

- [x] **T-BE-05.02 · Congelación**
  - RF: RF-F6-02.22, RF-F6-04.7, CA-F6-02-17, CA-F6-04-07; plan §10.
  - Depende de: T-BE-04.05.
  - Hecho cuando: con un borrador sin publicar, guardar un análisis por `save_analysis_result` y ejecutar `recompute_fit_scores` no cambian `feedback_text` ni los avisos; con la retroalimentación publicada, eso mismo y cambiar `learning_resources` de una habilidad del catálogo no cambian texto ni fecha.

- [x] **T-BE-05.03 · Logs y suite sin red**
  - RF: RF-F6-T.2, T.3, CA-F6-T-02, CA-F6-T-03; plan §8.
  - Depende de: T-BE-05.01.
  - Hecho cuando: con `debug_logging`, un `/reject` y un `/feedback/generate` con un doble que falla con un mensaje que contiene el prompt no dejan en el log el texto, la prosa, la nota, el prompt ni ese mensaje, solo id, origen, motivo, regla y código; un fixture de sesión hace fallar cualquier conexión de `httpx` fuera de `MockTransport` y la suite de F6 pasa con él.

- [x] **T-BE-05.04 · Documentos compartidos (Q-02)**
  - RF: spec §9, criterio de finalización 8; plan §15.
  - Depende de: T-BE-04.05.
  - Hecho cuando: en un commit `docs:` aparte: `rf.md` §10 (borrar RF-B-08 `feedback`, RF-F6-02 `on_application_rejected`, RF-F6-02 H-34, RF-F6-04 H-05 y, si existe, M-67), `rf.md` §4.4 (añadir RF-F6-05), `producto.md` paso 6 (marca de pendiente), `data-model.md` §3.5 (las 7 columnas) y §5 (la migración), spec 002 §8 (`/reject` fija `rejected_at`).

Estado del cierre (24 nov): la 004 está en `main` y fusionada aquí (C-01); code-reviewer final de la rama y revisión de seguridad hechos, sin bloqueos (se corrigió una URL pegada a una palabra que pasaba la validación de la prosa); C-02 resuelto: **DeepSeek**, anotado en `docs/decisions.md`, README y `THIRD_PARTY.md`. Falta, después del merge y el despliegue: las variables `LLM_*` en FastAPI Cloud, la medición en producción (50 peticiones, `Server-Timing`), el aviso a Aniel y sacar el MR de borrador.

- [ ] **T-BE-05.05 · Cierre**
  - RF: spec §12; RNF-BE-09; plan §11, §14, §15, C-01, C-02.
  - Depende de: todas.
  - Hecho cuando: la 004 está en `main` y fusionada aquí (C-01); medición del detalle y del listado en producción tras desplegar (50 peticiones, `Server-Timing`), anotada aquí; `/security-review` y code-reviewer de la rama sin bloqueos; C-02 resuelto (DeepSeek, NVIDIA o solo plantilla), anotado en `docs/decisions.md`, con el proveedor en el README (constitución XIII) y las variables en FastAPI Cloud; aviso a Aniel con el contrato final; MR fuera de borrador.

## Cobertura

| Criterio | Tareas |
|---|---|
| CA-F6-02-01 | 03.03, 04.01 |
| CA-F6-02-02 | 01.04, 03.03 |
| CA-F6-02-03 | 01.02, 01.04 |
| CA-F6-02-04 | 01.02 |
| CA-F6-02-05, 06 | 01.04 |
| CA-F6-02-07 | 01.04, 03.03 |
| CA-F6-02-08 | 01.06, 02.03 |
| CA-F6-02-09 | 03.03, 04.04 |
| CA-F6-02-10 | 04.03 |
| CA-F6-02-11, 12 | 03.01 |
| CA-F6-02-13 | 01.07, 03.01 |
| CA-F6-02-14 | 01.03, 03.02 |
| CA-F6-02-15, 16 | 03.02, 04.04 |
| CA-F6-02-17 | 05.02 |
| CA-F6-02-18 | 05.01 |
| CA-F6-03-01 a 03 | 01.03 |
| CA-F6-03-04 | 01.05 |
| CA-F6-04-01 | 04.03 |
| CA-F6-04-02 | 04.03, 04.05 |
| CA-F6-04-03 | 04.01 |
| CA-F6-04-04 | 04.05 |
| CA-F6-04-06 | 04.03, 04.04, 04.05, 05.01 |
| CA-F6-04-07 | 05.02 |
| CA-F6-04-08 | 04.01, 04.05 |
| CA-F6-04-10 | 04.01 |
| CA-F6-04-11 | 04.03, 04.04, 04.05 |
| CA-F6-04-12 (API) | 04.03, 04.04 |
| CA-F6-05-01, 03, 04 | 04.02 |
| CA-F6-05-02 | 00.03 |
| CA-F6-T-01 (backend) | 01.01 |
| CA-F6-T-02 | 02.01, 05.03 |
| CA-F6-T-03 | 03.01, 05.03 |
| CA-F6-T-04 | 01.04 |

Solo frontend: CA-F6-04-05, CA-F6-04-09 y la parte de interfaz de CA-F6-04-12 y CA-F6-05-01.
