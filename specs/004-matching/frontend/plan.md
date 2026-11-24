# Plan frontend · 004 Matching explicable (F3)

Versión 0.1 · 23 de noviembre de 2026 · Aniel, revisa Raúl
Ruta en el repo: `specs/004-matching/frontend/plan.md`

Estado: **borrador para revisar**. Se basa en `specs/004-matching/spec.md` v0.3 (también en borrador) y todavía no hay `backend/plan.md` de la 004: no se escribe código hasta que la spec y este plan estén aprobados (constitución I y `docs/AGENTS.md`). Precedencia aplicada: constitución → `docs/producto.md` y RNF → `specs/004-matching/spec.md` → este plan. Si algo aquí contradice la spec, manda la spec.

## 1. Alcance y punto de partida

### 1.1. Qué cubre este plan

La parte visible de F3 (spec §10): el listado y el detalle del panel del reclutador. El frontend **no calcula nada**: pinta la puntuación, la cobertura y la explicación que devuelve el backend.

| RF | Parte que cubre el frontend | Criterios con trabajo en frontend |
|---|---|---|
| RF-F3-01 | Mostrar `fit_score` (o "—") en el listado y en el detalle, con el formato de Q-18 | CA-F3-03-07 (formato); el cálculo (CA-F3-01-*) es solo de backend |
| RF-F3-02 | Bloque de encaje del detalle: fecha de cálculo, resumen, una fila por requisito con estado, hechos del `partial`, enlaces, avisos de evidencias sin verificar y de recorte; marcas de puntuación provisional o de análisis fallido; `fit` nulo; error con reintento; detalle tras `/stage` y `/reject` | CA-F3-02-04 a CA-F3-02-11, CA-F3-02-13, CA-F3-02-14 |
| RF-F3-03 | Columna de encaje, marca "Cubre los obligatorios", selector de orden, casilla de filtro, parámetros de URL (`sort`, `only_covering_required_skills`, `stage`, `page`) que se conservan al volver del detalle, estados de carga, vacío y error | CA-F3-03-04, CA-F3-03-05, CA-F3-03-06, CA-F3-03-07; marcas del listado de CA-F3-02-06 |
| RF-F3-04 | Que nada en la pantalla cambie la etapa por sí solo: los botones de la 002 no cambian y cargar o recargar el encaje no envía `/stage` ni `/reject` | Garantía de constitución IV en la interfaz (sin criterio propio de frontend; se prueba igualmente, §7.2) |
| RF-B-08 | El seguimiento del candidato **no** muestra nada de F3 | CA-API-45 (barrera en el cliente) |
| RF-B-10 / RNF-FE-01 | Las 21 claves `fit.*` de §10.2 en `es` y `en`, con paridad y la regex de palabras prohibidas | CA-F3-02-10, constitución IX |
| Contrato | Tipos regenerados con `ApplicationSort`, `MatchExplanation` y `fit` | CA-API-47 (job `frontend-contract`) |

### 1.2. Supuestos

- El frontend de la 002 (listado y detalle del panel, `/stage`, `/reject`) y el de la 003 (`analysisStatus`, `features/verified-profile`) **ya están en `main`**: este plan los amplía, no los reescribe ni crea rutas nuevas.
- El frontend de la 004 empieza cuando el backend de la 004 está en `main` y ha regenerado `frontend/openapi/openapi.json` y los tipos (spec §4 y §15). Hasta entonces solo se pueden preparar piezas puras, textos y fixtures con la forma de la spec §8, sin darlas por contrato.
- Se mantienen las decisiones D-FE-01 a D-FE-43 de los planes de 001, 002 y 003: organización por feature, router propio, i18n propio, cliente `fetch` centralizado, tipos generados, sin E2E automatizado y **ninguna dependencia nueva**.

### 1.3. Fuera del alcance

- RF-F3-05 (explicación con LLM), aplazada (spec Q-02).
- Cualquier cálculo de estados, puntuación, cobertura o umbrales en el navegador. Los umbrales no están en el contrato (M-65) y la interfaz no deduce por qué un requisito es `partial`.
- Mostrar `analysisStatus` como tal: ya lo pinta la 003. La 004 solo lo lee para decidir sus marcas (spec §3).
- Cualquier dato de F3 en `/tracking` (RF-B-08), cambiar pesos desde la interfaz y recalcular desde la interfaz (spec §3).
- Dependencias nuevas, textos visibles en los componentes y extensiones "preparadas" para el futuro (constitución II y X).

## 2. Módulos

