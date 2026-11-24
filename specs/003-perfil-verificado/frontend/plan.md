# Plan frontend · 003 Perfil verificado desde GitHub/GitLab (F1)

Versión 0.1 · 23 de noviembre de 2026 · Raúl y Aniel
Ruta en el repo: `specs/003-perfil-verificado/frontend/plan.md`

Estado: **borrador para revisar**. La `spec.md` está en revisión y todavía no hay `backend/plan.md`: no se escribe código hasta que la spec y este plan estén aprobados (constitución I y `docs/AGENTS.md`). Precedencia aplicada: constitución → `docs/producto.md` y RNF → `specs/003-perfil-verificado/spec.md` → este plan. Si algo aquí contradice la spec, manda la spec.

## 1. Alcance y punto de partida

### 1.1. Qué cubre este plan

La interfaz de los RF con parte visible en la spec 003:

| RF | Parte que cubre el frontend | Criterios con trabajo en frontend |
|---|---|---|
| RF-F1-01 | Estado del análisis en listado y detalle, relanzamiento de un análisis `failed`, actualización automática mientras está `pending` o `running` | CA-F1-01-12, CA-F1-01-13, CA-F1-04-02, CA-F1-04-03, CA-F1-04-07, CA-F1-04-09 |
| RF-F1-02 | Solo la **presentación** de la evidencia que calcula el backend; el frontend no detecta habilidades | CA-F1-04-01, CA-F1-04-10 |
| RF-F1-03 | Presentación de los dos niveles y de la marca "depende de una cuenta sin verificar" | CA-F1-03-04, CA-F1-04-08 |
| RF-F1-04 | Vista del perfil del reclutador y del candidato, agrupación por categoría, bloque de declaradas | CA-F1-04-01 a CA-F1-04-10 |
| RF-F1-06 | Código en la confirmación y en el seguimiento, bloque de verificación, resultados por cuenta, textos y avisos | CA-F1-06-01, 03, 05, 06, 09, 11, 12 |
| RF-F1-07 | Separación entre detectadas y `declared_only_skills`; prevalece la detectada | CA-F1-07-03, CA-F1-07-04 |
| RF-B-07 / RF-B-08 / RF-B-09 | Avisos del formulario, perfil en el seguimiento y estado del análisis en el panel (spec 003 §11.3) | Los anteriores, más la lectura de los campos aditivos |
| RF-B-10 / RNF-FE-01 | Todos los textos nuevos en español e inglés, por clave, con paridad | Constitución IX |

### 1.2. Supuestos

- El frontend de 002 (formulario, confirmación, `/tracking`, listado y detalle del panel) está descrito en `specs/002-postulaciones/frontend/plan.md` y **debe estar en `main`** antes de implementar esta feature. Este plan amplía esos módulos; no los reescribe ni crea rutas nuevas.
- El contrato que se consume es el de la spec 003 §11 (todos los cambios son aditivos). Los tipos se generan del `/openapi.json` real cuando el backend publique el suyo; hasta entonces los handlers de MSW usan esas formas como referencia, sin convertirlas en un contrato paralelo.
- Se mantienen las decisiones D-FE-01 a D-FE-32 de los planes de 001 y 002, en particular: organización por feature, router propio, i18n propio, cliente `fetch` centralizado, tipos generados, sin E2E automatizado y **ninguna dependencia nueva**.

### 1.3. Fuera del alcance

- RF-F1-05 (resumen en lenguaje natural), el cálculo de `fit_score` y la explicación de F3, la retroalimentación de F6 y el mini-reto.
- Repos privados o de organizaciones, OAuth, volver a analizar un `completed`, compartir la verificación entre postulaciones y quitar la verificación si se borra el código de la bio (spec 003 §3 y §8.3).
- Cualquier cálculo de niveles, estados o motivos en el navegador: el backend es la autoridad y el frontend solo pinta su respuesta.
- Dependencias nuevas, textos visibles escritos en los componentes y extensiones "preparadas" para el futuro (constitución II y X).

## 2. Módulos

