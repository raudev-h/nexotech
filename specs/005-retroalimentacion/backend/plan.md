# Plan backend · 005 Retroalimentación al candidato descartado (F6)

Versión 0.1 · 24 de noviembre de 2026 · Raúl
Ruta en el repo: `specs/005-retroalimentacion/backend/plan.md`

Estado: **borrador**, pendiente de revisar por Raúl. Q-01 y Q-02 decididas (24 nov); el proveedor LLM se elige al terminar (C-02).

Fuente: `specs/005-retroalimentacion/spec.md` (v0.3) y su revisión QA (`archive/findings-r1.md`). Precedencia: constitución → `docs/producto.md` y RNF → spec → este plan. Si algo del plan contradice la spec, manda la spec.

Sigue los patrones de 002, 003 y 004 (`specs/00N-*/backend/plan.md`) y cita el precedente en cada decisión. El contrato de la sección 6 adopta el que propone `specs/005-retroalimentacion/frontend/plan.md` §3, sin cambios de rutas ni de forma.

**Rama:** `feat/005-retroalimentacion-backend`, sacada de `main` (`90055b9`, con la spec 005 y la 003 integradas), worktree `../nexotech-005-backend`. El 24 nov se fusionó `feat/004-matching-backend` (`42e1da3`, hasta T-BE-02.04 de la 004; merge `b332fe3`) para tener `calculate_fit`, `fit_scores`, `on_analysis_saved` y el comando de recálculo. En el conflicto de `specs/004-matching/spec.md` se tomó la v0.3 de Raúl (la de la rama de la 004 y de !41), no la de `main`, que es anterior. Cuando la 004 cierre su fase 6 o entre en `main`, se vuelve a fusionar (C-01).

## 1. Alcance

Backend de RF-F6-02, RF-F6-03, RF-F6-04, RF-F6-05 y los transversales RF-F6-T.1 a T.4:

- el borrador montado por el sistema, con prosa del LLM (compatible con la API de OpenAI, D-01) o de la plantilla, generado dentro de `/reject`;
- la validación de la prosa del LLM y el respaldo con su motivo;
- la ruta de aprendizaje con los recursos del catálogo y su acortamiento;
- guardar, generar o regenerar y publicar, con sus `409` y la concurrencia de RF-F6-02.23;
- `feedback` en el detalle del reclutador y en el seguimiento, y `feedback_overdue` en el listado y el detalle;
- `rejected_at` en `/reject` (cambio en la 002).

Fuera: la interfaz (plan del frontend) y la parte de interfaz de CA-F6-04-05, CA-F6-04-09 y CA-F6-04-12.

Una migración (sección 7.1). Sin dependencias nuevas: el LLM se llama con `httpx`, ya instalado (constitución X). Variables de entorno nuevas: `FEEDBACK_OVERDUE_DAYS`, `LLM_API_KEY`, `LLM_MODEL` y `LLM_BASE_URL` (sección 9).

## 2. Decisiones de diseño (propuestas)

Lo que la spec deja al plan. Cada fila dice si es algo nuevo frente a la spec y, si lo es, si vale la pena.

### 2.1 Datos y lógica pura

