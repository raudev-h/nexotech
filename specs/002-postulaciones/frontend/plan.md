# Plan frontend · 002 Postulaciones

Versión 0.1 · 20 de noviembre de 2026 · Aniel
Ruta en el repo: `specs/002-postulaciones/frontend/plan.md`

Estado: **borrador para revisar**. No se escribe código hasta que se apruebe (constitución I).

Fuente: `specs/002-postulaciones/spec.md` (v0.4) y el contrato de `specs/002-postulaciones/backend/plan.md` §6. Precedencia: constitución → `docs/producto.md` y RNF → spec → este plan. Sigue los patrones del frontend de 001 (`specs/001-vacantes/frontend/plan.md`, D-FE-01 a D-FE-17), que se mantienen salvo que aquí se diga lo contrario.

## 1. Alcance

Interfaz de RF-B-07, RF-B-08, RF-B-09, RF-F1-07 (solo elegir las habilidades declaradas) y RF-F6-01 (motivos del descarte):

- Formulario público de postulación en el detalle de la vacante y confirmación con el enlace de seguimiento (spec §13.1, §13.2).
- Página pública de seguimiento `/tracking#<token>` (§13.3).
- Panel del reclutador: listado por vacante con filtro por etapa, detalle, avance de etapa y descarte con motivo (§13.4).
- Cabeceras de `/tracking` (RNF-FE-10, RNF-FE-11).

**Criterios con parte de interfaz:** CA-B-07-02 (la parte "la interfaz no debe enviar"), CA-B-07-13, CA-B-07-14, CA-B-08-06, CA-B-08-07, CA-B-09-07 y CA-F6-01-03. Además, la interfaz **refleja** sin decidir nada los criterios de API que el usuario ve: los errores de CA-B-07-03 a 09, CA-B-08-01, CA-B-09-01 a 06 y CA-F6-01-01 y 02.

**Fuera** (spec §3 y regla H-08): puntuación, orden por puntuación, `analysis_status`, perfil verificado, retroalimentación, retirar o editar la postulación, recuperar un enlace perdido, captcha, y volver atrás de etapa. No se deja nada "preparado" para F1, F3 o F6 (constitución II).

## 2. Punto de partida

- Ya existen: router propio (`app/routes.ts`, `RouterProvider.tsx`), i18n propio con test de paridad (`features/i18n/dictionaryParity.test.ts`) y test de textos fijos (`noHardcodedText.test.ts`), cliente `lib/api/client.ts` con `ApiFailure` normalizado (`lib/api/errors.ts`), frontera `lib/api/wire.ts`, tipos generados (`types.gen.ts`, `npm run generate:api`), MSW (`test/msw/handlers.ts`, `state.ts`), primitivas (`Button`, `Field`, `FormError`, `ConfirmDialog`, `ErrorState`, `LoadingState`, `EmptyState`, `GlassPanel`, `PhotoScreen`, `StatusBadge`) y `SkillPicker` con búsqueda (`features/skills`).
- `types.gen.ts` **todavía no** incluye los endpoints de 002: llegan con las fases 2, 4 y 5 del backend (`backend/plan.md` §12).
- El router solo expone `pathname` y `search`, no el fragmento.
- No existe `frontend/public/_headers`.

## 3. Módulos

```text
src/
  app/
    routes.ts                        # + tracking, panelJobApplications, panelApplicationDetail
    AppRoutes.tsx                    # + las tres rutas
  components/ui/
    ConfirmDialog.tsx                # + children opcional y confirmVariant (D-FE-26)
  features/
    applications/                    # lado del candidato (público)
      applicationApi.ts              # createApplicationRequest, getTrackingRequest
      applicationValidation.ts       # validador puro (H-29)
      ApplicationSection.tsx         # máquina de estados: formulario → confirmación
      ApplicationForm.tsx
      ApplicationConfirmation.tsx    # enlace + copiar + aviso de que no se recupera
      trackingLink.ts                # buildTrackingLink, readTrackingToken (fragmento)
      TrackingPage.tsx
      candidateStageLabels.ts        # received / in_review / rejected → claves
    recruiter-applications/          # panel
      recruiterApplicationsApi.ts    # list, get, changeStage, reject
      stageTransitions.ts            # reachableStages, skipsStages (puros)
      stageFilterParams.ts           # ?stage= ↔ filtro
      ApplicationListPage.tsx
      ApplicationRow.tsx
      ApplicationDetailPage.tsx
      StageActions.tsx
      RejectDialog.tsx
      StageBadge.tsx
      stageLabels.ts                 # Stage y RejectionReason → claves
    public-jobs/
      PublicJobDetailPage.tsx        # + <ApplicationSection> si status = published
    job-postings/
      JobPostingDetailPage.tsx       # + enlace "Ver postulaciones" (published / closed)
  lib/api/
    errors.ts                        # + 10 códigos nuevos
    wire.ts                          # + mapeos de postulaciones
    types.gen.ts                     # regenerado
  locales/es.json, en.json           # + applications.*, tracking.*, recruiterApplications.*, errors.*, validation.*
  test/msw/handlers.ts, state.ts     # + endpoints de 002
public/
  _headers                           # /tracking: Referrer-Policy y X-Robots-Tag
```

