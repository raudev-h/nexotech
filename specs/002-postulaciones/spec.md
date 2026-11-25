# Spec 002 · Postulaciones: postularse, seguimiento y pipeline

Versión 0.6 · 23 de noviembre de 2026 · Raúl y Aniel
Ruta en el repo: `specs/002-postulaciones/spec.md` (plan y tareas en `specs/002-postulaciones/backend/` y `specs/002-postulaciones/frontend/`)

Estado: **en revisión** (pasa a *aprobada* cuando los dos la aprueben en el MR; constitución I)

La v0.3 aplica las decisiones de la revisión QA de la v0.2 (30 hallazgos, todos resueltos). El informe completo, con el motivo de cada decisión, está en `specs/002-postulaciones/archive/findings-r1.md`; la sección 15 lo resume.

La v0.4 recoge dos decisiones del plan de backend (`backend/plan.md`, Q-01 y Q-02, 20 nov): el plazo se aplica a cada comprobación, para no perder los resultados que ya llegaron (§6.5), y la falta de `GITHUB_TOKEN` responde `503` en lugar de `500` (§6.6).

La v0.5 quita GitLab del MVP (23 nov; `docs/decisions.md`): sale del formulario, del contrato y de la comprobación de la cuenta. GitLab.com no deja leer la bio sin token, así que sus cuentas no se podrían verificar (spec 003, RF-F1-06), y una evidencia que nunca se puede verificar va contra D1. Con una sola cuenta desaparecen el resultado combinado y el plazo compartido entre comprobaciones (§6.4 y §6.5), y una migración borra `gitlab_username` (§16). Las tablas de §15 se dejan como se decidieron.

## 1. Objetivo

Una candidata abre una vacante publicada, se postula con su usuario de GitHub y/o con habilidades declaradas, y recibe un enlace privado de seguimiento. La reclutadora ve las postulaciones de la vacante, las filtra por etapa, las mueve por las etapas y descarta con motivo. La candidata consulta su etapa con su enlace.

Sin LLM. La única red externa es la comprobación de que el usuario de GitHub existe.

**Cubre:** RF-B-07, RF-B-08, RF-B-09, RF-F1-07 (solo guardar las habilidades declaradas) y RF-F6-01 (motivo del descarte), de `specs/000-mvp/rf.md`.
**Pasos de la demo:** 3 (la candidata se postula), 5 (la reclutadora pasa a la candidata a entrevista y filtra por etapa) y el descarte del 6.

### Por qué RF-F1-07 y RF-F6-01 entran aquí

- **RF-F1-07:** el formulario de postulación recoge las habilidades declaradas, así que se guardan aquí (`skill_evidence` con `source = declared`). La detección (`detected`) es de la spec de F1.
- **RF-F6-01:** la tabla exige que `rejection_reasons` no esté vacío si y solo si `stage = rejected` (`CHECK`). Descartar sin guardar el motivo es imposible, así que el motivo va con el descarte. El borrador de retroalimentación (RF-F6-02 en adelante) es de la spec de F6.

## 2. Alcance

- Formulario público de postulación con comprobación de la cuenta en GitHub.
- Token de seguimiento y página de seguimiento.
- Panel del reclutador: listado por vacante con filtro por etapa, detalle, cambio de etapa y descarte con motivo.
- Dos puntos de extensión vacíos para F1 y F6 (sección 4).

## 3. Fuera del alcance

- El análisis de repos (RF-F1-01 a RF-F1-04) y relanzarlo.
- La verificación de propiedad de la cuenta (RF-F1-06, imprescindible desde el 19 nov, pero de la spec de F1).
- Calcular la puntuación (F3) y el filtro "cubre todos los obligatorios" (RF-F3-03).
- El borrador, la edición y la publicación de la retroalimentación (RF-F6-02 a RF-F6-04).
- Retirar o editar una postulación por parte del candidato.
- Recuperar un enlace de seguimiento perdido: el MVP no envía correos (Q4 y `docs/decisions.md`, 19 nov).
- Limitación de peticiones o captcha en el formulario público. Riesgo aceptado para esta spec (H-03); F1 tiene que resolverlo.
- Postulaciones de demo en el seed: llegan con la spec de F1.
- Cuentas de GitLab (v0.5): fuera del MVP. Volver a añadirlas está en `rf.md` §10.

**Regla de contrato (H-08):** nada que dependa de una spec futura entra en el contrato de esta. `fit_score`, `covers_all_required_skills`, el orden por puntuación, `analysis_status`, `analysis_error`, la retroalimentación y el perfil verificado se añadirán con F1, F3 y F6 como cambios aditivos, que no rompen el contrato. Lo aplazado está en la tabla "Cobertura y pendientes entre specs" de `specs/000-mvp/rf.md` (§10).

## 4. Puntos de extensión

Funciones que hoy no hacen nada y que las specs siguientes rellenan, igual que `on_requirements_changed` en la spec 001. Se llaman **después** de confirmar la transacción.

| Función | Cuándo se llama | La rellena |
|---|---|---|
| `on_application_created(application_id)` | Tras crear una postulación con cuenta de GitHub | F1: lanza el análisis en segundo plano |
| `on_application_rejected(application_id)` | Tras descartar | F6: genera el borrador de retroalimentación |
| `on_requirements_changed(job_opening_id)` | Ya existe (spec 001) | Nadie: los requisitos solo se editan en `draft`, sin postulaciones, así que F3 no necesita recalcular (spec 004, Q-04) |