| ID | Tema | Propuesta | Precedente / motivo |
|---|---|---|---|
| P-01 | Dónde va cada cosa | `services/feedback.py`, **puro**: entrada del LLM, montaje del texto, ruta de aprendizaje, acortamiento, validación de la prosa y plantilla. `services/feedback_texts.py`: frases fijas y prosa de la plantilla en `es` y `en`. `services/feedback_drafts.py`: orquestación con sesión (generar, guardar, publicar). `services/feedback_settings.py`: `FEEDBACK_OVERDUE_DAYS`. `integrations/llm.py`: el `LLMProvider` real | Igual que 003 y 004 separan lo puro (`verified_profile.py`, `fit.py`) de lo que tiene sesión (`analysis.py`, `fit_scores.py`). AGENTS.md: la lógica de F6 es una función pura; RF-F6-T.2 |
| P-02 | De dónde salen los estados | `feedback_drafts` llama a `fit.calculate_fit` de la 004 con los requisitos y las evidencias actuales de la postulación y `reference_time = now` (hora de la aplicación, como `_build_profile` de la 003). No lee la caché `fit_score`: la explicación por requisito no se guarda | Spec §4 y §5: mapeo directo a los estados de F3. Ver Q-01 |
| P-03 | Orden de los requisitos | Obligatorios y después deseables; dentro de cada grupo, `name_sort_key` del nombre de la habilidad (el orden de `required_skills` y `preferred_skills` en la API de la 001). `calculate_fit` ordena por `slug`, así que `feedback.py` reordena su resultado | Spec §5. Con `slug` el orden cambia en algunos casos (`csharp` frente a "C#"); reordenar son tres líneas |
| P-04 | Entrada del LLM (lista blanca) | `FeedbackPromptInput` en `core/ports.py` (como `RepositoryInfo`), `dataclass(frozen=True)`: `language`, `job_title`, `seniority_level`, `requirements: tuple[PromptRequirement, ...]` (`skill_name`, `requirement_type`, `status`, `repository_count`, `last_activity_at: date \| None`), `rejection_reasons: tuple[str, ...]` (valores del enum; `core` no importa los modelos), `generated_without_analysis`. Es el **único** tipo que recibe `LLMProvider`, así que lo que no esté en sus campos no puede llegar al LLM | Spec §6.1 y RF-F6-02.9; RNF-BE-08. CA-F6-02-08 se prueba sobre este objeto y sobre el JSON que envía `OpenAICompatibleProvider` |
| P-05 | Salida del LLM | `FeedbackProse(thanks, strengths_intro, gaps_intro, learning_path_intro)`, `dataclass(frozen=True)` en `feedback.py`. El LLM devuelve un JSON con esas cuatro claves; `parse_llm_prose(raw)` lo convierte o devuelve la regla que falla | Spec §6.1 ("un texto breve por cada parte con prosa") |
| P-06 | Validación de la prosa | `validate_llm_prose(raw, prompt_input, catalog_terms) -> FeedbackProse \| ProseRejection`. Reglas, en este orden y con código estable para el log: `too_long` (la respuesta ya pasa de 8 000 caracteres; antes de analizarla, lo que además acota el coste de las expresiones regulares), `invalid_json` (no es un objeto JSON, o está anidado sin límite), `missing_part` (falta una clave o no es un texto no vacío), `unsafe_text` (carácter nulo, sustituto suelto o HTML: el borrador no se podría guardar ni publicar sin tocarlo, RF-F6-04.2), `contains_url` (cualquier esquema `xxx://`, `www.` o un dominio con TLD común, `.cu` incluido), `foreign_skill` (P-07). El `too_long` del borrador montado lo comprueba `write_draft` (T-BE-03.01, P-09) | RF-F6-02.16, R-20. `output_rejected` no dice qué regla falló; el código solo va al log (RF-F6-02.17, RF-F6-T.3) |
| P-07 | Cómo se detecta una habilidad ajena | `catalog_terms`: de cada habilidad del catálogo que **no** está en la entrada, su nombre con la grafía exacta del catálogo (`Django`, `Go`, `AWS`) y los alias que llevan algún carácter que no es letra (`c#`, `k8s`, `boto3`, `go.mod`, `aws-sdk`). Coincidencia de palabra completa y **distinguiendo mayúsculas**. Los alias solo de letras (`next`, `express`, `shell`, `motor`, `golang`) y otras grafías de los nombres (`go`, `git`, `react`) no cuentan | **Nuevo frente a la spec** (la spec dice "por nombre o alias" sin precisar). El catálogo tiene alias que son palabras corrientes en inglés y español (`next`, `express`, `shell`, `motor`, `node`); con coincidencia ciega, casi toda la prosa caería a la plantilla. A cambio, una habilidad ajena escrita en minúsculas (`django`) pasa: el mensaje de sistema ya pide no nombrar tecnologías y el reclutador revisa el borrador. Un falso positivo solo lleva a la plantilla. Unas 15 líneas. **Vale la pena** |
| P-08 | Formato del texto | Texto plano. Cada parte empieza con un título fijo en su línea (p. ej. "Tus fortalezas"), luego la prosa y después la lista con guiones. Brecha `partial`: "Nombre (obligatoria): evidencia parcial en N repositorios, última actividad mm/aaaa". Brecha `no_evidence`: "Nombre (deseable): sin evidencia" (RF-F6-02.6). Recurso: "  · Título: URL" y, si está en el otro idioma, "  · Título (EN): URL". Fecha con el número de mes y el año, sin nombres de mes, para no traducir meses | RF-F6-02.3, .6, RF-F6-03.1, .3. Sin Markdown ni HTML (§3, R-24): el frontend lo muestra con `pre-wrap` |
| P-09 | Montaje y longitud | `assemble_feedback(parts, prose, texts) -> str`. Si se monta con la prosa del LLM y pasa de 8 000 caracteres (`len`, puntos de código), la prosa se descarta (`too_long` → `output_rejected`) y se monta con la plantilla. Si con la plantilla pasa de 8 000, se acorta la ruta (RF-F6-03.5): primero un recurso por habilidad (el del idioma del candidato si lo hay), después sin recursos para las brechas deseables, y se marca `learning_path_shortened` | RF-F6-02.16, RF-F6-03.5. `len` de Python coincide con el contador del frontend (D-FE-60) |
| P-10 | Plantilla (`TemplateProvider`) | `template_prose(prompt_input, texts) -> FeedbackProse`, función pura sin azar ni fecha: la misma entrada da el mismo texto. Elige entre unas pocas frases según haya o no fortalezas y brechas y según `generated_without_analysis` | RF-F6-T.4. El nombre `TemplateProvider` de la spec queda como el nombre del módulo y de la función en los docstrings: no necesita una clase ni un `Protocol` porque no hay más que una |
| P-11 | Textos en dos idiomas | `feedback_texts.py` define `FeedbackTexts`, `dataclass(frozen=True)` con un campo por frase (títulos, frases fijas de "no hay", "no se pudo analizar", una por motivo, "sin evidencia", "obligatoria/deseable", sugerencias de publicar evidencia, introducciones de la plantilla…), y `TEXTS = {PreferredLanguage.ES: FeedbackTexts(...), PreferredLanguage.EN: FeedbackTexts(...)}`. Falta un campo → `TypeError` al importar | RF-F6-T.1, RF-F6-02.12. **Nuevo frente a la spec**: el backend no tiene archivos de idioma; la dataclass garantiza la paridad sin cargar JSON. El test de paridad (CA-F6-T-01) comprueba además que ningún texto está vacío ni dice "no sabe" |
| P-12 | Sin datos de F1 | `analysis_status` en `pending`, `running` o `failed` → `generated_without_analysis = true`: fortalezas y brechas con la frase "no se pudo analizar el código"; los requisitos `declared` se citan como "declarados" en la ruta; la ruta ofrece los recursos de los **obligatorios** con la frase de "recursos del puesto". `not_applicable` genera de forma normal | RF-F6-02.18, .19; spec §5 (R-14, R-16) |