| Módulo | Responsabilidad | RF / RNF |
|---|---|---|
| `features/applications` (formulario) | Campos de §9.1, selector de habilidades (máx. 15), idioma preferido marcado con el idioma activo, consentimiento solo con cuenta, comprobación previa (H-29), errores por campo, conservar lo escrito ante `503` | RF-B-07, RF-F1-07 |
| `features/applications` (confirmación) | Enlace `/tracking#<token>`, botón de copiar, aviso de que no se puede recuperar | RF-B-07 (CA-B-07-13) |
| `features/applications` (seguimiento) | Leer el token del fragmento, enviarlo en `X-Tracking-Token`, mostrar la vacante, la fecha, la etapa visible y las habilidades; estados de enlace no válido y de error con reintento | RF-B-08 |
| `features/recruiter-applications` | Listado paginado con filtro por etapa, detalle, avance de etapa con confirmación al saltar, descarte con motivos y nota | RF-B-09, RF-F6-01 |
| `public-jobs` → `applications` | El detalle público monta la sección de postulación. Dependencia en un solo sentido, como `job-postings` → `skills` | RF-B-07 |
| `lib/api` | Códigos nuevos, mapeo `snake_case` → dominio, alias de campos de `fields` | RNF-BE-21, RNF-BE-22 |
| `public/_headers` | Cabeceras de `/tracking` en Cloudflare Pages | RNF-FE-10, RNF-FE-11 |
| `locales` | Todo texto nuevo en los dos idiomas | RNF-FE-01, constitución IX |

Reglas de importación: `applications` y `recruiter-applications` no se importan entre sí. `public-jobs` puede importar `applications`, pero no al revés. El listado y el detalle de vacantes del panel solo **enlazan** a las rutas nuevas, sin importar el módulo.

## 4. Rutas

| Ruta | Pantalla | Acceso | RF |
|---|---|---|---|
| `/jobs/:id` | Detalle público + sección de postulación (solo `published`) | Pública | RF-B-07 |
| `/tracking` (token en `#`) | Seguimiento | Pública, `noindex` | RF-B-08 |
| `/panel/jobs/:id/applications?stage=` | Postulaciones de la vacante | Sesión | RF-B-09 |
| `/panel/applications/:id` | Detalle, etapa y descarte | Sesión | RF-B-09, RF-F6-01 |

- Con `closed`, el detalle público ya muestra el aviso de cerrada (001) y **no** muestra el formulario.
- `ProtectedRoute`, el `401` global y la caducidad de sesión de 001 se reutilizan sin cambios.
- El título de `/tracking` es genérico (`tracking.title`): nunca incluye el token ni la vacante, para que no quede en el historial con datos.

## 5. Contrato que consume

Endpoints de spec §9 y `backend/plan.md` §6. El frontend llama a `/api/v1/…`.

| Uso | Método y ruta | Notas del cliente |
|---|---|---|
| Postularse | `POST /v1/job-openings/{id}/applications` | Sin token de sesión. Respuesta `ApplicationCreated` |
| Seguimiento | `GET /v1/applications/tracking` | Cabecera `X-Tracking-Token`, nunca en la ruta ni en la query |
| Listado | `GET /v1/recruiter/job-openings/{id}/applications?stage&page&page_size` | `Page[ApplicationSummary]` |
| Detalle | `GET /v1/recruiter/applications/{id}` | `ApplicationDetail` |
| Etapa | `POST /v1/recruiter/applications/{id}/stage` | `{stage}`. Devuelve el detalle |
| Descarte | `POST /v1/recruiter/applications/{id}/reject` | `{reasons, internal_note}`. Devuelve el detalle |
| Catálogo | `GET /v1/skills` | Ya existe (`getSkillsRequest`) |