| Módulo | Responsabilidad | RF que cubre | Depende de |
|---|---|---|---|
| **`features/verified-profile/` (nuevo)** | Presentación pura del perfil en sus dos variantes: agrupación por categoría, niveles, marcas de verificación, lista de pruebas, badges de estado y lógica de sondeo. Incluye `VerifiedProfileView`, `SkillCategoryGroup`, `EvidenceLinkList`, `AnalysisStatusBadge`, `AnalysisRelaunchButton`, `groupDetectedSkills`, `useAnalysisPolling`, `analysisStatusLabels`, `evidenceLevelLabels`, `ownershipLabels` | RF-F1-01, RF-F1-02 (solo vista), RF-F1-03, RF-F1-04, RF-F1-06 | `lib/api`, `features/i18n`, `components/ui` |
| **`features/applications/` (amplía 002)** | Avisos previos y consentimiento en `ApplicationForm`; código con botón de copiar en `ApplicationConfirmation`; en `TrackingPage`, estado del análisis, perfil del candidato y bloque de verificación con resultados y avisos; `applicationApi.verifyOwnershipRequest` y el helper de copia compartido | RF-B-07, RF-B-08, RF-F1-01, RF-F1-04, RF-F1-06, RF-F1-07 | `verified-profile`, `lib/api`, `i18n` |
| **`features/recruiter-applications/` (amplía 002)** | Columna/etiqueta de `analysisStatus` en `ApplicationListPage` y `ApplicationRow`; en `ApplicationDetailPage`, perfil completo, estado de cada cuenta, motivo de fallo y botón "relanzar"; `recruiterApplicationsApi.relaunchAnalysisRequest` | RF-B-09, RF-F1-01, RF-F1-04, RF-F1-06 | `verified-profile`, `lib/api`, `auth`, `i18n` |
| `lib/api/` | `types.gen.ts` regenerado, traducción `snake_case` → dominio en `wire.ts` y tres códigos de error nuevos en `errors.ts`. `client.ts` no cambia: ya admite `headers` para `X-Tracking-Token` y `Bearer` | Transversal; RF-B-10 | `/openapi.json` |
| `locales/es.json`, `locales/en.json` | Espacios `verifiedProfile.*`, `ownershipVerification.*`, `analysis.*` y ampliación de `errors.*`. Ningún texto visible fuera de aquí | RF-B-10, RNF-FE-01 | — |
| `test/msw/` | Handlers y fixtures de los dos endpoints nuevos y de los campos aditivos, con las dos formas de perfil (candidato y reclutador) y las respuestas de error | Transversal: da soporte a los tests de todos los RF anteriores | Contrato de la spec §11 |
| `app/routes.ts`, `app/AppRoutes.tsx` | **Sin cambios**: se reutilizan `/jobs/:id`, `/tracking`, `/panel/jobs/:id/applications` y `/panel/applications/:id` de 002 | RF-B-07, RF-B-08, RF-B-09 | — |

Regla de importación: `verified-profile` no importa `applications` ni `recruiter-applications`, no conoce la sesión y no llama a la API; recibe datos ya normalizados. Los dos módulos de 002 sí pueden importarlo. No se crea un `shared/` genérico ni un módulo que mezcle pantallas públicas y autenticadas (D-FE-18).

## 3. Contrato que consume

Todos los cambios son aditivos (spec 003 §11). El frontend no propone cambios de contrato; si el `backend/plan.md` difiere de esta tabla, se corrige este plan antes de tocar código.

| Método y ruta | Uso en la interfaz | RF |
|---|---|---|
| `POST /v1/job-openings/{id}/applications` | La `201` añade `ownership_challenge_code`; la confirmación lo muestra y lo copia. `null` sin cuentas | RF-F1-06 |
| `GET /v1/applications/tracking` | Añade `analysis_status`, `analysis_error`, `ownership_challenge_code` y `verified_profile` sin usuarios, repos ni enlaces | RF-B-08, RF-F1-01, RF-F1-04 |
| `POST /v1/applications/tracking/ownership-verification` | Botón "verificar". Público, con `X-Tracking-Token`; responde el seguimiento más `ownership_check` | RF-F1-06 |
| `GET /v1/recruiter/job-openings/{id}/applications` | `analysis_status` en cada fila del listado | RF-B-09, RF-F1-01 |
| `GET /v1/recruiter/applications/{id}`, `/stage`, `/reject` | Añaden `analysis_status`, `analysis_error`, `analysis_finished_at` y `verified_profile` completo | RF-B-09, RF-F1-04 |
| `POST /v1/recruiter/applications/{id}/analysis` | Botón "relanzar" solo con `failed`; `202` devuelve el detalle en `running` | RF-F1-01 |