### 2.2 LLM

| ID | Tema | Propuesta | Precedente / motivo |
|---|---|---|---|
| P-13 | Puerto | `LLMProvider` (`Protocol`) en `core/ports.py`: `async def write_feedback_prose(self, prompt_input: FeedbackPromptInput) -> str`, que devuelve el contenido en bruto. Lanza `LLMProviderError(code)` con un código estable (`llm_http_error`, `llm_invalid_response`), sin el cuerpo ni el mensaje del proveedor | Mismo patrón que `GitHubReader` y `GitHubReadError` de la 003. RF-F6-T.3 |
| P-14 | Inyección | `get_llm_provider() -> LLMProvider \| None` en `api/dependencies.py`: `None` si `LLM_API_KEY` está vacía. `LLMProviderDep` llega a `/reject` y a `/feedback/generate`, y de ahí al servicio. Los tests lo sustituyen con `app.dependency_overrides` por un `FakeLLMProvider` de `tests/fakes.py` | AGENTS.md (Dependencias); precedente `get_github_reader` |
| P-15 | Tiempo límite y errores | El servicio envuelve la llamada en `asyncio.timeout(15)` (RNF-BE-14): `TimeoutError` → `llm_timeout`; `LLMProviderError` o cualquier otra excepción → `llm_error`; sin proveedor → `no_llm_configured`. El cliente pide además `timeout=15` en la petición de `httpx` | Precedente `_check_github_account` de la 002 (el plazo lo pone el servicio, no el cliente) |
| P-16 | Cliente LLM (D-01) | `OpenAICompatibleProvider` en `integrations/llm.py`, con el cliente `httpx` compartido de `code_hosts.get_http_client()`. `POST {LLM_BASE_URL}/chat/completions` con `Authorization: Bearer`, `model = LLM_MODEL`, `response_format = {"type": "json_object"}`, `temperature` baja, `max_tokens` acotado y `stream = false`. Mensaje de sistema fijo (en inglés, es una instrucción al modelo, no texto de la interfaz): reglas de la salida (JSON con las cuatro claves, idioma, sin URLs, sin nombrar tecnologías, sin inventar hechos, sin "no sabe"). Mensaje de usuario: el JSON de `FeedbackPromptInput`. Devuelve `choices[0].message.content`. `parse_llm_prose` acepta además el JSON envuelto en un bloque de código (```` ```json ````), porque no todos los modelos respetan `response_format` | Spec D-01 v0.3: proveedor compatible con la API de OpenAI elegido por configuración. DeepSeek (`https://api.deepseek.com`) y NVIDIA (`https://integrate.api.nvidia.com/v1`) usan esa API, así que cambiar de uno a otro es cambiar tres variables. Ver C-02 |
| P-17 | Configuración del LLM | `LLM_API_KEY` (vacía = sin LLM), `LLM_MODEL` y `LLM_BASE_URL`, sin valores por defecto de proveedor: con la clave puesta, faltar cualquiera de las otras dos da `RuntimeError` al arrancar. Se leen en cada uso, como `analysis_settings` | RNF-BE-28. Sin un proveedor por defecto, el código no queda atado a DeepSeek hasta que se cierre C-02 |

### 2.3 Orquestación y API

| ID | Tema | Propuesta | Precedente / motivo |
|---|---|---|---|
| P-18 | `generate_draft(session, application_id, provider, *, discard_edits)` | 1) Lee la postulación con su vacante, requisitos, evidencias y el catálogo (nombres y alias, para P-07); comprueba `rejected`, no publicada y, si `feedback_edited` y no `discard_edits`, `409 feedback_has_edits`; arma la entrada y cierra la transacción de lectura (`commit`), para no tener una conexión del pool abierta mientras espera al LLM. 2) Llama al LLM fuera de transacción (P-15) y valida (P-06). 3) Monta el texto (P-09). 4) Bloquea la fila (`FOR UPDATE`), vuelve a comprobar `rejected`, no publicada y `feedback_edited` (con el mismo `discard_edits`), escribe las columnas de §6 de la spec con `feedback_edited = false` y `feedback_generated_at = now()` de la base, y hace `commit` | RF-F6-02.20, .21, .23; D-11. El cierre de la lectura antes de la llamada externa es el paso 7 de `create` en la 002 (P-05 de la 002). Recomprobar `feedback_edited` bajo el bloqueo cuesta una condición y evita pisar una edición guardada mientras se esperaba al LLM |
| P-19 | `/reject` | `reject` fija `rejected_at = func.now()` y, tras el commit, llama a `on_application_rejected(session, application_id, provider)`, que llama a `generate_draft(..., discard_edits=False)`. **Cambia la firma** del punto de extensión de la 002 (hoy solo recibe el id). Si lanza, `reject` hace `rollback`, registra el id y un código estable (no `logger.exception`, cuyo traceback podría llevar la prosa o la nota) y devuelve el detalle con `feedback.text = null` (`200`) | RF-F6-02.1, .10 (R-07); spec §4 (cambio en la 002). Mantiene el `try/except` de la 002 §12, solo cambia el log |
| P-20 | Fallo de la plantilla en `/generate` | Si falla también la plantilla al generar o regenerar a mano, no se escribe nada y la excepción sube como `500` (un fallo de la plantilla es un error de programación, no un caso de negocio). El log sigue la regla de P-19 | RF-F6-02.10 solo describe `/reject`. **Interpretación**, sin cambio de contrato |
| P-21 | Guardar | `PUT /feedback`: bloquea la fila, comprueba `rejected` y no publicada, guarda el texto tal cual (sin recortar los saltos de línea) y pone `feedback_edited = true` si es distinto del vigente (un borrador vacío también cuenta). No toca `feedback_source`, `feedback_fallback_reason` ni las marcas | RF-F6-04.1, .2, RF-F6-02.11, RF-F6-04.12 (los avisos siguen tras editar). Entre ediciones gana la última (§3) |
| P-22 | Publicar | `POST /feedback/publish`: valida el cuerpo, bloquea la fila, comprueba `rejected` y no publicada, guarda el texto enviado, `feedback_edited` como en P-21 y `feedback_published_at = now()` de la base, en una transacción | RF-F6-04.4, .6 (R-26). El `FOR UPDATE` hace que la segunda de dos publicaciones vea la primera y responda `409` |
| P-23 | Orden de las comprobaciones | Autenticación (`401`) → cuerpo (`422`) → postulación (`404`) → `409 application_not_rejected` → `409 feedback_already_published` → `409 feedback_has_edits` (solo en generar) | Mismo orden que `reject` de la 002: cuerpo antes de la consulta. RF-F6-04.6 |
| P-24 | Validación del texto | `FeedbackText` en `schemas/applications.py`: `str` con `max_length=8000`, `NoNullCharacter`, `reject_html` y un validador que rechaza el texto vacío o solo con espacios, **sin** `strip_whitespace` (el texto se guarda tal cual). Cuerpos `FeedbackTextRequest {text}` y `FeedbackGenerateRequest {discard_edits: bool = false}` (obligatorio; `{}` equivale a `false`), con `extra="forbid"` | RF-F6-04.2. Reutiliza `reject_html` y `NoNullCharacter` de la 001/002; `html_not_allowed` y `validation_error` ya existen |
| P-25 | `feedback_overdue` | La regla es una función pura de `feedback_drafts.py`: `is_feedback_overdue(application, database_now, days)`: `rejected`, sin publicar, con `rejected_at` y `database_now − rejected_at > days × 24 h`. El reloj de la base llega con la propia consulta: `Application.database_now = query_expression()` y el repositorio añade `with_expression(Application.database_now, func.now())` en el listado y en la carga del detalle, sin otra ida y vuelta | Spec §5 (reloj de la base), RF-F6-05. **Nuevo frente a la spec** (la spec no dice cómo). Calcularlo en SQL pondría una regla de negocio en el repositorio (AGENTS.md); leer `SELECT now()` aparte costaría ~63 ms en el detalle, que ya está cerca de los 300 ms (riesgo 1 de la 004). **Vale la pena** |
| P-26 | Esquemas | `RecruiterFeedback` (`text`, `source`, `fallback_reason`, `generated_without_analysis`, `learning_path_shortened`, `generated_at`, `edited`, `published_at`). `ApplicationDetail` + `feedback: RecruiterFeedback \| None` (`null` si no está `rejected`) y `feedback_overdue: bool`. `ApplicationSummary` + `feedback_overdue: bool`. `ApplicationTracking` + `feedback: PublishedFeedback \| None` (`text`, `published_at`), `null` mientras no esté publicada | Spec RF-F6-04.10, RF-F6-05.1; contrato de frontend plan §3 y §4.1. `ApplicationTracking` lo hereda `OwnershipVerification` de la 003, que también lo lleva |
| P-27 | Enums | `FeedbackSource` (`llm`, `template`) y `FeedbackFallbackReason` (`no_llm_configured`, `llm_error`, `llm_timeout`, `output_rejected`) en `models/enums.py`. En el modelo, las columnas son `String` **sin** `string_enum` (que crea un `CHECK`); el esquema publica los enums en OpenAPI | Spec §6 ("sin `CHECK`", R-05, R-06) |
| P-28 | Validar al arrancar | `validate_feedback_settings()` lee `FEEDBACK_OVERDUE_DAYS` y las variables del LLM en el `lifespan`, junto a `validate_analysis_settings()`. Los getters siguen leyendo el entorno en cada uso | **Nuevo frente a la spec** (pide `RuntimeError` al primer uso, y se mantiene). Un valor mal puesto en FastAPI Cloud falla el despliegue en el smoke y no en la primera petición del panel. Dos líneas, precedente de la 003. **Vale la pena** |