| Módulo | Responsabilidad | RF que cubre | Depende de |
|---|---|---|---|
| **`features/fit/` (nuevo)** | Presentación pura del encaje: `FitScore` (número formateado o "—" con texto accesible, más la marca de §10.1), `FitScoreNotice`, `CoversRequiredBadge`, `FitExplanation` (fecha de cálculo, resumen y filas), `FitRequirementRow`, y funciones puras `fitScoreNoticeKey(analysisStatus)`, `fitStatusLabelKey(status)` y `fitSummarySegments(fit)` | RF-F3-01 (vista), RF-F3-02, RF-F3-03 (marcas) | `features/i18n`, `features/verified-profile` (`EvidenceLinkList`), `components/ui` |
| `features/recruiter-applications/` (amplía 002 y 003) | `ApplicationListPage`: columna de encaje, selector de orden, casilla de cobertura, paginación por URL y los dos estados vacíos. `applicationListParams.ts` (sustituye a `stageFilterParams.ts`): leer, validar y escribir los cuatro parámetros. `ApplicationDetailPage`: bloque `FitExplanation` y enlace de vuelta que conserva la URL del listado. `recruiterApplicationsApi`: `sort` y `onlyCoveringRequiredSkills` | RF-F3-02, RF-F3-03, RF-F3-04 | `features/fit`, `lib/api`, `auth`, `i18n`, `app/router` |
| `features/i18n/` | `translateWithValues` con sustitución `{{nombre}}` y selección de plural con `Intl.PluralRules`; `formatFitScore(locale, score)` en `format.ts` | RF-F3-02, RF-F3-03, RF-B-10 | `Intl` |
| `lib/api/` | `types.gen.ts` regenerado; en `wire.ts`, los tipos de dominio `ApplicationFit`, `FitRequirement`, `FitCoverageCount` y los campos `fitScore` y `coversAllRequiredSkills` del resumen | Todos; constitución XI | `/openapi.json` |
| `app/RouterProvider.tsx`, `app/useRouter.ts` | `navigate(to, { replace, state })`: aceptar un `state` opcional en el historial para llevar la búsqueda del listado al detalle (D-FE-47) | RF-F3-03 | — |
| `locales/es.json`, `locales/en.json` | Espacio `fit.*` con las 21 claves de la spec §10.2, redactadas en cada idioma | RF-B-10, RNF-FE-01 | — |
| `test/msw/` | Fixtures con los candidatos A a E de la spec §7.1 y uno sin calcular; el handler del listado aplica `sort`, `only_covering_required_skills`, `stage` y `page` y rechaza valores no válidos con `422` | Soporte de los tests de todos los RF | Contrato de la spec §8 |
| `features/applications/` (seguimiento) | **Sin cambios.** Solo un test que asegura que `/tracking` no pinta nada de F3 | RF-B-08 | — |
| `app/routes.ts`, `app/AppRoutes.tsx` | **Sin cambios**: se reutilizan `/panel/jobs/:id/applications` y `/panel/applications/:id` | — | — |

Regla de importación: `features/fit` no llama a la API, no conoce la sesión ni el router y no importa `recruiter-applications`; recibe datos de dominio ya normalizados. Puede importar `EvidenceLinkList` de `verified-profile`, que también es presentación pura. No se crea un `shared/` genérico (D-FE-18).

## 3. Contrato que consume

Todos los cambios son aditivos y no hay rutas nuevas (spec §8). El frontend no propone cambios de contrato; si el `backend/plan.md` difiere de esta tabla, se corrige este plan antes de tocar código.

| Método y ruta | Uso en la interfaz | RF |
|---|---|---|
| `GET /v1/recruiter/job-openings/{id}/applications?sort=&only_covering_required_skills=&stage=&page=&page_size=` | Columna de encaje y marca de cobertura (`fit_score`, `covers_all_required_skills`), con `analysis_status` de la 003 para las marcas. El panel envía **siempre** `sort` explícito (`best_fit` por defecto) y `only_covering_required_skills=true` solo cuando la casilla está marcada | RF-F3-01, RF-F3-03 |
| `GET /v1/recruiter/applications/{id}` | Bloque `fit` (o `null`) y `analysis_status` | RF-F3-02 |
| `POST /v1/recruiter/applications/{id}/stage` y `/reject` | Responden el mismo detalle con `fit`; el detalle se sustituye por la respuesta sin pedir el encaje otra vez | RF-F3-02, RF-F3-04 |
| `GET /v1/applications/tracking` | **No** incluye nada de F3; el cliente no lo espera ni lo pinta | RF-B-08 |