**Si un punto de extensión falla** después del commit, la API responde igualmente con éxito (`201` al crear, `200` al descartar) y registra el error en el log, sin datos del candidato. La operación ya está guardada: un `500` haría creer que falló y, al crear, el candidato perdería su token (H-01). Una postulación que se queda en `pending` por este motivo la analizará F1 al desplegarse (`rf.md` §10).

## 5. Convenciones

- Mismas convenciones que la spec 001 (§4): prioridad I/D, identificadores en inglés, ningún texto visible en el código, criterios EARS con sujeto explícito y verbo "debe".
- Criterios: `CA-B-07-NN`, `CA-B-08-NN`, `CA-B-09-NN`, `CA-F1-07-NN` y `CA-F6-01-NN`. Los criterios de API **continúan la numeración de 001**: `CA-API-21` en adelante, para que ningún identificador se repita.
- Valores de etapa: `received` / `in_review` / `interview` / `offer` / `rejected`. Motivos de descarte: `missing_required_skills` / `seniority_mismatch` / `position_filled` / `other`.

## 6. Integración con GitHub

### 6.1 Estructura (H-28)

- El `Protocol` `CodeHostVerifier` va en `app/core/ports.py`. Los servicios lo reciben a él, nunca la clase concreta.
- La implementación real va en `app/integrations/github.py`. Su interfaz se limita a lo que necesita esta spec: comprobar que un usuario existe y devolver su nombre canónico. F1 añade su propio puerto para leer repos.
- La API obtiene el verificador con la dependencia `get_code_host_verifier`. Los tests la sustituyen con `app.dependency_overrides` por un doble de `tests/fakes.py`, y los clientes reales se prueban con `httpx.MockTransport`. **Los tests nunca llaman a la red.**

### 6.2 Comprobación

- GitHub: `GET https://api.github.com/users/{username}` con `GITHUB_TOKEN`.
- Se guarda el nombre de usuario **tal como lo devuelve la API** (`login`), para corregir mayúsculas y minúsculas.
- No se siguen redirecciones (comportamiento por defecto de `httpx`).

### 6.3 Respuestas del proveedor (H-06, H-13)

Tabla cerrada: lo no previsto cuenta como `unavailable`. Ningún log incluye el usuario, solo el proveedor y el código HTTP.

| Respuesta | Resultado | Log |
|---|---|---|
| `200` y `type: "User"` | Válido | — |
| `200` y `type: "Organization"` | `account_is_organization` | — |
| `404` | `user_not_found` | — |
| `403` o `429` con `x-ratelimit-remaining: 0` o `Retry-After` | `unavailable` | WARNING |
| `401` (token inválido o caducado) | `unavailable` | **ERROR** "GITHUB_TOKEN rechazado" |
| `5xx`, timeout o error de red | `unavailable` | WARNING |
| Cualquier otra (`3xx`, otros `4xx`, JSON inesperado) | `unavailable` | ERROR con el código HTTP |

### 6.4 Resultado (H-12)

| Resultado de la comprobación | Respuesta |
|---|---|
| Válida | Se crea la postulación (`201`) |
| `user_not_found` o `account_is_organization` | `422 invalid_code_host_accounts` con el motivo en `fields.github_username` |
| `unavailable` | `503 code_host_unavailable` con `fields.github_username` |

En ningún caso se guarda nada si la cuenta no es válida.

### 6.5 Plazo (H-14)

- La comprobación va dentro de `asyncio.timeout(CODE_HOST_VERIFY_TIMEOUT_SECONDS)` (biblioteca estándar). Si no termina a tiempo, cuenta como `unavailable`. El timeout de `httpx` se fija con el mismo valor como segunda barrera.
- Hasta la v0.4 había un plazo común para dos comprobaciones en paralelo, para no perder un resultado de GitHub ya recibido mientras GitLab no respondía. Con una sola cuenta ya no hace falta.
- Por defecto, 1,5 s. Presupuesto en producción: unos 180 ms de validaciones en la base, 1,5 s como máximo de comprobación externa y unos 180 ms de inserción, unos 1,9 s en total, dentro de los 2 s de RNF-BE-10. **Si la base va lenta, el plazo se baja, no se sube.**

### 6.6 Configuración (H-04)

| Variable | Obligatoria | Uso |
|---|---|---|
| `GITHUB_TOKEN` | **Sí** | Token *fine-grained* con acceso solo a repos públicos (*Public repositories*, sin permisos añadidos), creado desde la cuenta personal de un miembro del equipo. GitHub no ofrece una clave de API para proyectos, y sin token el límite es de 60 peticiones/h por IP. El token identifica a la plataforma ante GitHub (5000 peticiones/h) y solo lee lo que ya es público: no da acceso a nada privado del candidato ni de quien lo crea. Si falta o está vacío, la comprobación de GitHub cuenta como `unavailable` (→ `503 code_host_unavailable`) y se registra un ERROR "GITHUB_TOKEN no configurado" |
| `CODE_HOST_VERIFY_TIMEOUT_SECONDS` | No | Por defecto `1.5` |

Se documentan en `.env.example` sin valores. Los tests no necesitan `GITHUB_TOKEN`, porque usan el doble. `docker-compose.yml` pasa `GITHUB_TOKEN` al servicio `api` (plan B, RNF-BE-27).

**Por qué `503` y no `RuntimeError` como `DATABASE_URL`:** sin base no funciona nada y `smoke-prod` lo detecta. Sin token, en cambio, solo fallan las postulaciones con GitHub, el pipeline no lo ve y el primero en notarlo sería un candidato. Con `503`, el formulario conserva lo que escribió (§13.1), y el ERROR del log lo distingue de una caída de GitHub. Limitación aceptada: `smoke-prod` no lo detecta; hay que comprobar la variable en FastAPI Cloud antes de la demo.