## 3. Comprobaciones previas

| ID | Qué | Cómo | Si falla |
|---|---|---|---|
| C-01 | La 004 al día | Antes de las fases 3 y 5: `git log feat/004-matching-backend` o `main`. Lo que la 004 añada después de `42e1da3` (su fase 6) se fusiona | Si la 004 cambia `services/applications.py` o `repositories/applications.py`, resolver al fusionar; la fase 5 de este plan espera a la 004 en `main` |
| C-02 | Proveedor LLM (D-01, R-23) — **decidido (24 nov): DeepSeek** (`docs/decisions.md`) | Si alguien fuera de Cuba puede pagar DeepSeek: clave y `curl` a `/chat/completions` con `response_format` JSON. Si no, un modelo gratuito de NVIDIA con el mismo `curl` (comprobar que devuelve JSON y su límite de peticiones). La llamada sale de FastAPI Cloud y no lleva datos personales (P-04). Se anota en `docs/decisions.md` | Sin ninguno, la demo va solo con la plantilla (spec §12, punto 5). El código no cambia |
| C-04 | Postulaciones ya descartadas en producción | `SELECT count(*) FROM applications WHERE stage = 'rejected'` | Solo informa: la migración les rellena `rejected_at` con `updated_at` (spec §6) y quedan sin borrador hasta que alguien pulse **Generar** |