No hay códigos de error nuevos (spec §8.3). Un `422 validation_error` en el listado no debería ocurrir, porque la interfaz nunca envía valores no válidos (D-FE-46); si llega, se trata como error de carga con reintento.

## 4. Modelo de datos del cliente

### 4.1. Tipos generados y tipos de dominio

`types.gen.ts` se genera con `npm run generate:api` (constitución XI). `wire.ts` sigue siendo la única frontera `snake_case` → `camelCase`; las pantallas no ven los nombres de la API.

| Tipo de dominio | Campos que usa la interfaz | Origen en el contrato | RF |
|---|---|---|---|
| `ApplicationSort` | `'newest' \| 'best_fit'` | Enum `ApplicationSort` | RF-F3-03 |
| `MatchExplanation` | `'met' \| 'partial' \| 'declared' \| 'no_evidence'` | Enum `MatchExplanation` | RF-F3-02 |
| `ApplicationSummary` (amplía) | `fitScore: number \| null`, `coversAllRequiredSkills: boolean \| null`, además de `analysisStatus` (003) | Elemento del listado | RF-F3-01, RF-F3-03 |
| `ApplicationFit` | `score: number`, `coversAllRequiredSkills: boolean`, `computedAt: string`, `required: FitCoverageCount`, `preferred: FitCoverageCount`, `requirements: FitRequirement[]` | `fit` del detalle | RF-F3-02 |
| `FitCoverageCount` | `covered`, `total` | `fit.required`, `fit.preferred` | RF-F3-02 |
| `FitRequirement` | `skill` (`SkillSummary` existente: `slug`, `name`, `category`), `requirementType` (`required` / `preferred`), `status`, `repositoryCount`, `lastActivityAt: string \| null`, `evidenceCount`, `unverifiedEvidenceCount`, `evidence: SkillEvidence[]` | `fit.requirements[]` | RF-F3-02 |
| `SkillEvidence` | El tipo de la 003 (`provider`, `repositoryFullName`, `repositoryUrl`, `filePath`, `evidenceUrl`), sin cambios | `fit.requirements[].evidence[]` | RF-F3-02 |
| `ApplicationDetail` (amplía) | `fit: ApplicationFit \| null` | Detalle, `/stage`, `/reject` | RF-F3-02, RF-F3-04 |
| `ApplicationTracking` | **Sin cambios**: no tiene campos de F3 | Seguimiento | RF-B-08 |

`fit: null` y `fitScore: null` significan "todavía no calculada", nunca "sin encaje" (CA-F3-02-05, CA-F3-02-09). El orden de `requirements` y de `evidence` es el que envía la API (spec §7.1): el cliente no reordena ni recorta.

### 4.2. Modelos locales

| Modelo | Forma conceptual | Dónde vive | RF |
|---|---|---|---|
| `ApplicationListParams` | `{ sort: ApplicationSort, onlyCoveringRequiredSkills: boolean, stage: Stage \| null, page: number }`, con `sort = 'best_fit'`, `false`, `null` y `1` por defecto | `recruiter-applications/applicationListParams.ts` | RF-F3-03 |
| `ParsedListParams` | `{ params: ApplicationListParams, hadInvalidValues: boolean }`: si es `true`, la página reescribe la URL con `replace` antes de pedir nada | `applicationListParams.ts` | RF-F3-03 |
| `ApplicationListState` | La carga de la 002 (`loading` / `ready` / `error`), con la clave de carga formada por los cuatro parámetros y con dos variantes de vacío: `emptyUnfiltered` y `emptyFiltered` (hay filtro si `stage` no es nulo o la casilla está marcada) | `ApplicationListPage` | RF-F3-03 |
| `FitScoreNotice` | `'provisional' \| 'analysisFailed' \| null`, derivado de `analysisStatus` (`pending`/`running` → `provisional`; `failed` → `analysisFailed`; `completed`/`not_applicable` → `null`) | `fit/fitScoreNoticeKey.ts` | RF-F3-02, RF-F3-03 |
| `FitSummarySegment` | Lista ordenada de segmentos `required` y, si `preferred.total > 0`, `preferred`, cada uno con `covered` y `total` | `fit/fitSummarySegments.ts` | RF-F3-02 |
| `ListReturnState` | `{ listSearch: string }` en `history.state` al navegar del listado al detalle | `ApplicationListPage` → `ApplicationDetailPage` | RF-F3-03 |

### 4.3. Persistencia y formato