## 7. Token de seguimiento (RNF-BE-05)

- Se genera con `secrets.token_urlsafe(32)` (256 bits). Se guarda solo `sha256(token)` en hex en `tracking_token_hash`.
- Se devuelve **una sola vez**, en la respuesta de crear la postulación. No hay forma de volver a obtenerlo.
- Viaja en la cabecera `X-Tracking-Token`, nunca en la ruta ni en la query de la API, para que no quede en los logs de acceso. `X-Tracking-Token` se añade a las cabeceras permitidas de CORS (`app/cors.py`, RNF-BE-02).
- **No se valida su formato**, igual que el token de sesión de 001 (H-21): sin cabecera o vacía → `404`; cualquier otro valor se convierte en hash y se busca, y si no aparece → el mismo `404`.
- En el frontend, el enlace es `https://<frontend>/tracking#<token>`: ruta en inglés y sin prefijo de idioma, como el resto del router (H-20), con el token en el **fragmento**, que el navegador no envía al servidor ni en el `Referer`.
- Las respuestas que contienen o usan el token llevan `Cache-Control: no-store`.

## 8. Etapas (RF-B-09)

```
received → in_review → interview → offer
    └──────────┴───────────┴─────────┴──→ rejected   (solo con /reject)
```

| Regla | Error |
|---|---|
| `/stage` solo acepta `in_review`, `interview` u `offer` | `422 validation_error` (`rejected` va por `/reject`) |
| Solo se avanza: se pueden saltar etapas, pero no retroceder ni repetir la actual | `409 invalid_stage_transition` |
| Una postulación `rejected` no cambia de etapa ni se vuelve a descartar | `409 invalid_stage_transition` |
| Se puede descartar desde cualquier etapa activa, `offer` incluida | — |
| Las postulaciones de una vacante `closed` se siguen gestionando | — (RF-B-04 las conserva) |

- **Concurrencia (H-02):** `/stage` y `/reject` leen la postulación con `SELECT … FOR UPDATE`, el mismo patrón que publicar y cerrar vacantes en 001 (`app/repositories/job_openings.py`), validan la transición contra la etapa leída y guardan. La segunda petición simultánea espera, ve la etapa ya cambiada y recibe `409`.
- Descartar fija en la misma operación `stage = rejected`, `rejection_reasons`, `rejection_internal_note` y `rejected_at` (reloj de la base; añadido por la spec 005), y después llama a `on_application_rejected`.
- No se guarda historial de etapas (decisión del 13 nov). `updated_at` se actualiza solo en cada cambio (`onupdate` de `TimestampMixin`).
- Retroceder una etapa entre etapas activas queda para después del MVP (`rf.md` §10).

### 8.1 Etapa visible para el candidato (H-05)

El candidato ve tres valores, que calcula la función pura `candidate_visible_stage(application)` del servicio:

| Etapa real | Lo que ve el candidato |
|---|---|
| `received` | `received` |
| `in_review`, `interview`, `offer` | `in_review` |
| `rejected` con la retroalimentación sin publicar (`feedback_published_at` es `NULL`) | `in_review` |
| `rejected` con la retroalimentación publicada | `rejected` |

Cualquier etapa activa se ve igual, así que el descarte no se nota antes de que llegue la explicación. En esta spec la retroalimentación nunca está publicada, así que un candidato descartado ve `in_review` hasta que llegue F6.

## 9. API

Prefijo `/v1`, como en la spec 001 (el frontend llama a `/api/v1/…` y el proxy quita `/api`). Mismas reglas que 001: esquemas Pydantic en `/openapi.json` (RNF-BE-21), errores `{"code", "message", "fields"?}` con `fields` = `{campo: [motivos]}` (RNF-BE-22) y paginación `{items, total, page, page_size}` con `page_size` de 1 a 50 (RNF-BE-13).

### 9.1 Públicos (sin autenticación)

| Método y ruta | Qué hace | Requisito |
|---|---|---|
| `POST /v1/job-openings/{id}/applications` | Crea la postulación. `201` con el token de seguimiento | RF-B-07, RF-F1-07 |
| `GET /v1/applications/tracking` | Seguimiento con la cabecera `X-Tracking-Token` | RF-B-08 |

Cuerpo de `POST /v1/job-openings/{id}/applications`:
```json
{
  "candidate_name": "Laura Pérez",
  "candidate_email": "laura@example.com",
  "github_username": "laura-dev",
  "declared_skill_ids": ["<uuid>"],
  "preferred_language": "es",
  "repo_analysis_consent": true
}
```

Respuesta `201`, con `Cache-Control: no-store`:
```json
{
  "application_id": "<uuid>",
  "tracking_token": "<token>",
  "job_opening": {"id": "<uuid>", "title": "Backend Python semi-senior"}
}
```

Al crear:
- `stage = received`; `candidate_email` sin espacios y en minúsculas.
- `analysis_status = pending` si hay cuenta de GitHub; `not_applicable` si no la hay (lo exige el `CHECK`). La columna se rellena aunque no salga en el contrato.
- `repo_analysis_consent = false` si no hay cuenta, aunque el cliente envíe `true`.
- Cada habilidad declarada es una fila de `skill_evidence` con `source = declared` y sin datos de repo.
- Postulación y habilidades declaradas se guardan en **una sola transacción**. Después se llama a `on_application_created` si hay cuenta (sección 4).

Respuesta de `GET /v1/applications/tracking`, con `Cache-Control: no-store`:
```json
{
  "job_opening": {"id": "<uuid>", "title": "…", "status": "published"},
  "applied_at": "2026-11-20T15:00:00Z",
  "stage": "in_review",
  "declared_skills": [{"slug": "docker", "name": "Docker"}]
}
```