## 4. Preguntas sobre la spec

- **Q-01 · "Sin evidencia verificada" con la 004 v0.3. Decidido (24 nov, Raúl):** se usan los estados de la 004 tal como están (todas las detecciones, Q-09 de la 004). `calculate_fit` sin filtros; el caso "sin evidencia verificada" y la sugerencia de verificar la cuenta desaparecen. Spec v0.3 actualizada en esta rama (Raúl lo pidió y lo confirmó dos veces), junto con D-01 (proveedor compatible con la API de OpenAI).
- **Q-02 · Documentos compartidos de §9 de la spec.** La spec pide un MR de docs (rf.md §10 y §4.4, `producto.md`, `data-model.md`, spec 002 §8, README). Propuesta: aplicarlos en un commit `docs:` aparte dentro del MR del código, al cerrar la rama, como hicieron la 003 y la 004 con `rf.md` §10. Son cambios pequeños y ligados al código. AGENTS.md dice MR propio; es la misma excepción que aceptaste el 20 nov. **Decidido (24 nov, Raúl):** en esta rama.

## 5. Módulos

```text
backend/app/
  api/
    dependencies.py               # get_llm_provider, LLMProviderDep
    routers/recruiter_applications.py   # /reject con el proveedor; PUT /feedback, /feedback/generate, /feedback/publish
    routers/applications.py       # (sin cambios de rutas) el seguimiento devuelve feedback
  core/
    ports.py                      # LLMProvider, LLMProviderError, FeedbackPromptInput, PromptRequirement
    exceptions.py                 # ApplicationNotRejected, FeedbackAlreadyPublished, FeedbackHasEdits
  integrations/
    llm.py                        # nuevo: OpenAICompatibleProvider y sus variables
  models/
    enums.py                      # + FeedbackSource, FeedbackFallbackReason
    application.py                # + 7 columnas, database_now (query_expression)
  schemas/
    applications.py               # FeedbackText, cuerpos, RecruiterFeedback, PublishedFeedback, campos nuevos
  services/
    feedback.py                   # nuevo, puro
    feedback_texts.py             # nuevo: FeedbackTexts y TEXTS (es, en)
    feedback_drafts.py            # nuevo: generate_draft, save, publish, is_feedback_overdue
    feedback_settings.py          # nuevo: FEEDBACK_OVERDUE_DAYS
    applications.py               # reject fija rejected_at; on_application_rejected llama a generate_draft
  repositories/
    applications.py               # database_now en listado y detalle; carga del catálogo para P-07
  main.py                         # validate_feedback_settings en el lifespan
backend/migrations/versions/
  2026_11_24_1100-c4e8a1b25d97_add_feedback_columns.py
backend/tests/
  fakes.py                        # + FakeLLMProvider
  test_feedback.py                # montaje, ruta, acortamiento, validación, plantilla, paridad
  test_feedback_drafts.py         # generar y regenerar, respaldo, sin F1, concurrencia
  test_llm_client.py              # cliente con httpx.MockTransport
  test_recruiter_applications_feedback.py   # rutas nuevas, /reject, detalle y listado
  test_tracking_feedback.py       # seguimiento
  test_feedback_migration.py
```