## 4. Modelo de datos del cliente

### 4.1. Tipos generados y tipos de dominio

`src/lib/api/types.gen.ts` se genera con `npm run generate:api` desde `frontend/openapi/openapi.json` (constitución XI). `src/lib/api/wire.ts` es la única frontera: traduce los nombres `snake_case` del contrato a dominio `camelCase`; las pantallas no ven los nombres de la API.

| Tipo de dominio | Campos que usa la interfaz | RF |
|---|---|---|
| `AnalysisStatus` | `pending`, `running`, `completed`, `failed`, `not_applicable` | RF-F1-01, RF-F1-04 |
| `AnalysisError` | `no_public_repos`, `rate_limited`, `network_error`, `unexpected_error` | RF-F1-01 |
| `OwnershipStatus`, `OwnershipCheckResult` | `verified` / `not_verified`; `verified`, `code_not_found`, `user_not_found`, `unavailable` | RF-F1-06 |
| `EvidenceLevel` | `strong` / `weak`; se pinta por separado para `evidenceLevel` y `verifiedEvidenceLevel` | RF-F1-03 |
| `SkillSummary`, `DeclaredOnlySkill` | `slug`, `name`, `category`; categoría ya existente en `features/skills` | RF-F1-02 (vista), RF-F1-07 |
| `VerifiedProfileCandidate` | `accounts` (solo `provider` y `ownershipStatus`), `detectedSkills` (`skill`, dos niveles, `repositoryCount`, `lastActivityAt`), `declaredOnlySkills`. **Sin** usuarios, fechas de verificación ni evidencia | RF-F1-04, RF-F1-06 |
| `VerifiedProfileRecruiter` | Igual que el del candidato, más `ownershipVerifiedAt` en cuentas y `evidence` en cada habilidad detectada | RF-F1-02, RF-F1-04, RF-F1-06 |
| `SkillEvidence` | `provider`, `repositoryFullName`, `repositoryUrl`, `filePath`, `evidenceUrl`. Máximo 5 elementos por habilidad, ya recortados por el backend | RF-F1-02, RF-F1-04 |
| `ApplicationCreated` / `ApplicationTracking` / `ApplicationSummary` / `ApplicationDetail` | Campos aditivos de §11.3: código, estado y motivo del análisis, `analysisFinishedAt`, `verifiedProfile` | RF-B-07, RF-B-08, RF-B-09, RF-F1-01 |
| `OwnershipVerificationResponse` | `ApplicationTracking` más `ownershipCheck` (puede estar vacío si no se llamó al proveedor) | RF-F1-06 |

`verified_profile` llega siempre con la misma forma, incluso sin cuentas; el frontend no lo trata como `null` (CA-F1-04-05). Los tipos de candidato y reclutador son distintos a propósito (D-FE-34).

### 4.2. Modelos locales

| Modelo | Forma conceptual | Dónde vive | RF |
|---|---|---|---|
| `SkillCategoryGroup` | categoría + lista de habilidades detectadas; se deriva con `groupDetectedSkills` respetando el orden que envía la API | `verified-profile/groupDetectedSkills.ts` | RF-F1-04 |
| `AnalysisViewState` | `statusOnly` (`pending` / `running`), `profile` (`completed` / `not_applicable`), `failure` (`failed`), derivado de `analysisStatus` | `VerifiedProfileView` | RF-F1-01, RF-F1-04 |
| `AnalysisPollingState` | `active`, `stopped`, `timedOut`; reloj de 2 minutos desde el montaje y parada en estado terminal | `useAnalysisPolling` | RF-F1-01, RF-F1-04 |
| `OwnershipVerificationUiState` | `idle`, `submitting`, `done`, `error`; el resultado por cuenta se lee de la respuesta, no se calcula | `TrackingPage` | RF-F1-06 |
| `CopyFeedback` | `copied` / `manual`; se anuncia por `aria-live` | Helper de copia en `applications` | RF-F1-06 |
| `ApplicationFormState` | El de 002, sin cambios de forma; cambia solo el texto de la casilla de consentimiento y aparecen dos avisos | `ApplicationForm` | RF-B-07, RF-F1-06, RF-F1-07 |

### 4.3. Persistencia y formato