- `stage` es la etapa visible (sección 8.1).
- **No incluye** nombre, email ni el usuario de GitHub (H-16): si el enlace se filtra, no revela quién se postuló. Tampoco `preferred_language` (solo lo usará F6), ni motivos, nota interna o puntuación (RF-B-08).

### 9.2 Reclutador (requieren sesión; sin ella, `401 authentication_required`)

| Método y ruta | Qué hace | Requisito |
|---|---|---|
| `GET /v1/recruiter/job-openings/{id}/applications` | Postulaciones de una vacante, en cualquier estado de la vacante. Paginado | RF-B-09 |
| `GET /v1/recruiter/applications/{id}` | Detalle de una postulación | RF-B-09 |
| `POST /v1/recruiter/applications/{id}/stage` | Cambia la etapa. Cuerpo: `{"stage": "interview"}`. Devuelve el detalle | RF-B-09, RF-F3-04 |
| `POST /v1/recruiter/applications/{id}/reject` | Descarta con motivo. Cuerpo: `{"reasons": [...], "internal_note": "…"}`. Devuelve el detalle | RF-B-09, RF-F6-01 |

`GET /v1/recruiter/job-openings/{id}/applications`:
- Cada elemento: `id`, `candidate_name`, `created_at`, `stage`, `github_username`. Sin email.
- Orden fijo: más reciente primero (`created_at DESC`), como el listado de vacantes. No hay parámetro `sort`; F3 lo añadirá con el orden por puntuación.
- Filtro opcional `stage`, declarado como el filtro `status` del panel de vacantes (`Annotated[Stage | None, Query(...)]`). Un valor desconocido → `422 validation_error`.
- Vacante inexistente → `404 job_opening_not_found`. Una vacante `draft` responde `200` con `items: []`.

`GET /v1/recruiter/applications/{id}` devuelve: `id`, `job_opening` (`id`, `title`, `status`), `candidate_name`, `candidate_email`, `github_username`, `repo_analysis_consent`, `preferred_language`, `stage` (la real), `declared_skills` (`slug`, `name`), `rejection_reasons`, `rejection_internal_note`, `created_at` y `updated_at`.

## 10. Reglas de validación

### 10.1 Formato de las entradas (H-22, H-24)

Se reutilizan los tipos de `app/schemas/` de la spec 001. El cuerpo lleva `extra="forbid"`: un campo desconocido → `422 validation_error`, también `gitlab_username` desde la v0.5.

| Entrada | Regla |
|---|---|
| `candidate_name` | Como `Title` de 001: se quitan los espacios de los extremos, 1–100 caracteres, sin carácter nulo y sin etiquetas HTML (`html_not_allowed`) |
| `candidate_email` | Email válido (`EmailStr`), ≤ 254; se guarda sin espacios y en minúsculas |
| `github_username` | 1–39 caracteres de `[A-Za-z0-9-]`. GitHub decide si existe |
| Usuario vacío (`""`) | Cuenta como `null`, con el mismo mecanismo que `Location` en 001 |
| `declared_skill_ids` | Opcional, por defecto `[]`. `null` → `validation_error`. Un elemento que no es UUID → `validation_error` |
| `preferred_language` | `es` o `en` |
| `repo_analysis_consent` | Opcional, por defecto `false` |
| `internal_note` | Como `Location` de 001: vacía o solo espacios → `NULL`; ≤ 2000, sin carácter nulo y sin HTML |
| `reasons` | Lista de valores del enum, sin repetir. Vacía → `422 rejection_reason_required`; valor desconocido o repetido → `422 validation_error` |

Caracteres de control: solo se rechaza `\x00`, como en 001.

### 10.2 Postularse: orden de las comprobaciones (H-23)

Mismo orden que `update` en 001: primero el recurso, luego su estado y después las reglas del cuerpo. La llamada externa va la última, para no gastar peticiones en un formulario que ya es inválido.

| # | Comprobación | Error |
|---|---|---|
| 1 | Formato de las entradas (Pydantic, §10.1) | `422 validation_error` |
| 2 | Vacante inexistente, en `draft` o con id que no es UUID | `404 job_opening_not_found` |
| 3 | Vacante `closed` | `409 job_opening_not_accepting_applications` |
| 4 | Ni cuenta ni habilidad declarada | `422 application_requires_evidence_source` |
| 4 | Cuenta sin `repo_analysis_consent = true` | `422 repo_analysis_consent_required` |
| 5 | Ya hay una postulación con ese email en esa vacante | `409 application_already_exists` |
| 6 | Habilidades declaradas: más de 15, repetidas o inexistentes | `422 invalid_declared_skills` |
| 7 | GitHub (§6.3 y §6.4) | `422 invalid_code_host_accounts` o `503 code_host_unavailable` |

- Con el cuerpo inválido y la vacante inexistente, la respuesta es `422`: FastAPI valida el cuerpo antes del servicio, igual que en 001.
- Si dos peticiones con el mismo email llegan a la vez, la restricción `uq_applications_job_opening_id_candidate_email` es la última barrera: su `IntegrityError` se traduce a `409 application_already_exists`, nunca a `500`.

### 10.3 Forma de los errores con varios motivos (H-11)

Mismo patrón que `invalid_job_requirements` en 001: un código principal y todos los motivos acumulados en `fields`, para que el candidato vea todos los errores a la vez.