- **Nada nuevo en `localStorage` ni `sessionStorage`.** El estado del listado vive en la URL y la vuelta desde el detalle usa `history.state` (D-FE-47).
- Puntuación: `formatFitScore` usa `Intl.NumberFormat(locale, { maximumFractionDigits: 0, roundingMode: 'trunc' })`, igual en el listado y en el detalle (Q-18, CA-F3-03-07).
- `fit.computedAt` y `lastActivityAt` con `formatDate` de `features/i18n/format.ts`; `evidenceCount`, `repositoryCount` y los recuentos del resumen con `formatNumber` (constitución IX).
- Los nombres de habilidades y de repos se muestran tal como llegan; no se traducen.

## 5. Decisiones y alternativas descartadas

Se conservan D-FE-01 a D-FE-43. Las nuevas:

| ID | Decisión | Motivo | Alternativa descartada | RF |
|---|---|---|---|---|
| D-FE-44 | Un módulo nuevo `features/fit` de presentación pura, usado por el listado y el detalle | La puntuación, su formato y sus marcas deben verse igual en las dos pantallas (CA-F3-02-06, CA-F3-03-07); un solo componente lo garantiza y se prueba aislado | Meter los componentes en `recruiter-applications` descartado: `ApplicationDetailPage` ya tiene 470 líneas y mezclaría la lógica de etapas con la presentación del encaje; ampliar `verified-profile` descartado: es F1 y su vista también se usa en `/tracking`, donde F3 no debe aparecer (RF-B-08) | RF-F3-02, RF-F3-03 |
| D-FE-45 | El cliente pinta lo que calcula el backend: estados, puntuación, cobertura y recuentos, sin recalcular ni reordenar | Constitución III: la regla vive en `calculate_fit`; los umbrales no se publican (M-65), así que el cliente no puede ni debe deducirlos | Recalcular la cobertura o el estado a partir de `evidence` descartado: `evidence` viene recortada a 5 y sin las filas sin verificar, así que el resultado sería incorrecto y duplicaría la regla | RF-F3-01, RF-F3-02 |
| D-FE-46 | `applicationListParams.ts` valida los cuatro parámetros de la URL; si alguno no es válido, la página reescribe la URL con `navigate(…, { replace: true })` y pide la API solo con valores válidos | Lo exige CA-F3-03-05 (M-58); con `replace` el botón Atrás no vuelve a la URL errónea. Sustituye a `stageFilterParams.ts`, que ya descarta etapas desconocidas | Enviar el valor a la API y mostrar el `422` descartado: la spec prohíbe llamar a la API con ese valor; corregir en memoria sin reescribir la URL descartado: la URL compartida seguiría siendo inválida | RF-F3-03 |
| D-FE-47 | Para volver del detalle con los cuatro parámetros, el listado guarda su búsqueda en `history.state` al navegar; el enlace "Volver" del detalle la usa si existe y, si no (detalle abierto directamente), vuelve al listado sin parámetros, que abre con `best_fit`. El botón Atrás del navegador ya conserva la URL | CA-F3-03-04. Es un cambio pequeño en el router propio (`navigate` acepta `state`) y no deja nada en almacenamiento ni en la URL del detalle | Un parámetro `?returnTo=` en la URL del detalle descartado: ensucia la URL, es un valor controlado por quien comparte el enlace y obliga a validarlo como redirección; `sessionStorage` descartado: estado compartido entre pestañas del mismo listado y nada nuevo en almacenamiento (§4.3) | RF-F3-03 |
| D-FE-48 | La paginación del listado pasa de "Cargar más" a páginas con `page` en la URL (anterior / siguiente y "Página N de M") | La spec exige que `page` esté en la URL, se conserve al volver del detalle y vuelva a 1 al cambiar orden, filtro o etapa (§10.1, CA-F3-03-04, CA-F3-03-05). Con páginas, la URL describe exactamente lo que se ve | Mantener "Cargar más" guardando en `page` la última página cargada descartado: al volver habría que pedir las páginas 1..N; si entre medias cambia una puntuación (p. ej. termina un análisis), el orden `best_fit` se mueve y aparecen duplicados o huecos. **Cambia el comportamiento de la 002 en el panel: se pide confirmación en la revisión (§9)** | RF-F3-03 |
| D-FE-49 | El panel envía siempre `sort` explícito; si la URL no lo trae, usa `best_fit`. No se escribe `sort=best_fit` en la URL cuando es el valor por defecto | Q-05: la API sigue con `newest` por defecto y el panel pide `best_fit`. Enviarlo siempre evita depender del valor por defecto de la API; no escribirlo mantiene URLs limpias y la regla "si la URL no trae `sort`, `best_fit`" sigue siendo cierta | Omitir `sort` cuando es `best_fit` descartado: la API devolvería `newest`; escribir siempre `sort` en la URL descartado: no aporta nada y complica comparar URLs en los tests | RF-F3-03 |
| D-FE-50 | Interpolación `{{nombre}}` y plurales con `Intl.PluralRules` en un helper propio `translateWithValues`; las claves de plural son objetos `{ one, other }` (`fit.requiredSummary.one`, `.other`) | La spec pide `fit.computedAt` con `{{date}}`, `fit.evidenceTruncated` con `{{count}}` y plurales correctos en `fit.requiredSummary` y `fit.preferredSummary` (CA-F3-02-11). El `translate` actual solo devuelve cadenas; el patrón `…One` / `…Many` de `publicJobs` obliga a poner el número fuera de la frase, y aquí el número va en medio | Añadir `i18next` o `react-intl` descartado: dependencia nueva para cuatro claves (constitución X); concatenar trozos en el componente descartado: impide redactar cada idioma con naturalidad (constitución IX) | RF-F3-02, RF-B-10 |
| D-FE-51 | El `partial` describe hechos reutilizando las claves de la 003 `verifiedProfile.repositoryCountLabel` y `verifiedProfile.lastActivityLabel`, y los enlaces reutilizan `EvidenceLinkList` (pestaña nueva con `rel="noopener noreferrer"`, D-FE-41) | Mismas etiquetas y mismo comportamiento de enlace que el perfil de la misma pantalla; no añade claves fuera de la lista cerrada de §10.2 | Claves nuevas `fit.repositoryCount` / `fit.lastActivity` descartado: la spec cierra la lista de claves `fit.*` y serían duplicados del perfil; un texto que diga por qué es parcial descartado: los umbrales no están en el contrato (M-65) | RF-F3-02 |
| D-FE-52 | "—" para una puntuación sin calcular, con `fit.notComputed` como texto solo para lectores de pantalla; las marcas provisional / análisis fallido y "Cubre los obligatorios" son texto visible, no solo color o icono | §10.1 y RNF-FE-05/06 | Celda vacía o `0` descartado: confunde "sin calcular" con "sin encaje" (CA-F3-02-09); marcas solo con color o icono descartado: falla accesibilidad | RF-F3-02, RF-F3-03 |
| D-FE-53 | Tras `/stage` o `/reject`, el detalle se sustituye por la respuesta completa (incluido `fit`), sin una segunda petición ni actualización optimista | CA-F3-02-14 y Q-15: las tres rutas devuelven el mismo esquema. Continúa la línea de D-FE-28 y D-FE-39 | Volver a pedir el detalle tras la acción descartado: una petición más y un parpadeo del bloque de encaje; mantener el `fit` anterior y fusionar descartado: más estado y riesgo de mostrar datos desfasados | RF-F3-02, RF-F3-04 |
| D-FE-54 | No hay sondeo propio del encaje. El detalle ya sondea mientras el análisis está `pending` o `running` (D-FE-37); como cada sondeo devuelve el detalle completo, el `fit` y su marca se actualizan solos. El listado no se sondea | No añade peticiones; la marca "provisional" avisa de que la puntuación puede cambiar | Un sondeo del listado descartado: muchas peticiones sin señal del backend y filas que se reordenan bajo el cursor de la reclutadora | RF-F3-02, RF-F3-03 |