`request()` ya acepta `headers`, así que `X-Tracking-Token` no necesita cambios en `client.ts`. El `401` global solo se dispara con token de sesión (`client.ts:91`), así que el seguimiento no puede expulsar a nadie.

## 6. Modelo de datos del cliente

### 6.1 Tipos generados y de dominio

Se generan desde `openapi/openapi.json` (constitución XI). `wire.ts` sigue siendo la única frontera: traduce a nombres de dominio en `camelCase`.

| Tipo de dominio | Campos | Origen en el contrato |
|---|---|---|
| `Stage` | `received` / `in_review` / `interview` / `offer` / `rejected` | enum `Stage` |
| `CandidateVisibleStage` | `received` / `in_review` / `rejected` | enum de esquema (backend P-02/§6.3) |
| `RejectionReason` | `missing_required_skills` / `seniority_mismatch` / `position_filled` / `other` | enum |
| `PreferredLanguage` | `es` / `en` | enum; coincide con `Locale` |
| `ApplicationCreateRequest` | `candidateName`, `candidateEmail`, `githubUsername`, `declaredSkillIds`, `preferredLanguage`, `repoAnalysisConsent` | `ApplicationCreate` (sin GitLab desde la spec v0.5, T-FE-27.03) |
| `ApplicationCreated` | `applicationId`, `trackingToken`, `jobOpening {id, title}` | `ApplicationCreated` |
| `ApplicationTracking` | `jobOpening {id, title, status}`, `appliedAt`, `stage: CandidateVisibleStage`, `declaredSkills [{slug, name}]` | `ApplicationTracking` (la vacante es `TrackedJobOpening`) |
| `ApplicationSummary` | `id`, `candidateName`, `createdAt`, `stage`, `githubUsername` | `ApplicationSummary` |
| `ApplicationDetail` | lo de §9.2 de la spec: incluye email, idioma, consentimiento, habilidades, `rejectionReasons`, `rejectionInternalNote`, `createdAt`, `updatedAt` | `ApplicationDetail` |
| `ApplicationPage` | `items`, `page`, `pageSize`, `total` | `Page_ApplicationSummary_` |

`toWireApplicationCreate` envía los usuarios vacíos como `null` y `repo_analysis_consent: false` si no hay cuenta. No se envía nada que el formulario no muestre.

`FIELD_ALIASES` gana `candidate_name → candidateName`, `candidate_email → candidateEmail`, `github_username → githubUsername`, `declared_skill_ids → declaredSkillIds`, `internal_note → internalNote`. `fields.unknown_skill_ids` lleva UUIDs, no códigos: `errors.ts` lo guarda aparte (`unknownSkillIds`) para marcar esas habilidades en el selector, y nunca lo pasa por la traducción.

### 6.2 Modelos locales

| Modelo | Forma | Dónde | Por qué |
|---|---|---|---|
| `ApplicationFormState` | los campos de `ApplicationCreateRequest`, `submitting` | `ApplicationForm` (estado de React) | Formulario controlado. Al recibir `503` o error de red no se toca, y así se conservan los datos (CA-B-07-14) |
| `ApplicationSectionState` | `form` / `confirmed {trackingLink}` | `ApplicationSection` | Al confirmar se sustituye el formulario: no hay doble envío y el foco va al título de la confirmación |
| `TrackingState` | `invalidLink` / `loading` / `loaded` / `error {retry}` | `TrackingPage` | Los cuatro estados de §13.3 |
| `StageTransitionPlan` | `{target, skips: boolean}` | `stageTransitions.ts` | Decide qué botones mostrar y si piden confirmación (CA-B-09-07) |
| `RejectFormState` | `reasons: Set<RejectionReason>`, `internalNote` | `RejectDialog` | Motivos sin repetir por construcción |
| `ApplicationListFilter` | `stage?` | URL `?stage=` | Filtro compartible y que sobrevive a la recarga, como el filtro por estado del panel de vacantes |