```json
{"code": "invalid_declared_skills",
 "fields": {"declared_skill_ids": ["duplicate_skill", "unknown_skill"],
            "unknown_skill_ids": ["<uuid>"]}}

{"code": "invalid_code_host_accounts",
 "fields": {"github_username": ["account_is_organization"]}}

{"code": "code_host_unavailable",
 "fields": {"github_username": ["unavailable"]}}
```

- Motivos de `declared_skill_ids`: `too_many_declared_skills`, `duplicate_skill`, `unknown_skill`.
- Motivos de la cuenta: `user_not_found`, `account_is_organization`, `unavailable`.

### 10.4 Seguimiento

| Regla | Error |
|---|---|
| Sin cabecera, vacía o con un token que no coincide con ningún hash | `404 application_not_found`, siempre igual (RNF-BE-05) |

### 10.5 Reclutador

Orden: formato del cuerpo → postulación con `FOR UPDATE` → transición.

| Regla | Error |
|---|---|
| Postulación inexistente o id que no es UUID | `404 application_not_found` |
| Formato del cuerpo (§10.1) | `422` con su código |
| Transición no permitida (§8) | `409 invalid_stage_transition` |

Las reglas de negocio viven en `app/services/applications.py`, no en los routers, para probarlas sin HTTP (igual que en 001).

## 11. Códigos de error

| Código | HTTP | Cuándo |
|---|---|---|
| `validation_error` | 422 | Formato de las entradas; etapa o filtro desconocidos |
| `html_not_allowed` | 422 | HTML en `candidate_name` o `internal_note` |
| `application_requires_evidence_source` | 422 | Ni cuenta ni habilidad declarada |
| `repo_analysis_consent_required` | 422 | Cuenta sin consentimiento |
| `invalid_declared_skills` | 422 | Habilidades declaradas inválidas (§10.3) |
| `invalid_code_host_accounts` | 422 | Cuenta inválida (§6.4) |
| `rejection_reason_required` | 422 | Descarte sin motivos |
| `job_opening_not_found` | 404 | Vacante inexistente o en borrador |
| `application_not_found` | 404 | Postulación inexistente o token de seguimiento inválido |
| `job_opening_not_accepting_applications` | 409 | Vacante cerrada |
| `application_already_exists` | 409 | Email ya postulado a esa vacante |
| `invalid_stage_transition` | 409 | Transición de etapa no permitida o simultánea |
| `authentication_required` | 401 | Ruta de reclutador sin sesión (001) |
| `code_host_unavailable` | 503 | No se pudo comprobar la cuenta (§6.4) |

Cada código, y cada motivo de `fields`, tiene su texto en español e inglés en el frontend (constitución IX).

## 12. Privacidad y logs (RNF-BE-29, H-26)

- Nunca se registran el token de seguimiento, el email, el nombre, el usuario de GitHub ni la nota interna.
- La línea de log por petición (método, ruta, estado, duración) no incluye cabeceras, así que `X-Tracking-Token` no aparece.
- **El engine usa `hide_parameters=True` y además borra el DETAIL de los errores del driver** (`app/db/session.py`): Postgres pone en él la fila completa en los CHECK y NOT NULL violados. Las trazas muestran el SQL y el nombre de la restricción, pero no los valores. Sin esto, un error al insertar dejaría el email y el nombre en los logs de FastAPI Cloud.
- Las respuestas `422` solo devuelven códigos, nunca el valor enviado (`validation_fields`, como en 001).
- `rejection_internal_note` solo sale en las rutas de reclutador.

## 13. Interfaz (contrato mínimo para el frontend)

El detalle va en `specs/002-postulaciones/frontend/`.

### 13.1 Formulario de postulación (detalle de la vacante)

- Campos de §9.1, con las habilidades del catálogo (`GET /v1/skills`, máximo 15). El idioma preferido aparece marcado con el idioma activo de la interfaz y se puede cambiar (H-20).
- La casilla de consentimiento aparece solo cuando hay cuenta.
- **Antes de enviar**, el formulario comprueba que haya una cuenta o al menos una habilidad, y el consentimiento si hay cuenta, con los mismos códigos de error que la API. El backend sigue siendo quien decide (H-29).
- Cada código y cada motivo de `fields` se muestra junto a su campo (§10.3).
- Ante `503 code_host_unavailable`, el formulario **conserva lo que escribió el candidato** y le pide que lo intente de nuevo en unos minutos.
- Ante `409 application_already_exists`, explica que ya hay una postulación con ese email en esta vacante y que un enlace perdido no se puede recuperar (H-01).

### 13.2 Confirmación

Muestra el enlace de seguimiento con un botón para copiarlo y un aviso claro de que **no se podrá recuperar** si se pierde.

### 13.3 Seguimiento (`/tracking#<token>`)

- Lee el token del fragmento y lo envía en `X-Tracking-Token`. Muestra la vacante, la fecha, la etapa visible y las habilidades declaradas.
- El idioma es el de toda la app: el guardado en el dispositivo o, si no hay, español.
- Estados, como en 001 §10.6: sin fragmento → "enlace no válido", sin llamar a la API; `404` → "enlace no válido", **sin reintento**; error de red o `5xx` → error con reintento.
- `frontend/public/_headers` sirve `/tracking` con `Referrer-Policy: no-referrer` (RNF-FE-10) y `X-Robots-Tag: noindex` (RNF-FE-11).

### 13.4 Panel del reclutador

- Lista de postulaciones por vacante, de la más reciente a la más antigua, con filtro por etapa. Ese es el orden por defecto de la API; desde la spec 004, el panel abre la lista ordenada por encaje (`sort=best_fit`, Q-05).
- Detalle de la postulación.
- Botones para avanzar de etapa. Si el cambio salta etapas (p. ej. `received` → `offer`), pide confirmación; avanzar una sola etapa, no (H-19).
- Diálogo de descarte con los motivos y la nota interna, que avisa de que la acción no se puede deshacer.