**Dependencias nuevas: ninguna.** Se usan React, `fetch`, `Intl.NumberFormat` (con `roundingMode`, Baseline desde 2023), `Intl.PluralRules`, `Intl.DateTimeFormat`, Vitest, Testing Library y MSW, ya instalados (constitución X).

## 6. Textos, estados y errores

Todas las claves de la spec §10.2 viven en `es.json` y `en.json`, redactadas en cada idioma. Ninguna usa "no sabe", "no tiene", "no conoce", "no domina", "doesn't know", "does not know", "doesn't have", "does not have" ni "lacks" (constitución IV, CA-F3-02-10).

| Situación | Clave | Comportamiento | RF |
|---|---|---|---|
| Cabecera de la columna | `fit.scoreColumn` | Columna en la tabla del listado | RF-F3-03 |
| `coversAllRequiredSkills = true` | `fit.coversRequired` | Marca junto a la puntuación en el listado | RF-F3-03 |
| Selector de orden | `fit.sortBestFit`, `fit.sortNewest` | `best_fit` / `newest`; cambiarlo vuelve a la página 1 | RF-F3-03 |
| Casilla de cobertura | `fit.onlyCovering` | Se combina con la etapa; cambiarla vuelve a la página 1 | RF-F3-03 |
| `fitScore` o `fit` nulos | `fit.notComputed` | "—" con texto accesible en el listado; mensaje en el bloque del detalle, con el resto de la postulación normal | RF-F3-02, RF-F3-03 |
| `analysisStatus` `pending` / `running` | `fit.provisionalScoreNotice` | Junto a la puntuación, en el listado y en el detalle | RF-F3-02 |
| `analysisStatus` `failed` | `fit.analysisFailedScoreNotice` | Ídem | RF-F3-02 |
| Fecha de cálculo | `fit.computedAt` (`{{date}}`) | Bajo la puntuación del detalle | RF-F3-02 |
| Resumen | `fit.requiredSummary`, `fit.preferredSummary` (`one` / `other`, con `{{covered}}` y `{{total}}`) | Obligatorios y después deseables; sin deseables se omite su segmento | RF-F3-02 |
| Estados por requisito | `fit.statusMet`, `fit.statusPartial`, `fit.statusDeclared`, `fit.statusNoEvidence` | `partial` añade repos y última actividad (D-FE-51) | RF-F3-02 |
| `unverifiedEvidenceCount > 0` | `fit.unverifiedEvidenceNotice` | Aviso en ese requisito; esas evidencias no se enlazan | RF-F3-02 |
| `evidenceCount > evidence.length` | `fit.evidenceTruncated` (`{{count}}`) | "Mostrando 5 de N" bajo los enlaces | RF-F3-02 |
| Listado vacío sin filtros / con filtros | `fit.emptyState` / `fit.emptyFilteredState` | El de filtros ofrece quitarlos | RF-F3-03 |
| Error al cargar listado o detalle | `fit.errorState`, `fit.retry` | Estado de error con botón de reintento; en el detalle **no** se muestra el bloque de encaje como vacío | RF-F3-02, RF-F3-03 |