- **Nada nuevo en `localStorage` ni `sessionStorage`.** El código de verificación vive solo en la memoria de la confirmación y del seguimiento; el token de seguimiento sigue en el fragmento de la URL, como en 002. Ni el código ni el token se escriben en la URL de la app, el título, logs o almacenamiento (RNF-FE-09, RNF-FE-10).
- La bio no se pide, se guarda ni se muestra desde el frontend; el backend solo la usa para buscar el código.
- Fechas (`lastActivityAt`, `ownershipVerifiedAt`, `analysisFinishedAt`) y números (`repositoryCount`) con `Intl` y el idioma activo (`features/i18n/format.ts`).
- Los nombres de habilidades, de repos y cualquier contenido escrito por personas se muestran tal cual; no se traducen (constitución IX).

## 5. Decisiones y alternativas descartadas

Se conservan D-FE-01 a D-FE-32. Las nuevas:

| ID | Decisión | Motivo | Alternativa descartada | RF |
|---|---|---|---|---|
| D-FE-33 | Un módulo `features/verified-profile` de presentación, con variante `candidate` y `recruiter`, consumido por `applications` y `recruiter-applications` | Una sola fuente de verdad para agrupar niveles y pintar estados; evita dos componentes que puedan divergir | Duplicar la vista en los dos módulos descartado: el riesgo de pintar repos o enlaces en el seguimiento es precisamente lo que prohíbe Q1 (H-16 de 002) | RF-F1-04, RF-F1-06 |
| D-FE-34 | Dos tipos de dominio para el perfil (candidato y reclutador) en lugar de un tipo con campos opcionales | La versión del candidato no contiene usuarios, fechas ni enlaces: no pueden filtrarse por un render descuidado | Un único `VerifiedProfile` con `evidence?:` opcional y condicionales de ocultado descartado: cualquier campo nuevo podría acabar visible en `/tracking` | RF-F1-04, RF-F1-06 |
| D-FE-35 | El código se copia con `navigator.clipboard`, con el enlace/código visible y seleccionable como respaldo, y resultado anunciado por `aria-live` | Reutiliza D-FE-22; funciona en http del plan B y no añade dependencias | Paquete de portapapeles descartado (constitución X); `document.execCommand('copy')` descartado por obsoleto | RF-F1-06 |
| D-FE-36 | Verificación explícita mediante el botón del seguimiento; sin verificación automática al cargar ni reintentos automáticos | Cada comprobación que llama al proveedor cuenta para el límite de 5 en 10 minutos; la spec pide que la candidata pulse "verificar" | Verificar al abrir `/tracking` descartado: consume cuota con cada recarga y contradice §8.1; reintento automático ante `429` descartado: agrava el límite | RF-F1-06 |
| D-FE-37 | Sondeo cada 5 s solo mientras el análisis está `pending` o `running`; parada en estado terminal o a los 2 minutos, con opción de recargar | Es lo que exige CA-F1-04-07; la candidata ve el paso 4 de la demo sin recargar | WebSocket/SSE descartado: nueva infraestructura y dependencias (constitución X); sondeo indefinido descartado por la spec; solo recarga manual descartado: rompe la demo | RF-F1-01, RF-F1-04 |
| D-FE-38 | La verificación de cuentas **no** se sondea en el panel: la reclutadora recarga | El cambio lo inicia la candidata en su seguimiento y la spec §16 lo dice explícitamente | Añadir la verificación al sondeo del panel descartado: más peticiones sin una señal del backend que indique cuándo cambió | RF-F1-06 |
| D-FE-39 | "Relanzar" solo con `failed`, sin estado optimista: se pinta el detalle que devuelve el `202`; ante `409` se recarga y se avisa | Dos relanzamientos a la vez dan `202` y `409`; la interfaz nunca debe mostrar `running` si la API no lo aceptó | Estado optimista con *rollback* descartado: más estado y el `409` sería justo el caso engañoso (misma línea que D-FE-28) | RF-F1-01 |
| D-FE-40 | Niveles, estados y resultados por cuenta se pintan con texto traducido por clave; "sin evidencia" nunca "no sabe" | Constitución IV y IX; el `message` del backend es solo para desarrollo | Usar `message` o textos fijos en el componente descartado: incumple la constitución IX; basarse solo en color descartado: falla accesibilidad (RNF-FE-05/06) | RF-F1-03, RF-F1-04, RF-F1-06, RF-B-10 |
| D-FE-41 | Cada prueba se abre en pestaña nueva con `rel="noopener noreferrer"` | Lo exige CA-F1-04-10; `/tracking` además sirve con `no-referrer` (RNF-FE-10) | Abrir en la misma pestaña descartado: saca al candidato de su seguimiento y pierde el contexto; `target="_blank"` sin `rel` descartado: expone `window.opener` | RF-F1-02, RF-F1-04 |
| D-FE-42 | El frontend pinta los dos niveles que calcula el backend y marca su diferencia; no recalcula nada | El nivel depende de umbrales y de la fecha actual (spec §9); calcularlo en el navegador lo desincronizaría | Calcular `verifiedEvidenceLevel` en el cliente a partir de las evidencias descartado: duplica la regla y podría revelar evidencias de cuentas no verificadas | RF-F1-03, RF-F1-04 |
| D-FE-43 | Tipos generados del contrato y errores ampliados con tres códigos estables | Constitución XI y IX: `code` se traduce, `message` nunca se muestra | Escribir los tipos a mano o mostrar el `detail` de FastAPI descartado: deriva del contrato y texto no traducible | RF-B-10, todos |