## 14. Criterios de aceptación

Cada criterio tiene al menos un test (constitución VII, RNF-BE-19), con el id en su nombre o en su docstring. Los tests de API usan la base de test con las migraciones aplicadas y el doble del verificador.

### RF-B-07 · Postularse a una vacante · I

**Por qué:** es la puerta de entrada del candidato y la primera prueba de la tesis "contratar por evidencia": la cuenta indicada tiene que existir de verdad.

- CA-B-07-01 · Cuando un candidato envía una postulación válida a una vacante publicada, la API debe crearla con `stage = received`, responder `201` con el token de seguimiento y guardar solo el hash del token.
- CA-B-07-02 · Si el candidato no indica ninguna cuenta ni ninguna habilidad declarada, entonces la API debe responder `422 application_requires_evidence_source` y la interfaz no debe enviar el formulario.
- CA-B-07-03 · Si el candidato indica una cuenta sin aceptar el análisis de sus repos, entonces la API debe responder `422 repo_analysis_consent_required`.
- CA-B-07-04 · Cuando el candidato indica una cuenta, el sistema debe comprobar en GitHub que existe y debe guardar el nombre de usuario con las mayúsculas que devuelve la API.
- CA-B-07-05 · Si la cuenta de GitHub es una organización, entonces la API debe responder `422 invalid_code_host_accounts` con `account_is_organization` en `fields.github_username`.
- CA-B-07-06 · *Eliminado en la v0.5:* con una sola cuenta no puede haber una inválida y otra sin comprobar.
- CA-B-07-07 · Si la cuenta no se pudo comprobar, entonces la API debe responder `503 code_host_unavailable` con `fields.github_username` y no debe guardar nada.
- CA-B-07-08 · Si la comprobación externa no termina en `CODE_HOST_VERIFY_TIMEOUT_SECONDS`, entonces el sistema debe cortarla y tratarla como `unavailable`.
- CA-B-07-09 · Si ya existe una postulación con el mismo email (sin distinguir mayúsculas) en la misma vacante, entonces la API debe responder `409 application_already_exists`, también cuando dos peticiones llegan a la vez.
- CA-B-07-10 · Si alguna comprobación de los pasos 1 a 6 de §10.2 falla, entonces el sistema no debe llamar a GitHub.
- CA-B-07-11 · Cuando se crea una postulación con cuenta, el sistema debe llamar a `on_application_created` después del commit; sin cuenta, no debe llamarlo.
- CA-B-07-12 · Si `on_application_created` falla después del commit, entonces la API debe responder igualmente `201` con el token y registrar el error sin datos del candidato.
- CA-B-07-13 · Cuando la API crea una postulación, la interfaz debe mostrar el enlace de seguimiento con un botón para copiarlo y el aviso de que no se puede recuperar.
- CA-B-07-14 · Si la API responde `503 code_host_unavailable`, entonces el formulario debe conservar los datos escritos.

### RF-B-08 · Seguimiento de la postulación · I

**Por qué:** el candidato no tiene cuenta (D2); el enlace es su única forma de saber en qué punto está, y tiene que protegerle aunque se filtre.

- CA-B-08-01 · Cuando se consulta el seguimiento con un token válido, la API debe responder `200` con la vacante, la fecha, la etapa visible y las habilidades declaradas, y con `Cache-Control: no-store`.
- CA-B-08-02 · La respuesta del seguimiento no debe incluir nombre, email, el usuario de GitHub, idioma preferido, motivos de descarte, nota interna ni puntuación.
- CA-B-08-03 · Si falta la cabecera, está vacía o el token no existe (cadena corta, 500 caracteres o caracteres no válidos), entonces la API debe responder siempre el mismo `404 application_not_found`.
- CA-B-08-04 · La función `candidate_visible_stage` debe devolver `received` para `received`, `in_review` para cualquier etapa activa y para un descarte sin retroalimentación publicada, y `rejected` solo con la retroalimentación publicada.
- CA-B-08-05 · Cuando un origen de `CORS_ORIGINS` hace el *preflight*, la API debe permitir la cabecera `X-Tracking-Token`.
- CA-B-08-06 · Si la URL de seguimiento no tiene fragmento o la API responde `404`, entonces la interfaz debe mostrar "enlace no válido" sin opción de reintento.
- CA-B-08-07 · La página `/tracking` debe servirse con `Referrer-Policy: no-referrer` y `X-Robots-Tag: noindex`.

### RF-B-09 · Gestionar las postulaciones de una vacante · I

**Por qué:** la puntuación ordena, pero la decisión es humana (RF-F3-04, constitución IV); el reclutador necesita mover y filtrar candidatos sin que el sistema lo haga por él.

- CA-B-09-01 · El panel debe listar solo las postulaciones de la vacante pedida, paginadas. Cuando la petición no trae `sort`, la API debe ordenarlas de la más reciente a la más antigua (spec 004, Q-05).
- CA-B-09-02 · Cuando el reclutador filtra por etapa, el panel debe mostrar solo las postulaciones de esa etapa.
- CA-B-09-03 · Cuando el reclutador avanza una postulación, aunque salte etapas, la API debe responder `200` con el detalle actualizado y un `updated_at` posterior a `created_at`.
- CA-B-09-04 · Si el reclutador intenta retroceder, repetir la etapa actual, mover una postulación descartada o enviar `rejected` a `/stage`, entonces la API debe responder su error (§8).
- CA-B-09-05 · Si dos peticiones cambian a la vez la etapa de la misma postulación, entonces la API debe responder `200` a una y `409 invalid_stage_transition` a la otra, nunca `500`.
- CA-B-09-06 · Mientras la vacante esté `closed`, el sistema debe permitir listar, avanzar y descartar sus postulaciones.
- CA-B-09-07 · Cuando el cambio de etapa salta etapas, la interfaz debe pedir confirmación.