La condición de recorte es `evidenceCount > evidence.length` y no `> 5`: el tope es una constante del backend y el cliente no la repite. Los errores de la API se siguen traduciendo por `code` con `errors.*` (constitución IX); no hay códigos nuevos.

## 7. Estrategia de tests

### 7.1. Capas

| Capa | Herramientas | Qué cubre | RF |
|---|---|---|---|
| Unidad pura | Vitest | `formatFitScore` en `es` y `en`; `fitScoreNoticeKey`; `fitStatusLabelKey`; `fitSummarySegments`; `applicationListParams` (lectura, validación, escritura, vuelta a página 1); `translateWithValues` (interpolación y plurales); mapeo de `wire.ts` | RF-F3-02, RF-F3-03, RF-B-10 |
| Componente | Vitest + Testing Library | `FitScore`, `FitExplanation` y `FitRequirementRow` con los fixtures A a E, `fit: null` y requisitos con evidencias recortadas o sin verificar | RF-F3-02 |
| Integración de pantallas | Vitest + Testing Library + `user-event` + MSW | `ApplicationListPage` y `ApplicationDetailPage` con el handler que filtra y ordena; MSW cuenta y registra las peticiones para comprobar parámetros enviados y que no se llama con valores no válidos | RF-F3-02, RF-F3-03, RF-F3-04 |
| Contrato y tipos | `npm run generate:api`, `tsc -b`, job `frontend-contract` | Que `ApplicationSort`, `MatchExplanation` y `fit` lleguen a `types.gen.ts` y que los fixtures de MSW se tipen con ellos | CA-API-47, constitución XI |
| Estáticos | Test de paridad, test de textos fijos, test nuevo de la regex de `fit.*`, `npm run lint`, `npm run build` | RNF-FE-01, RNF-FE-02, constitución IV | RF-B-10 |
| Manual y visual | DevTools y Lighthouse sobre `vite preview` | Tabla del listado y bloque de encaje a 360, 768 y 1280 px; contraste de las marcas | RNF-FE-03 a RNF-FE-07 |

Se mantiene el descarte de E2E de D-FE-17. Cada test lleva el id del criterio en el nombre (constitución VII). Los fixtures A a E se construyen con los valores de la spec §7.1 (67,86; 25,00; 57,14; 0,00; 3,57) para que los tests del frontend y del backend hablen de los mismos casos.

### 7.2. Casos previstos