| Módulo | Responsabilidad | RF / RNF |
|---|---|---|
| `feedback.py` | Montaje, ruta, validación y plantilla, sin red ni base | RF-F6-02, RF-F6-03, RF-F6-T.2, T.4, RNF-BE-20 |
| `feedback_texts.py` | Frases fijas y prosa de la plantilla | RF-F6-02.12, .13, RF-F6-T.1 |
| `feedback_drafts.py` | Transacciones, bloqueos, LLM fuera de transacción, plazo | RF-F6-02.20 a .23, RF-F6-04, RF-F6-05 |
| `llm.py` | Llamada al proveedor sin filtrar datos ni errores | D-01, RF-F6-02.14, RF-F6-T.3, RNF-BE-08 |

## 6. Contrato de la API

### 6.1 Endpoints

| Endpoint | Cuerpo | Respuesta | Errores | RF |
|---|---|---|---|---|
| `POST /v1/recruiter/applications/{id}/reject` (cambia) | El de la 002 | `ApplicationDetail` con `feedback` generado o con `text = null` | Los de la 002 | RF-F6-02.1, .10 |
| `GET /v1/recruiter/applications/{id}` (cambia) | — | `ApplicationDetail` + `feedback`, `feedback_overdue` | Los de la 002 | RF-F6-04.12, RF-F6-05.1 |
| `POST …/{id}/stage` (cambia) | — | `ApplicationDetail` (mismos campos; `feedback = null`) | — | Coherencia del modelo, como P-16 de la 004 |
| `GET /v1/recruiter/job-openings/{id}/applications` (cambia) | — | `ApplicationSummary` + `feedback_overdue` | — | RF-F6-05.1 |
| `PUT /v1/recruiter/applications/{id}/feedback` (nueva) | `{text}` | `ApplicationDetail` | 401, 404, 409, 422, 503 | RF-F6-04.1, .2 |
| `POST /v1/recruiter/applications/{id}/feedback/generate` (nueva) | `{discard_edits}` | `ApplicationDetail` | 401, 404, 409, 422, 503 | RF-F6-02.20, .21, .23 |
| `POST /v1/recruiter/applications/{id}/feedback/publish` (nueva) | `{text}` | `ApplicationDetail` | 401, 404, 409, 422, 503 | RF-F6-04.4, .6 |
| `GET /v1/applications/tracking` (cambia) | — | `ApplicationTracking` + `feedback: {text, published_at} \| null` | — | RF-F6-04.3, .8, .10 |

Tres rutas nuevas: se añaden a la lista de `frontend/src/lib/api/contract.test.ts` en el mismo commit que las publica. Todo el cambio es aditivo (constitución XI).

### 6.2 Errores nuevos

`application_not_rejected`, `feedback_already_published` y `feedback_has_edits` (`409`), en `core/exceptions.py` con el patrón de los existentes. `validation_error` y `html_not_allowed` ya existen.

## 7. Persistencia y consultas

### 7.1 Migración

`add feedback columns`, cuelga de la última de la 004 (C-01). Añade a `applications`, **sin `CHECK`**:

| Columna | Tipo | Base |
|---|---|---|
| `rejected_at` | `timestamptz NULL` | |
| `feedback_source` | `varchar(20) NULL` | |
| `feedback_fallback_reason` | `varchar(30) NULL` | |
| `feedback_generated_without_analysis` | `boolean NOT NULL` | `server_default false` |
| `feedback_learning_path_shortened` | `boolean NOT NULL` | `server_default false` |
| `feedback_generated_at` | `timestamptz NULL` | |
| `feedback_edited` | `boolean NOT NULL` | `server_default false` |

Rellena `rejected_at = updated_at` en las ya `rejected` (spec §6). Los `NOT NULL` llevan `server_default`, así que el código de la 004 sigue insertando (regla de `data-model.md` §5). `downgrade` borra las columnas. Sin índices: `feedback_overdue` no filtra (spec §3, R-04).

### 7.2 Consultas (`repositories/applications.py`)