### 6.3 Persistencia en el navegador

**Nada nuevo.** El token de seguimiento, el nombre, el email y la nota interna no se guardan en `localStorage` ni en `sessionStorage`. El idioma sigue en `nexotech.locale`. El token solo existe en la memoria de la confirmación y en el fragmento de la URL de `/tracking`.

### 6.4 Validación en el cliente (H-29)

La API decide. El cliente solo evita envíos que ya sabe que fallarán, **con los mismos códigos** que la API:

| Regla | Código | CA |
|---|---|---|
| Ni cuenta ni habilidad declarada | `application_requires_evidence_source` | CA-B-07-02 |
| Alguna cuenta sin consentimiento | `repo_analysis_consent_required` | CA-B-07-03 |
| Nombre vacío tras recortar, o más de 100 caracteres | `validation_error` en `candidateName` | CA-API-23 |
| Email vacío o con formato inválido (reutiliza la regla de `loginValidation.ts`) | `validation_error` en `candidateEmail` | — |
| Más de 15 habilidades: el selector no deja añadir la 16.ª | `too_many_declared_skills` | CA-F1-07-02 |
| Descarte sin motivos | `rejection_reason_required` | CA-F6-01-02 |
| Nota interna de más de 2000 caracteres (contador visible) | `validation_error` en `internalNote` | CA-API-31 |

El formato de los usuarios de GitHub y GitLab, el HTML y la existencia de las cuentas los decide la API; su `422` se pinta junto al campo.

## 7. Decisiones y alternativas descartadas

Se mantienen D-FE-01 a D-FE-17 de 001. Nuevas:

| ID | Decisión | Motivo | Alternativa descartada y por qué |
|---|---|---|---|
| D-FE-18 | Dos módulos: `applications` (candidato) y `recruiter-applications` (panel) | Separan lo público de lo autenticado, como `public-jobs` y `job-postings` en 001. Cada uno tiene su API, sus textos y sus tests | Un único `applications/` descartado: mezclaría pantallas sin sesión con pantallas de sesión, y un import descuidado llevaría `useAuth` a lo público |
| D-FE-19 | El formulario va **dentro** del detalle público (`ApplicationSection`), sin ruta propia | La spec lo pide así (§13.1, "detalle de la vacante"). El candidato ve los requisitos mientras elige sus habilidades | Ruta `/jobs/:id/apply` descartada: una pantalla y una carga más, y hay que volver a pedir la vacante |
| D-FE-20 | La confirmación sustituye al formulario en la misma página, sin navegar | El token vive solo en memoria y nunca pasa por la URL de la app ni por el historial | Navegar a `/jobs/:id/applied` con el token en el estado del router descartado: el estado del `history` persiste en el navegador y una recarga lo perdería igual |
| D-FE-21 | El token se lee de `window.location.hash` en `TrackingPage`, que escucha `hashchange`; el router no cambia | Solo una pantalla necesita el fragmento. Así no se toca el router, que usan todas las rutas | Añadir `hash` al contexto del router descartado: cambia una pieza común para un solo uso. Token en la query (`?t=`) descartado por la spec (§7): viajaría al servidor y al `Referer` |
| D-FE-22 | Copiar con `navigator.clipboard.writeText`. Si falla o no existe, se selecciona el enlace del campo de solo lectura y se pide copiarlo a mano. El resultado se anuncia en `aria-live` | API nativa: no hace falta ninguna dependencia, y el enlace siempre queda visible y seleccionable | Paquete tipo `copy-to-clipboard` descartado (constitución X). `document.execCommand('copy')` descartado: está obsoleto |
| D-FE-23 | Ante `503`, error de red o `409`, el formulario conserva lo escrito en memoria; no se guarda en el navegador | Cumple CA-B-07-14 sin guardar datos personales | Borrador en `sessionStorage` (como D-FE-13) descartado: guardaría nombre y email del candidato en un dispositivo que puede ser compartido, y la spec no lo pide |
| D-FE-24 | El listado del panel usa "Cargar más" (`page_size` 20) y filtro `?stage=` en la URL | Mismo patrón accesible que la landing (D-FE-11) y que el filtro del panel de vacantes. Una vacante puede llegar a unas 200 postulaciones | Pedir todas las páginas de golpe (como el listado de vacantes) descartado: hasta 4 peticiones de 50 por cada cambio de filtro, con más espera |
| D-FE-25 | El listado es una ruta propia, `/panel/jobs/:id/applications`, enlazada desde el detalle de la vacante (`published` o `closed`) | El detalle de la vacante ya es largo. Con ruta propia, el filtro va en la URL y se comparte | Incrustar la lista en `JobPostingDetailPage` descartado: mezcla dos responsabilidades y dos estados de carga en una pantalla |
| D-FE-26 | `ConfirmDialog` acepta `children` y `confirmVariant` (`danger` por defecto). El salto de etapa usa la variante primaria y `RejectDialog` lo reutiliza con los motivos y la nota dentro | Reutiliza el foco, `Esc` y la página inerte del `<dialog>` nativo, ya probados (`ConfirmDialog.test.tsx`) | Un segundo componente de diálogo descartado: duplica la lógica de foco y del `close` en StrictMode |
| D-FE-27 | Un botón por cada etapa a la que se puede llegar (`stageTransitions.reachableStages`). Avanzar una sola etapa se hace directo; saltar pide confirmación | Cumple §13.4 y CA-B-09-07 con una función pura que se prueba sin renderizar | Un desplegable de etapas descartado: oculta el salto y hace que pedir confirmación parezca arbitrario. Solo "siguiente etapa" descartado: la spec permite saltar |
| D-FE-28 | Sin estado optimista en etapa ni descarte: se muestra el detalle que devuelve la API. Un `409 invalid_stage_transition` recarga el detalle en su sitio y avisa | Mismo patrón que publicar y cerrar en 001 (`RELOAD_ON_ERROR`). Con dos reclutadores a la vez (CA-B-09-05), la pantalla nunca muestra una etapa falsa | UI optimista con *rollback* descartada: más estado, y el `409` es justo el caso en el que el *rollback* confunde |
| D-FE-29 | Etiquetas separadas para la etapa del candidato (`tracking.stage.*`) y la del reclutador (`recruiterApplications.stage.*`) | La etapa visible es otro concepto (§8.1): `in_review` agrupa tres etapas reales y se redacta para el candidato | Reutilizar las claves del panel descartado: el candidato leería "En revisión" con el tono del panel y cualquier cambio de texto afectaría a los dos |
| D-FE-30 | Los tipos se generan del `/openapi.json` real cuando el backend publique cada fase. Hasta entonces solo se hacen las piezas puras, los textos y `_headers` | Constitución XI. Evita repetir la reconciliación de la Fase 13 de 001 | Un `openapi.mock.json` como en 001 descartado: dos contratos que reconciliar después. Tipos a mano descartados por la constitución |
| D-FE-31 | `public/_headers` con un bloque `/tracking` | Es el mecanismo de Cloudflare Pages que cita RNF-FE-10/11. El token ya va en el fragmento; esto es la segunda barrera | `<meta name="referrer">` y `<meta name="robots">` inyectados por JS descartados: llegan tarde, porque los rastreadores y la primera petición ven el HTML antes del JS |
| D-FE-33 | **Sustituye a D-FE-30 mientras no haya backend (20 nov, autorizado por el equipo).** Contrato simulado aparte, `openapi/applications.mock.json`, escrito a partir de `backend/plan.md` §6, con sus tipos en `src/lib/api/applications.mock.gen.ts` (`npm run generate:api:mock`). Solo `wire.ts`, los dos clientes y MSW lo importan. La fase 27 de `tasks.md` lo sustituye por el `/openapi.json` real y lo borra (**retirado el 23 nov, T-FE-27.05**) | El backend de 002 aún no tiene endpoints y el frontend tenía que avanzar. Separarlo de `openapi.json` mantiene en verde el job `frontend-contract` y hace que la reconciliación sea cambiar un import y comparar dos archivos | Mezclar las rutas en `openapi/openapi.json` descartado: rompería el job de CI y escondería qué es real y qué inventado. Tipos a mano descartados por la constitución |
| D-FE-32 | La nota interna del descarte no se guarda si caduca la sesión | Es corta, y guardarla en `sessionStorage` dejaría un texto interno sobre un candidato en el navegador | Extender `editorDraftStorage` (D-FE-13) descartado: la spec no lo pide y amplía los datos personales guardados |