**Dependencias nuevas: ninguna.** No se propone instalar nada: se reutilizan React, `fetch`, `Intl`, `navigator.clipboard`, Vitest, Testing Library y MSW (constitución X).

## 6. Rutas, idioma y errores

No hay rutas nuevas. El control de acceso de 002 se mantiene: `/tracking` es público con token en el fragmento y las rutas del panel exigen sesión. La verificación de propiedad usa la cabecera `X-Tracking-Token` y no el token de reclutador; el relanzamiento usa la sesión. Las cabeceras `Referrer-Policy: no-referrer` y `X-Robots-Tag: noindex` de `/tracking` ya están previstas en el plan de 002 (RNF-FE-10 y RNF-FE-11).

| Situación | Texto/clave | Comportamiento | RF |
|---|---|---|---|
| Cuenta no verificada | `ownershipVerification.status.notVerified` | Etiqueta en seguimiento y panel; el perfil se muestra igual | RF-F1-06 |
| `code_not_found`, `user_not_found`, `unavailable` | `ownershipVerification.check.*` | Mensaje propio por cuenta junto al resultado | RF-F1-06 |
| `too_many_ownership_checks` (429) | `errors.tooManyOwnershipChecks` | Aviso de esperar 10 minutos; botón deshabilitado, sin reintento | RF-F1-06 |
| `application_has_no_accounts` (409) | `errors.applicationHasNoAccounts` | Aviso en el seguimiento; el bloque de verificación no se ofrece sin cuentas | RF-F1-06 |
| `code_host_unavailable` (503) | `errors.serviceUnavailable` | Error con reintento manual | RF-F1-06 |
| `analysis_not_relaunchable` (409) | `errors.analysisNotRelaunchable` | Recarga del detalle; el botón solo aparece con `failed` | RF-F1-01 |
| `application_not_found` (404) | `errors.applicationNotFound` | "Enlace no válido", sin reintento | RF-B-08 |
| Motivos de `analysis_error` | `analysis.error.*` | Motivo visible cuando el análisis falló | RF-F1-01 |
| Niveles distintos | `verifiedProfile.dependsOnUnverified` | Marca junto a la habilidad | RF-F1-03 |
| Ausencia de prueba | `verifiedProfile.noEvidence` | "Sin evidencia", nunca "no sabe" | RF-F1-02, RF-F3-02 (texto) |

`ERROR_MESSAGE_KEYS` cubre los tres códigos nuevos, así que el build falla si falta un texto en inglés o español. Los resultados por cuenta y los motivos de fallo son claves de traducción, no códigos de error de `API_ERROR_CODES`.

## 7. Estrategia de tests

### 7.1. Capas