| Función | Cambio |
|---|---|
| `list_for_job_opening` | `with_expression(Application.database_now, func.now())`; sigue siendo una consulta |
| `get` (detalle, `/stage`, `/reject` y rutas de F6) | Igual. Las rutas de F6 usan `for_update=True` antes de escribir |
| `get` + `lock` (generar borrador) | No hay `get_feedback_inputs`: se reutiliza `applications.get` (con la carga del detalle) para los datos y `applications.lock` (`SELECT ... FOR UPDATE` de la fila, `populate_existing`) para recomprobar bajo el bloqueo |
| `skills.list_catalog_terms()` (en `repositories/skills.py`) | Lee solo `name` y los alias de detección de las habilidades (33 filas), una consulta solo al generar |

El seguimiento no necesita consulta nueva: `feedback_text` y `feedback_published_at` ya están en la fila.

## 8. Seguridad y privacidad

- **Lista blanca** (RNF-BE-08, RF-F6-02.9): el LLM solo recibe `FeedbackPromptInput`. Un test serializa la petición de `OpenAICompatibleProvider` con `httpx.MockTransport` y comprueba que no lleva nombre, email, usuario de GitHub, repos, rutas, URLs, puntuación, descripción ni nota (CA-F6-02-08), con valores centinela en esos campos de la postulación.
- **Nota interna** (RF-F6-02.8): nunca entra en `FeedbackPromptInput` ni en `assemble_feedback`. El test pone en la nota un centinela y comprueba que no aparece en el borrador ni en lo que recibe el LLM (CA-F6-02-07).
- **Logs** (RF-F6-T.3): solo id de la postulación, `feedback_source`, `feedback_fallback_reason`, la regla que falló (P-06) y el código del error (P-13). Nunca el texto, la prosa, el prompt, la nota ni el cuerpo o mensaje de un error del proveedor. `httpx` y `httpcore` ya están en `WARNING` (002). Test con `caplog` y un `FakeLLMProvider` que lanza una excepción cuyo mensaje contiene el prompt (CA-F6-T-03).
- **Clave del LLM**: solo en el entorno; documentada en `.env.example` sin valor; nunca en un log ni en un mensaje de error (RNF-BE-29).
- **Seguimiento**: `PublishedFeedback` solo tiene `text` y `published_at`; test de que el JSON del seguimiento no lleva más claves en `feedback` (CA-F6-04-10).
- **Autorización** (RF-F6-04.11): las tres rutas nuevas cuelgan del router con `get_current_recruiter`.
- **URLs del texto**: solo las del catálogo, por construcción (RF-F6-03.2); la prosa del LLM con una URL se descarta (P-06).

## 9. Variables de entorno

| Variable | Por defecto | Regla |
|---|---|---|
| `FEEDBACK_OVERDUE_DAYS` | `3` | Entero ≥ 1; si no, `RuntimeError` (RF-F6-05.2) |
| `LLM_API_KEY` | vacía | Vacía = sin LLM (`no_llm_configured`) |
| `LLM_MODEL` | — | Obligatoria con clave (p. ej. `deepseek-v4-flash` o un modelo gratuito de NVIDIA) |
| `LLM_BASE_URL` | — | Obligatoria con clave; URL `https` (p. ej. `https://api.deepseek.com` o `https://integrate.api.nvidia.com/v1`) |

Las cuatro van a `.env.example`. En CI no hace falta ninguna: sin clave, la suite usa el `FakeLLMProvider` o la plantilla. En FastAPI Cloud, Raúl pone la clave (C-02).

## 10. Estrategia de tests

- **Base propia:** `TEST_DATABASE_URL` apunta a `nexotech_005_test`. El test-writer y el implementer no corren pytest a la vez.
- **Lógica pura** (`test_feedback.py`) sin base ni red (RNF-BE-20): cinco partes en orden para cada combinación de motivos (CA-F6-02-03), mapeo de estados (CA-F6-02-04), "sin evidencia" (CA-F6-02-05), frases fijas (CA-F6-02-06), ruta y recursos (CA-F6-03-01 a 03), acortamiento con 20 brechas de 3 recursos (CA-F6-03-04), validación de la prosa con cada regla (CA-F6-02-13), determinismo de la plantilla (CA-F6-T-04), sin F1 (CA-F6-02-14, parte pura) y paridad de textos (CA-F6-T-01).
- **`FakeLLMProvider`** en `tests/fakes.py`, con modos éxito, error, tiempo agotado, JSON inválido, URL y habilidad inventada, y registro de lo que recibe (CA-F6-T-02, CA-F6-02-08, CA-F6-02-11, .12). El de tiempo agotado no espera 15 s de verdad: el test baja el plazo con `monkeypatch` de la constante del servicio.
- **Cliente LLM** con `httpx.MockTransport`: cuerpo de la petición, cabeceras, `200` correcto, `4xx`/`5xx` → `LLMProviderError` sin cuerpo, respuesta sin `choices`.
- **Orquestación y API** con `client`: `/reject` devuelve el borrador (CA-F6-02-01, .02), fallo total (CA-F6-02-09), guardar sobre vacío (CA-F6-02-10), regenerar (CA-F6-02-15, .16), `422` y `409` (CA-F6-04-01, .02, .06), seguimiento antes y después (CA-F6-04-03, .08, .10), `401` (CA-F6-04-11), avisos (CA-F6-04-12, parte de la API), `feedback_overdue` en el límite de 72 h (CA-F6-05-01 a 04) y variables (CA-F6-05-02).
- **Concurrencia** con `committed_client`, como CA-F1-01-14 de la 003: un `FakeLLMProvider` que espera un `asyncio.Event` mientras otra petición publica (CA-F6-02-18), y dos publicaciones a la vez (CA-F6-04-06).
- **Congelación** (CA-F6-02-17, CA-F6-04-07): guardar un análisis por `save_analysis_result`, ejecutar el comando de la 004 y cambiar `learning_resources` del catálogo no cambian `feedback_text`, `feedback_published_at` ni los avisos.
- **Logs** con el fixture `debug_logging` (CA-F6-T-03).
- **Migración**: `upgrade → downgrade → upgrade`, `alembic check` limpio y relleno de `rejected_at`.