**Dependencias nuevas: ninguna.** Todo se cubre con React, `fetch`, `Intl`, `navigator.clipboard` y lo que ya está instalado.

### 7.1 Aprobación pendiente

| ID | Qué | Recomendación |
|---|---|---|
| A-FE-01 | **`frontend/nginx.conf`** (plan B, `docker compose up`): añadir `location = /tracking` con `Referrer-Policy: no-referrer` y `X-Robots-Tag: noindex`. `_headers` solo lo lee Cloudflare. Es configuración de despliegue, así que `docs/AGENTS.md` pide preguntar antes | **Aprobada y hecha (20 nov)** en T-FE-19.09: son 4 líneas, y sin ellas la segunda barrera de RNF-FE-10/11 desaparece en el plan B |

## 8. Textos y errores

Espacios de nombres nuevos: `applications.*` (formulario y confirmación), `tracking.*`, `recruiterApplications.*` (etapas, motivos, acciones, diálogos). `errors.*` y `validation.*` crecen. La paridad y la ausencia de textos fijos ya las comprueban `dictionaryParity.test.ts` y `noHardcodedText.test.ts`.

| `code` | Dónde se ve | Comportamiento |
|---|---|---|
| `application_requires_evidence_source` | Encima de cuentas y habilidades | Sin envío si lo detecta el cliente |
| `repo_analysis_consent_required` | En la casilla de consentimiento | Ídem |
| `invalid_declared_skills` + `too_many_declared_skills` / `duplicate_skill` / `unknown_skill` | En el selector; se marcan los ids desconocidos | — |
| `invalid_code_host_accounts` + `user_not_found` / `account_is_organization` / `unavailable` | En cada campo de usuario | Todos los motivos a la vez (§10.3) |
| `code_host_unavailable` | Arriba del formulario | Datos conservados; pide intentarlo en unos minutos |
| `application_already_exists` | Arriba del formulario | Explica que ya hay una postulación con ese email y que un enlace perdido no se recupera (H-01) |
| `job_opening_not_accepting_applications` | Arriba del formulario | La vacante se cerró mientras se rellenaba |
| `job_opening_not_found` | Arriba del formulario | Ya existe (001) |
| `application_not_found` | Seguimiento: "enlace no válido" sin reintento. Panel: no encontrada | — |
| `invalid_stage_transition` | Detalle del panel | Recarga en su sitio y avisa (D-FE-28) |
| `rejection_reason_required` | En el diálogo de descarte | Sin envío si lo detecta el cliente |
| `duplicate_value` (en `reasons`, backend P-07) | En el diálogo | En la práctica no ocurre porque los motivos van en un `Set`, pero tiene su texto |

Los 10 códigos nuevos se añaden a `API_ERROR_CODES`. `ERROR_MESSAGE_KEYS` es un `Record` sobre ese tipo, así que el build falla si alguno queda sin texto. Fechas (`appliedAt`, `createdAt`, `updatedAt`) con `Intl` (`features/i18n/format.ts`). Nombres, notas y nombres de habilidades no se traducen.

## 9. Estrategia de tests

Mismas capas y herramientas que 001 §8 (Vitest, Testing Library, `user-event`, MSW, sin red real, sin E2E: D-FE-17). Cada test lleva el id del CA en el nombre. Consultas por rol y etiqueta.

### 9.1 Unidad pura

| Módulo | Casos |
|---|---|
| `applicationValidation.ts` | Cada fila de §6.4; los usuarios vacíos cuentan como ausentes; el consentimiento solo se exige con cuenta |
| `stageTransitions.ts` | `reachableStages` para cada etapa (`rejected` → ninguna; `offer` → ninguna); `skipsStages(received, offer)` = sí, `(received, in_review)` = no |
| `trackingLink.ts` | `buildTrackingLink` = `origin + /tracking# + token`; `readTrackingToken` con `''`, `'#'` y un token real |
| `wire.ts` | Mapeo de cada tipo; `toWireApplicationCreate` con usuarios vacíos y sin cuentas; alias de `fields`; `unknown_skill_ids` aparte |
| `errors.ts` | Los 10 códigos nuevos dejan de ser `unknown` |
| `stageFilterParams.ts` | Ida y vuelta; un `?stage=` desconocido se ignora |