| Capa | Herramientas | Qué cubre | RF |
|---|---|---|---|
| Unidad pura | Vitest | Agrupación por categoría, etiquetas de estados/niveles/resultados, mapeo `wire`, normalización de los tres códigos nuevos y máquina de sondeo con relojes falsos | RF-F1-01, RF-F1-03, RF-F1-04, RF-F1-06, RF-B-10 |
| Componente e integración | Vitest + Testing Library + `user-event` + MSW | Formulario, confirmación, seguimiento, panel, verificación y relanzamiento, con las dos formas de perfil y sin red real | Todos los RF de la tabla de alcance |
| Contrato y tipos | `npm run generate:api`, `tsc -b`, MSW tipado | Que los campos aditivos y los dos endpoints nuevos lleguen a `types.gen.ts` y que un cambio de contrato rompa el build | Todos, constitución XI |
| Estáticos | `npm run test`, `npm run lint`, `npm run build`, paridad y textos fijos | RNF-FE-01, RNF-FE-02 y convenciones | RF-B-10 |
| Manual y visual | DevTools y Lighthouse sobre `vite preview` | RNF-FE-03 a RNF-FE-11 y cabeceras de `/tracking` | Transversal |

Se mantiene el descarte de E2E de D-FE-17: no se añade Playwright ni Cypress. Cada test lleva el id del criterio de aceptación en el nombre o en una etiqueta, como en los planes anteriores (constitución VII).

### 7.2. Casos previstos

| Criterio | Test | RF |
|---|---|---|
| CA-F1-04-01 | El detalle del panel agrupa por categoría y nombre, muestra los dos niveles, `repositoryCount`, `lastActivityAt` y como máximo 5 pruebas; cada enlace lleva `target="_blank"` y `rel="noopener noreferrer"` | RF-F1-02, RF-F1-04 |
| CA-F1-04-02 | Con `pending`, `running`, `failed` o `not_applicable`, se muestra el estado (y el motivo si falló) en lugar de un perfil vacío | RF-F1-01, RF-F1-04 |
| CA-F1-04-03 | Cada fila del listado muestra su `analysisStatus`, sin perfil completo | RF-B-09, RF-F1-01 |
| CA-F1-04-04 | En `/tracking`, el DOM no contiene usuarios, nombres de repo, `evidenceUrl` ni fechas de verificación, aunque MSW devuelva el cuerpo completo del panel por error | RF-F1-04, RF-F1-06 |
| CA-F1-04-05 | `verified_profile` sin cuentas pinta solo las declaradas y un estado, sin caer en un estado vacío ni en `null` | RF-F1-04 |
| CA-F1-04-07 | Con relojes falsos: petición cada 5 s en `pending`/`running`, ninguna petición en `completed`/`failed`, parada a los 2 minutos y enlace/botón de recargar | RF-F1-01, RF-F1-04 |
| CA-F1-04-08 | Si los dos niveles difieren, aparece la marca de dependencia de una cuenta sin verificar | RF-F1-03, RF-F1-04 |
| CA-F1-04-09 | "Relanzar" solo existe con `failed`; el `202` pinta `running`; un `409 analysis_not_relaunchable` recarga y avisa; un doble clic no envía dos peticiones | RF-F1-01 |
| CA-F1-06-01, CA-F1-06-11 | La confirmación muestra el código en grupos, con botón de copiar y anuncio por `aria-live`; sin cuentas no aparece nada; el código no queda en la URL ni en almacenamiento | RF-F1-06 |
| CA-F1-06-03 | Verificación con un código correcto y otro incorrecto: `200` con `verified` y `code_not_found`, cada mensaje junto a su cuenta y el estado actualizado | RF-F1-06 |
| CA-F1-06-05 | Con todas las cuentas verificadas, pulsar "verificar" no llama al endpoint del proveedor (MSW cuenta las peticiones) | RF-F1-06 |
| CA-F1-06-06 | `429 too_many_ownership_checks` muestra la espera de 10 minutos y deshabilita el botón; no se dispara ningún reintento | RF-F1-06 |
| CA-F1-06-09, CA-F1-06-12 | La casilla dice que la cuenta es del candidato; la etiqueta "propiedad no verificada" aparece mientras no se verifique | RF-B-07, RF-F1-06 |
| CA-F1-07-03, CA-F1-07-04 | Una habilidad declarada y detectada aparece solo entre las detectadas; las declaradas sin detectar van en el bloque aparte | RF-F1-07 |
| CA-F1-03-04 | Al verificar, un nuevo `GET` del seguimiento pinta el `verifiedEvidenceLevel` devuelto y quita la marca de dependencia si ya coincide | RF-F1-03 |
| CA-API-36, CA-API-37 | Los tres códigos nuevos dejan de normalizarse como `unknown`; el `message` del servidor nunca se muestra | RF-B-10, RF-F1-01, RF-F1-06 |
| Paridad y textos fijos | Las claves nuevas existen en `es.json` y `en.json`, no están vacías y ningún componente añade texto visible literal | RF-B-10, RNF-FE-01 |