### RF-F1-07 · Habilidades declaradas · I (solo guardarlas)

**Por qué:** los candidatos sin código público no quedan fuera; sus habilidades declaradas cuentan, con menos peso, en el matching de F3.

- CA-F1-07-01 · Cuando el candidato se postula solo con habilidades declaradas, el sistema debe guardar una fila `skill_evidence` con `source = declared` por habilidad, `analysis_status = not_applicable` y `repo_analysis_consent = false`.
- CA-F1-07-02 · Si el candidato declara más de 15 habilidades, repite alguna o indica una inexistente, entonces la API debe responder `422 invalid_declared_skills` con todos los motivos y los ids desconocidos, y no debe guardar nada.

### RF-F6-01 · Motivo del descarte · I

**Por qué:** sin motivo no hay retroalimentación posible en F6, y la base lo exige (`CHECK`).

- CA-F6-01-01 · Cuando el reclutador descarta con uno o más motivos, el sistema debe guardar `stage = rejected`, los motivos y la nota interna, y después llamar a `on_application_rejected`.
- CA-F6-01-02 · Si el reclutador descarta sin motivos, entonces la API debe responder `422 rejection_reason_required`.
- CA-F6-01-03 · El diálogo de descarte debe avisar de que la acción no se puede deshacer.

### Criterios de API

Continúan la numeración de 001.

- CA-API-21 · Cuando el candidato se postula a una vacante `draft`, inexistente o con id no UUID, la API debe responder `404 job_opening_not_found`; cuando la vacante está `closed`, debe responder `409 job_opening_not_accepting_applications`.
- CA-API-22 · Cuando el candidato se postula con un email que ya usó en otra vacante, la API debe responder `201`.
- CA-API-23 · Cuando el cuerpo trae un formato inválido de §10.1 (nombre vacío o de 101 caracteres, HTML en el nombre, usuario con `/` o espacios, `declared_skill_ids: null`, elemento no UUID, campo desconocido, `gitlab_username`), la API debe responder `422` con su código, sin llamar al proveedor.
- CA-API-24 · Cuando el usuario llega como `""`, la API debe tratarlo como `null`, y debe guardar el email en minúsculas.
- CA-API-25 · Cuando la postulación trae cuenta y omite `repo_analysis_consent`, la API debe responder `422 repo_analysis_consent_required`; cuando no trae cuenta y envía `repo_analysis_consent: true`, debe responder `201` y guardar `false`.
- CA-API-26 · Cuando GitHub responde `401`, el sistema debe tratarlo como `unavailable` y escribir un log ERROR; con el límite agotado (`403` con `x-ratelimit-remaining: 0`), debe tratarlo como `unavailable`; y con una respuesta inesperada, como `unavailable` con un log ERROR que incluya el código HTTP. Se prueba con `MockTransport`.
- CA-API-27 · *Eliminado en la v0.5:* GitLab sale del MVP.
- CA-API-28 · Cuando se crea una postulación, la respuesta de la API debe llevar `Cache-Control: no-store`.
- CA-API-29 · Cuando el reclutador pide la lista de una vacante inexistente, la API debe responder `404 job_opening_not_found`; de una vacante `draft`, `200` con `items: []`; y con un filtro `stage` desconocido, `422`.
- CA-API-30 · Cuando el reclutador pide el detalle, la API debe incluir el email, las habilidades declaradas, los motivos y la nota interna; con una postulación inexistente o un id no UUID, debe responder `404 application_not_found`.
- CA-API-31 · Cuando el reclutador descarta dos veces, la API debe responder `409 invalid_stage_transition`; con un motivo desconocido o repetido, `422 validation_error`; con una `internal_note` de 2001 caracteres, `422`; y con una nota solo de espacios, debe guardar `NULL`.
- CA-API-32 · Cuando se llama sin sesión a cualquier ruta nueva de `/v1/recruiter/*`, la API debe responder `401` (se añaden al test parametrizado de 001).
- CA-API-33 · Los tests de las reglas de etapas deben probarlas en el servicio, sin HTTP.
- CA-API-34 · Cuando se crea con éxito, se responde `422`, el proveedor da `503`, el email está duplicado, se consulta el seguimiento o se descarta con nota, el sistema no debe dejar en el log (con `caplog` en DEBUG) ni el token, ni el email, ni el nombre, ni el usuario, ni la nota interna, y las respuestas `422` no deben devolver el valor enviado.
- CA-API-35 · Si el verificador tarda más que el plazo, entonces la API debe responder `503` al crear, en menos del plazo más un margen pequeño (se prueba con un verificador falso más lento).

## 15. Resolución de la revisión QA (ronda 1)

Resumen de los 30 hallazgos de `archive/findings-r1.md`, todos resueltos el 19 y 20 de noviembre.