### 9.2 Componente e integración (MSW)

| CA | Test |
|---|---|
| CA-B-07-02 | Sin cuenta ni habilidad, enviar muestra `application_requires_evidence_source` y **MSW no recibe ninguna petición** |
| CA-B-07-03 | Usuario escrito sin consentimiento → error en la casilla, sin petición; la casilla no aparece sin cuenta |
| CA-B-07-05/06 | `422 invalid_code_host_accounts` → cada motivo junto a su campo, `unavailable` incluido |
| CA-B-07-07, CA-B-07-14 | `503` y error de red → mensaje, y **todos** los valores (nombre, email, usuarios, habilidades, idioma, consentimiento) siguen en el formulario |
| CA-B-07-09 | `409 application_already_exists` → texto de enlace irrecuperable |
| CA-F1-07-02 | El selector no deja pasar de 15; `422 invalid_declared_skills` marca los desconocidos |
| CA-B-07-13 | `201` → confirmación con el enlace `/tracking#<token>`, botón que llama a `clipboard.writeText` (simulado) y anuncia el resultado, aviso de que no se recupera; el foco va al título |
| Privacidad | Tras `201`, el token no está en `localStorage`, `sessionStorage`, `location` ni `document.title`. El idioma preferido sale marcado con el idioma activo |
| Vacante `closed` | El detalle público no muestra el formulario |
| CA-B-08-01 | Seguimiento: vacante, fecha con `Intl`, etapa visible traducida, habilidades |
| Transporte | La petición de MSW lleva `X-Tracking-Token` y su URL no contiene el token |
| CA-B-08-06 | Sin fragmento → "enlace no válido" y **ninguna** petición; `404` → igual y sin botón de reintento; `500`/red → error con reintento que vuelve a pedir |
| CA-B-09-01/02 | Lista en el orden de la API; "Cargar más"; elegir etapa actualiza `?stage=` y la petición; sin email en las filas |
| CA-B-09-03 | Avanzar → la etapa y `updated_at` salen de la respuesta; botón deshabilitado mientras se procesa |
| CA-B-09-04/05 | Solo se ofrecen etapas posteriores; `rejected` no tiene acciones; `409` recarga y avisa |
| CA-B-09-06 | Vacante `closed`: hay enlace al listado y se puede avanzar y descartar |
| CA-B-09-07 | Saltar abre la confirmación y cancelar no envía nada; avanzar una sola etapa no la abre |
| CA-F6-01-01 | Descartar envía los motivos y la nota; el detalle muestra `rejected`, los motivos y la nota |
| CA-F6-01-02 | Confirmar sin motivos → `rejection_reason_required` sin petición |
| CA-F6-01-03 | El diálogo dice que no se puede deshacer |
| `401` | Las rutas nuevas del panel sin sesión redirigen al login (se añaden al test de `ProtectedRoute`) |

### 9.3 Estáticos y de configuración

- **CA-B-08-07:** un test lee `public/_headers` y comprueba el bloque `/tracking` con las dos cabeceras, igual que `ci/pipeline.test.ts` lee el YAML. Si se aprueba A-FE-01, también se lee `nginx.conf`.
- Paridad, textos fijos y codificación: los tests existentes cubren los archivos nuevos sin cambios.
- `npm run generate:api` sin diferencias (job `frontend-contract`), `npm run lint` y `npm run build` en verde (RNF-FE-02).
- Manual en el MR de cierre: 360/768/1280 px, Lighthouse sobre `vite preview` en `/jobs/:id` con formulario (RNF-FE-03 a 08) y cabeceras de `/tracking` en DevTools en el despliegue de vista previa.

## 10. Orden de implementación

Se sigue la numeración de 001 (T-FE-18 fue la última). El desglose irá en `tasks.md`.