| Criterio | Test | RF |
|---|---|---|
| CA-F3-03-07 | `formatFitScore`: 99,50 → "99", 67,86 → "67", 100 → "100", 0 → "0", en `es` y `en`; el listado y el detalle del mismo fixture muestran el mismo texto | RF-F3-01, RF-F3-03 |
| CA-F3-02-04 | Con el fixture A, el detalle muestra "Cumple", "Parcial" y "Declarada, sin verificar"; con D, "Sin evidencia"; repetido con el idioma en inglés | RF-F3-02 |
| CA-F3-02-05 | Con `fit: null`, el bloque muestra `fit.notComputed` y el perfil, la etapa y los botones de la 002 se ven con normalidad | RF-F3-02 |
| CA-F3-02-06 | Para cada `analysisStatus`, la marca correcta (o ninguna) junto a la puntuación, en el listado **y** en el detalle | RF-F3-02 |
| CA-F3-02-07 | Con `unverifiedEvidenceCount = 2`, aparece el aviso en ese requisito y el número de enlaces es el de `evidence` (ninguno de cuentas sin verificar) | RF-F3-02 |
| CA-F3-02-08 | Con `evidenceCount = 7` y 5 enlaces, aparece "Mostrando 5 de 7" en `es` y "Showing 5 of 7" (o la redacción aprobada) en `en`; con `evidenceCount = 5`, no aparece | RF-F3-02 |
| CA-F3-02-09 | Con MSW respondiendo `500` al detalle, se ve `fit.errorState` con reintento, no `fit.notComputed`; el reintento carga el detalle | RF-F3-02 |
| CA-F3-02-10 | Paridad: todas las claves de §10.2 existen en los dos idiomas (las de plural, con `one` y `other`) y ningún valor `fit.*` coincide con la regex, sin distinguir mayúsculas | RF-B-10 |
| CA-F3-02-11 | Resumen "Obligatorios cubiertos: 2 de 2 · Deseables: 0 de 1" en ese orden; plurales con `total = 1` y `total > 1` en los dos idiomas; con `preferred.total = 0` no aparece el segmento de deseables | RF-F3-02 |
| CA-F3-02-13 | `fit.computedAt` con la fecha formateada en `es` y en `en` | RF-F3-02 |
| CA-F3-02-14 | Tras avanzar de etapa y tras descartar, el bloque de encaje sigue visible con el `fit` de la respuesta y MSW registra una sola petición (la de la acción), sin `GET` del detalle | RF-F3-02, RF-F3-04 |
| CA-F3-03-04 | Sin `sort` en la URL, la primera petición lleva `sort=best_fit`; con `sort=newest`, lleva `newest`. Desde `?sort=newest&only_covering_required_skills=true&stage=in_review&page=2`, abrir un detalle y pulsar "Volver" restaura la misma URL y la misma petición; con Atrás del navegador, igual | RF-F3-03 |
| CA-F3-03-05 | `sort=foo`, `only_covering_required_skills=1`, `stage=bar` y `page=0` o `page=x`: la URL se reescribe sin el valor erróneo (con `replace`) y ninguna petición a MSW lleva ese valor. Cambiar orden, casilla o etapa desde la página 3 vuelve a `page=1` | RF-F3-03 |
| CA-F3-03-06 | Estado de carga visible mientras MSW espera; vacío sin filtros → `fit.emptyState`; vacío con la casilla o con etapa → `fit.emptyFilteredState`; `500` → `fit.errorState` y reintento | RF-F3-03 |
| Listado (§10.1) | La columna muestra la puntuación de A a E en el orden que devuelve MSW, "Cubre los obligatorios" solo en A y "—" con texto accesible en la postulación sin calcular | RF-F3-01, RF-F3-03 |
| RF-F3-04 | Abrir el listado y el detalle, cambiar orden y filtro y esperar a un ciclo de sondeo no envía ninguna petición a `/stage` ni a `/reject`; los botones de etapa son los mismos que en la 002 | RF-F3-04 |
| CA-API-45 | Aunque MSW devuelva por error `fit_score` y `fit` en `/tracking`, el DOM del seguimiento no muestra puntuación, estados por requisito ni claves `fit.*` | RF-B-08 |
| CA-API-47 | `types.gen.ts` regenerado contiene `ApplicationSort`, `MatchExplanation` y `fit`; `tsc -b` y el job `frontend-contract` pasan | Contrato |
| Accesibilidad | El selector y la casilla tienen etiqueta; las marcas son texto; los enlaces de evidencia tienen `target="_blank"` y `rel="noopener noreferrer"` (reutiliza el test de `EvidenceLinkList`) | RNF-FE-05 |