RF-F1-02 no tiene un test de detección en frontend: el frontend no implementa esa lógica. Su cobertura se limita a pintar la evidencia que devuelve el backend (CA-F1-04-01 y CA-F1-04-10).

### 7.3. Puertas de calidad

- `npm run test`, `npm run lint` y `npm run build` en verde, sin avisos nuevos (RNF-FE-02).
- `npm run generate:api` sin diferencias una vez publicado el contrato del backend; los fixtures de MSW usan solo los tipos generados.
- Revisión manual a 360, 768 y 1280 px de los tres bloques nuevos (formulario, seguimiento y detalle del panel) y Lighthouse sobre `vite preview` (RNF-FE-03 a RNF-FE-08).
- Comprobación en DevTools de que el código de verificación no viaja en la URL, no se guarda y no se registra, y de las cabeceras de `/tracking` (RNF-FE-09 a RNF-FE-11).

## 8. Trazabilidad RF → partes del plan

| RF | Módulos | Modelo de datos | Decisiones | Tests |
|---|---|---|---|---|
| RF-F1-01 | `verified-profile`, `applications`, `recruiter-applications` | `AnalysisStatus`, `AnalysisError`, `AnalysisViewState`, `AnalysisPollingState` | D-FE-37, D-FE-39 | CA-F1-04-02, 03, 07, 09; CA-F1-01-12 a 14; CA-API-36 |
| RF-F1-02 | `verified-profile` (`EvidenceLinkList`) | `SkillEvidence`, `SkillSummary` | D-FE-41 | CA-F1-04-01, 10 (solo presentación) |
| RF-F1-03 | `verified-profile` | `EvidenceLevel`, los dos niveles por habilidad | D-FE-40, D-FE-42 | CA-F1-03-04, CA-F1-04-08 |
| RF-F1-04 | `verified-profile`, `applications`, `recruiter-applications` | Los dos tipos de `VerifiedProfile`, `SkillCategoryGroup` | D-FE-33, D-FE-34 | CA-F1-04-01 a 10 |
| RF-F1-06 | `applications`, `recruiter-applications`, `locales` | `OwnershipStatus`, `OwnershipCheckResult`, `OwnershipVerificationResponse`, `OwnershipVerificationUiState`, `CopyFeedback` | D-FE-33, D-FE-34, D-FE-35, D-FE-36, D-FE-38 | CA-F1-06-01, 03, 05, 06, 09, 11, 12; CA-API-37 |
| RF-F1-07 | `applications`, `verified-profile` | `DeclaredOnlySkill`, `ApplicationFormState` | D-FE-42 | CA-F1-07-03, 04 |
| RF-B-07 / RF-B-08 / RF-B-09 | Formulario, seguimiento y panel de 002, ampliados | Campos aditivos de `ApplicationCreated`, `ApplicationTracking` y `ApplicationDetail` | D-FE-36 a D-FE-39 | Bloque de seguimiento, listado y detalle; CA-F1-04-03, 07 |
| RF-B-10 / RNF-FE-01 | `locales`, `features/i18n`, todas las pantallas | Claves nuevas; `Intl` para fechas y números | D-FE-40, D-FE-43 | Paridad, textos fijos, errores por `code` |

## 9. Riesgos y siguiente paso

1. **La spec está en revisión y no hay `backend/plan.md`.** El contrato de la §11 puede cambiar al aprobarse; hasta entonces solo se pueden preparar piezas puras y textos, sin regenerar tipos definitivos.
2. **Dependencia del frontend de 002.** Si los módulos `applications` y `recruiter-applications` no están en `main`, hay que integrarlos antes de empezar; este plan no los reconstruye.
3. **Sondeo y despliegues.** Un despliegue corta las peticiones en curso: el sondeo debe dejar de llamar al expirar el tiempo y ofrecer recargar (D-FE-37), sin convertirse en un bucle.
4. **Sin secretos ni datos personales en el cliente.** El código de verificación no es secreto, pero no debe quedar en URL, almacenamiento ni logs; la bio y el token tampoco (constitución V).
5. **Siguiente paso:** revisar y aprobar este plan; después generar `specs/003-perfil-verificado/frontend/tasks.md` y detenerse otra vez antes de escribir código (constitución I).