| ID | Decisión | Dónde |
|---|---|---|
| H-01 | Sin correo en el MVP; un enlace perdido no se recupera. Si un punto de extensión falla tras el commit, se responde con éxito | §3, §4, §13.1 |
| H-02 | `SELECT … FOR UPDATE` en `/stage` y `/reject`, como en 001 | §8 |
| H-03 | Sin límite de peticiones en esta spec; riesgo aceptado y pendiente para F1 | §3 |
| H-04 | `GITHUB_TOKEN` obligatorio. Derivado: RF-F1-06 pasa a imprescindible | §6.6 |
| H-05 | El candidato ve tres etapas | §8.1 |
| H-06 | Organización de GitHub → `account_is_organization`; GitLab no activo → `user_not_found` | §6.3 |
| H-07 | `httpx` a producción; constitución 0.4 acepta MPL-2.0 sin modificar (`certifi`) | §16 |
| H-08 | Nada que dependa de una spec futura entra en el contrato | §3 |
| H-09 | El cambio de etapa y el filtro por etapa entran en la demo (paso 5) | §9.2 |
| H-10 | Glosario alineado con el código (`fit_score`, `running`); constitución 0.5 | — |
| H-11 | Errores con un código principal y motivos acumulados en `fields`, como en 001 | §10.3 |
| H-12 | El `422` gana al `503` si hay algo que corregir | §6.4 |
| H-13 | Tabla cerrada de respuestas del proveedor | §6.3 |
| H-14 | Plazo total con `asyncio.timeout` | §6.5 |
| H-15 | RNF-FE-10 y RNF-FE-11 en `rnf-frontend.md` | §13.3 |
| H-16 | El seguimiento no devuelve los usuarios | §9.1 |
| H-17 | D4 sigue pendiente para F1 | §3 |
| H-18 | `analysis_status` sale del contrato hasta F1 | §3, §9 |
| H-19 | Irreversible, con confirmación en el frontend | §8, §13.4 |
| H-20 | Ruta `/tracking#<token>`; idioma como el resto de la app | §7, §13 |
| H-21 | El token no se valida por formato, como en 001 | §7 |
| H-22 | Reglas de entrada de 001 reutilizadas | §10.1 |
| H-23 | Orden de comprobaciones de `update` en 001 | §10.2 |
| H-24 | Usuarios: solo longitud y caracteres; el proveedor decide | §10.1 |
| H-25 | `updated_at` automático; filtro `stage` como en 001; sin `sort` | §8, §9.2 |
| H-26 | `hide_parameters=True` y criterio de logs ampliado | §12 |
| H-27 | Criterios en EARS con identificador | §14 |
| H-28 | `Protocol` en `core/ports.py`, clientes en `app/integrations/`, dobles en `tests/fakes.py` | §6.1 |
| H-29 | Comprobaciones en el cliente, estados del seguimiento, mensaje del `409`; Aniel aprueba en el MR | §13 |
| H-30 | RF-B-07/08 de 001 pasan a RF-B-10/11; manda `rf.md` | §5 |

### Decisiones de producto previas (19 nov)

| # | Pregunta | Decisión |
|---|---|---|
| Q1 | ¿Qué pasa si GitHub/GitLab no responde al comprobar el usuario? | Se rechaza con `503` y no se guarda nada. Aceptarla solo aplaza el fallo al análisis de F1 |
| Q2 | ¿Cómo se mueven las etapas? | Solo hacia adelante; se pueden saltar etapas |
| Q3 | ¿El candidato ve `rejected` antes de que se publique la retroalimentación? | No; ampliado por H-05 a tres etapas visibles |
| Q4 | ¿Se puede recuperar un enlace perdido? | No en el MVP (H-01) |
| Q5 | ¿Dónde va el token en la URL del frontend? | En el fragmento: `/tracking#<token>` |
| Q6 | Email repetido en la misma vacante | `409 application_already_exists` explícito |

## 16. Dependencias y cambios en código existente

- **Datos:** `specs/000-mvp/data-model.md` (tablas `applications` y `skill_evidence`). Hasta la v0.4 no hacía falta ninguna migración. La v0.5 añade una: borra `gitlab_username`, reescribe los dos `CHECK` que la nombran para que solo miren `github_username` y quita `gitlab` del `CHECK` de `skill_evidence.provider` (`backend/plan.md` §16).
- **Spec 001:** vacantes publicadas, catálogo, sesión de reclutador, tipos de `app/schemas/` y el patrón de errores.
- **`httpx`** pasa de `dev` a `dependencies` en `pyproject.toml` (aprobado; constitución 0.4). `THIRD_PARTY.md` se actualiza: `httpx`, `httpcore` y `certifi` pasan a ser de ejecución, y la nota de `certifi` (MPL-2.0) deja de decir que no va en la imagen de la API. `email-validator` ya llega por `pydantic[email]`.
- **Código existente que se toca:**
  - `app/cors.py`: `X-Tracking-Token` en las cabeceras permitidas.
  - `app/db/session.py`: `hide_parameters=True` en `build_engine`.
  - Tres docstrings que citan RF-B-08 con el significado antiguo de 001 (ahora RF-B-11): `app/services/job_openings.py`, `app/schemas/job_openings.py` y `app/api/routers/recruiter_job_openings.py` (H-30).
- **Variables nuevas en `.env.example`:** `GITHUB_TOKEN`, `CODE_HOST_VERIFY_TIMEOUT_SECONDS` (§6.6). `GITLAB_BASE_URL` existió hasta la v0.4.

## 17. Rendimiento

- `POST /v1/job-openings/{id}/applications` ≤ 2 s en el servidor, comprobación externa incluida (RNF-BE-10). Presupuesto en §6.5; criterio CA-API-35.
- `GET /v1/applications/tracking` y `GET /v1/recruiter/job-openings/{id}/applications` ≤ 300 ms (RNF-BE-09). Habilidades declaradas y vacante con `selectinload`, sin N+1.
- Medición en producción con `Server-Timing`, como en 001 §12, con unas pocas postulaciones de prueba hechas con cuentas del equipo (RNF-BE-31).