## 11. Contrato con el frontend

- Las tareas que cambian esquemas o rutas regeneran en su commit `frontend/openapi/openapi.json` y `types.gen.ts` (`npm run generate:api`), y las de rutas nuevas tocan `contract.test.ts`.
- El contrato es el del plan del frontend §3, sin cambios. Al cerrar la fase 4, aviso a Aniel para que quite la parte simulada de `applications.mock.json`.

## 12. Orden de implementación

Cada fase deja la suite en verde. Las tareas irán en `specs/005-retroalimentacion/backend/tasks.md`.

| Fase | Contenido | Depende de | ¿Espera a la 004? |
|---|---|---|---|
| 0 | Enums, migración y columnas, `feedback_settings`, excepciones, `rejected_at` en `/reject` | — | No (la migración se recuelga tras el rebase) |
| 1 | `feedback_texts.py` y `feedback.py`: montaje, ruta, acortamiento, plantilla, validación | 0 | Sí: usa `MatchExplanation` y la forma de `RequirementFit` |
| 2 | `LLMProvider`, `FakeLLMProvider`, `OpenAICompatibleProvider`, inyección | 1 | No |
| 3 | `generate_draft`, `/reject` con borrador, respaldo, sin F1 | 1, 2 | Sí (`calculate_fit`) |
| 4 | API: esquemas, rutas nuevas, seguimiento, `feedback_overdue` | 3 | No, más allá del rebase |
| 5 | Concurrencia, congelación, logs, cierre (contrato, `/security-review`, medición del detalle en producción, documentos de §9) | Todo | Sí: la 004 en `main` |

## 13. Cobertura de la spec

| RF | Criterios del backend | Fases |
|---|---|---|
| RF-F6-02 | CA-F6-02-01 a 18 | 1, 2, 3, 4, 5 |
| RF-F6-03 | CA-F6-03-01 a 04 | 1 |
| RF-F6-04 | CA-F6-04-01 a 04, 06 a 08, 10, 11, 12 (API) | 4, 5 |
| RF-F6-05 | CA-F6-05-01 a 04 | 0, 4 |
| Transversales | CA-F6-T-01 a 04 | 1, 2, 5 |

Frontend: CA-F6-04-05, CA-F6-04-09 y la parte de interfaz de CA-F6-04-12 y CA-F6-05-01.

## 14. Riesgos

1. **`/reject` tarda hasta ~16 s** con el LLM lento (D-10, aceptado en la spec). El frontend sube su plazo a 30 s en esa ruta (D-FE-57). La conexión del pool no queda retenida durante la espera (P-18).
2. **Falsos positivos de `foreign_skill`** (P-07): llevan a la plantilla, que es el lado seguro. Si en la demo pasa a menudo, el mensaje de sistema ya pide no nombrar tecnologías; se mide con unos cuantos descartes reales tras C-02.
3. **El detalle se acerca a 300 ms.** `database_now` va en la misma consulta y la carga del detalle no cambia; el riesgo es el de la 004. Se mide en la fase 5.
4. **Rebase sobre la 004.** Las dos tocan `services/applications.py`, `schemas/applications.py` y `repositories/applications.py`. Mitigación: la fase 0 solo añade; el resto empieza sobre la 004 integrada.
5. **Sin LLM de pago para la demo** (C-02): NVIDIA de emergencia y, si tampoco, la plantilla: la demo funciona con la plantilla (spec §12, punto 5).

## 15. Al cerrar la rama

- Aplicar los cambios de §9 de la spec (Q-02) y añadir la migración a la tabla de `data-model.md` §5.
- Declarar el proveedor elegido en el README (constitución XIII) y anotar D-01 en `docs/decisions.md`.
- Poner `LLM_API_KEY`, `LLM_MODEL` y `LLM_BASE_URL` en FastAPI Cloud según C-02.