CA-F3-01-*, CA-F3-02-01 a 03, CA-F3-02-12, CA-F3-02-15, CA-F3-03-01 a 03, CA-F3-03-08, CA-F3-04-* y CA-API-43, 44, 46, 48 y 49 son de backend: el frontend no los implementa. Solo se apoya en su resultado a través de los fixtures.

### 7.3. Puertas de calidad

- `npm run test`, `npm run lint` y `npm run build` en verde, sin avisos nuevos (RNF-FE-02).
- `npm run generate:api` sin diferencias tras integrar el backend de la 004; los fixtures de MSW usan solo los tipos generados.
- Revisión manual del listado (con la columna nueva, el selector y la casilla) y del bloque de encaje a 360, 768 y 1280 px, y Lighthouse sobre `vite preview` (RNF-FE-03 a RNF-FE-08).
- Recorrido manual del paso 5 de la demo con la vacante "Backend Python semi-senior" contra el backend local (`docker compose up`).

## 8. Trazabilidad RF → partes del plan

| RF | Módulos | Modelo de datos | Decisiones | Tests |
|---|---|---|---|---|
| RF-F3-01 | `fit` (`FitScore`), `i18n` (`formatFitScore`), `lib/api` | `ApplicationSummary.fitScore`, `ApplicationFit.score` | D-FE-44, D-FE-45, D-FE-52 | CA-F3-03-07, columna del listado |
| RF-F3-02 | `fit`, `recruiter-applications` (detalle), `i18n`, `verified-profile` (`EvidenceLinkList`) | `ApplicationFit`, `FitRequirement`, `FitCoverageCount`, `MatchExplanation`, `FitScoreNotice`, `FitSummarySegment` | D-FE-44, D-FE-45, D-FE-50, D-FE-51, D-FE-52, D-FE-53, D-FE-54 | CA-F3-02-04 a 11, 13, 14 |
| RF-F3-03 | `recruiter-applications` (listado, `applicationListParams`, API), `fit`, `app/router` | `ApplicationSort`, `ApplicationListParams`, `ParsedListParams`, `ApplicationListState`, `ListReturnState` | D-FE-46, D-FE-47, D-FE-48, D-FE-49, D-FE-54 | CA-F3-03-04 a 07, CA-F3-02-06 (listado) |
| RF-F3-04 | `recruiter-applications` (sin cambios en los botones) | `ApplicationDetail` sustituido por la respuesta | D-FE-53, D-FE-54 | Test de "ninguna petición de etapa", CA-F3-02-14 |
| RF-B-08 | `applications` (sin cambios) | `ApplicationTracking` sin campos de F3 | D-FE-44 | CA-API-45 |
| RF-B-10 / RNF-FE-01 | `locales`, `i18n` | Claves `fit.*`, plurales `one` / `other` | D-FE-50 | CA-F3-02-10, paridad y textos fijos |
| Contrato (constitución XI) | `lib/api` | Tipos generados | D-FE-43 | CA-API-47 |

## 9. Riesgos y siguiente paso

1. **La spec está en borrador y no hay `backend/plan.md` de la 004.** El contrato de §8 puede cambiar al aprobarse; hasta que el backend publique su `/openapi.json`, solo se preparan piezas puras, textos y fixtures.
2. **D-FE-48 cambia la paginación del panel de la 002** ("Cargar más" → páginas). Es la forma más simple de cumplir que `page` esté en la URL y se conserve, pero altera una pantalla ya aprobada. **Se pide a Raúl que lo confirme** en la revisión de este plan; si se prefiere conservar "Cargar más", hay que aclarar en la spec qué significa `page` en la URL.
3. **La spec no da clave para los hechos del `partial`.** D-FE-51 reutiliza las etiquetas de la 003. Si la revisión prefiere claves `fit.*` propias, hay que añadirlas a la lista cerrada de la spec §10.2 en el MR de docs.
4. **El contrato de las postulaciones se tipa hoy con `applications.mock.gen.ts`.** Si al empezar la 004 sigue así, `fit` se añade donde viva el contrato vigente; el objetivo es que todo salga de `types.gen.ts` generado del `/openapi.json` real (constitución XI).
5. **`roundingMode` en los tipos de TypeScript.** Hay que confirmar que `lib: ES2023` de TypeScript 6 declara la opción; si no, se declara en un `.d.ts` local de una línea, sin dependencias.
6. **Siguiente paso:** revisar y aprobar este plan; después generar `specs/004-matching/frontend/tasks.md` y detenerse otra vez antes de escribir código (constitución I y `docs/AGENTS.md`).