| Tarea | Contenido | CA | Depende de |
|---|---|---|---|
| T-FE-19 | Piezas sin contrato: `applicationValidation`, `stageTransitions`, `trackingLink`, `stageFilterParams`, claves de texto, `_headers` (+ `nginx.conf` si A-FE-01) | CA-B-08-07; base de CA-B-07-02, CA-B-09-07 | — |
| T-FE-20 | Contrato: tipos (del mock, D-FE-33), `wire.ts`, `errors.ts`, `applicationApi`, `recruiterApplicationsApi`, MSW | — | — (contrato simulado) |
| T-FE-21 | Formulario de postulación en el detalle público | CA-B-07-02, 03, 05–09, 14; CA-F1-07-02 | T-FE-20 |
| T-FE-22 | Confirmación y copiar el enlace | CA-B-07-13 | T-FE-21 |
| T-FE-23 | Página de seguimiento | CA-B-08-01, 06 | T-FE-20 (backend fase 3) |
| T-FE-24 | Listado del panel con filtro y enlace desde la vacante | CA-B-09-01, 02, 06 | T-FE-20 (backend fase 4) |
| T-FE-25 | Detalle, avance de etapa y descarte (`ConfirmDialog` ampliado, `RejectDialog`) | CA-B-09-03–07; CA-F6-01-01–03 | T-FE-24 (backend fase 5) |
| T-FE-27 | Reconciliación: contrato real en `openapi.json`, diferencias con el mock, clientes y MSW sobre `types.gen.ts`, retirar el mock, prueba contra el backend | — | T-FE-20 y backend fases 2–5. Va antes de T-FE-26 |
| T-FE-26 | Cierre: recorrido de la demo (pasos 3, 5 y 6) en los dos idiomas, a11y, responsive, Lighthouse, cabeceras en la vista previa | RNF-FE-01–11 | Todas |

## 11. Trazabilidad RF → frontend

| RF | Módulos | CA con trabajo en frontend | Solo backend | Tareas |
|---|---|---|---|---|
| RF-B-07 | `applications`, `public-jobs`, `lib/api` | CA-B-07-02 (no enviar), 13, 14; muestra los errores de 03, 05–09 | 01, 04, 10–12; CA-API-21–28, 34, 35 | T-FE-19–22 |
| RF-B-08 | `applications` (seguimiento), `public/_headers` | CA-B-08-01 (pintar), 06, 07 | 02–05 | T-FE-19, 23 |
| RF-B-09 | `recruiter-applications`, `job-postings` (enlace) | CA-B-09-01, 02, 03, 04 y 05 (reflejar), 06, 07 | Reglas y `FOR UPDATE`; CA-API-29, 30, 32, 33 | T-FE-24, 25 |
| RF-F1-07 | `applications`, `skills` (selector) | Elegir hasta 15; mostrar CA-F1-07-02 | CA-F1-07-01 | T-FE-21 |
| RF-F6-01 | `recruiter-applications` (`RejectDialog`) | CA-F6-01-01 (enviar y mostrar), 02 (comprobación previa), 03 | Guardado y `on_application_rejected`; CA-API-31 | T-FE-25 |

| RNF | Dónde | Comprobación |
|---|---|---|
| RNF-FE-01 | `locales` | Paridad y textos fijos |
| RNF-FE-02 | Todo | lint y build |
| RNF-FE-03–08 | Formulario, seguimiento, panel | Manual y Lighthouse (T-FE-26) |
| RNF-FE-09 | `applicationApi` | Ningún secreto. La comprobación de GitHub/GitLab la hace solo el backend |
| RNF-FE-10/11 | `public/_headers` (+ `nginx.conf`) | Test estático y DevTools |

## 12. Riesgos

1. **El contrato llega por fases.** T-FE-21 a T-FE-25 esperan a las fases 2–5 del backend. Mitigación: T-FE-19 no depende del contrato, y el backend publica `/openapi.json` al terminar la fase 2.
2. **`navigator.clipboard` exige un contexto seguro.** En `http://` del plan B (`docker compose`) puede no existir. Mitigación: el enlace queda visible y seleccionable (D-FE-22).
3. **Enlace perdido sin recuperación** (H-01). Es una decisión de producto. La interfaz lo avisa en la confirmación y en el `409`.
4. **`_headers` solo aplica en Cloudflare**, de ahí A-FE-01.
5. **Alias de `fields`:** si el backend cambia un nombre de campo, solo cambia `FIELD_ALIASES`. El test de `wire.ts` lo detecta.

## 13. Siguiente paso

Revisar y aprobar este plan (y A-FE-01). Después, generar `specs/002-postulaciones/frontend/tasks.md` y detenerse otra vez.
