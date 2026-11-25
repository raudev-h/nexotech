# Tasks · 004 Matching explicable (F3) · Frontend

Versión 0.1 · 23 de noviembre de 2026 · Aniel, revisa Raúl
Ruta en el repo: `specs/004-matching/frontend/tasks.md`

Fuente: `specs/004-matching/frontend/plan.md` (v0.1) y `specs/004-matching/spec.md` (v0.3). Estado: **propuesta**. No se escribe código hasta que la spec y el plan estén aprobados (constitución I). Solo se marca este archivo; `spec.md`, `plan.md`, `docs/` y la constitución no se tocan.

## Convenciones

- Cada tarea dura **menos de 30 min**. El orden es el de dependencia: no se empieza una hasta que las que indica "Depende de" estén en verde.
- `[ ]` pendiente · `[x]` hecha. No se marca `[x]` hasta que sus tests, `npm run lint` y `npm run build` pasan (constitución VII).
- **RF**: requisitos y criterios `CA` que cubre la tarea.
- **Hecho cuando**: condición verificable (test con el id del criterio en el nombre, comando o evidencia en el MR).
- ⛔: depende del contrato real del backend de la 004 (`/openapi.json` con `fit`, `ApplicationSort` y `MatchExplanation`); no se cierra hasta que esté en `main`.
- ⚠️: depende de una decisión que el plan deja abierta para la revisión (plan §9). Si la revisión la cambia, se reescribe la tarea antes de empezarla.
- Requiere en `main` el frontend de la 002 y de la 003 (`analysisStatus`, `features/verified-profile`). Si T-FE-58 a T-FE-61 de la 003 (paso del contrato simulado al real) siguen pendientes, se terminan antes de la Fase 2.
- Ninguna dependencia nueva (constitución X).

## Fase 0 · Textos e i18n (sin contrato)

- [x] **T-FE-64 · Comprobar el tipo de `roundingMode`**
  - RF: RF-F3-01, RF-F3-03 (CA-F3-03-07); plan §9 riesgo 5.
  - Depende de: —.
  - Hecho cuando: `tsc -b` acepta `new Intl.NumberFormat('es', { maximumFractionDigits: 0, roundingMode: 'trunc' })` en un archivo de prueba; si no lo acepta, existe un `src/types/intl.d.ts` de una línea que declara la opción y `tsc -b` pasa. El resultado queda anotado en el MR.

- [x] **T-FE-65 · Interpolación `{{nombre}}` en `translateWithValues`**
  - RF: RF-B-10, RNF-FE-01; apoyo a RF-F3-02 (CA-F3-02-08, CA-F3-02-13). D-FE-50.
  - Depende de: —.
  - Hecho cuando: `i18n.test.tsx` comprueba que sustituye varios valores, deja intacto un texto sin marcadores, no evalúa HTML y que `useTranslation` expone la función sin cambiar el `t` actual.

- [x] **T-FE-66 · Plurales con `Intl.PluralRules`**
  - RF: RF-B-10; RF-F3-02 (CA-F3-02-11). D-FE-50.
  - Depende de: T-FE-65.
  - Hecho cuando: un test con una clave `{ one, other }` elige `one` con 1 y `other` con 0, 2 y 5 en `es` y en `en`, e interpola `{{covered}}` y `{{total}}`; el tipo `TranslationKey` admite la clave base de plural y rechaza en compilación una clave inexistente.

- [x] **T-FE-67 · Las 21 claves `fit.*` en `es.json` y `en.json`**
  - RF: RF-B-10, RNF-FE-01, constitución IV y IX; apoyo a RF-F3-02 y RF-F3-03.
  - Depende de: T-FE-66.
  - Hecho cuando: `dictionaryParity.test.ts` y `noHardcodedText.test.ts` pasan con las claves de la spec §10.2 (`fit.requiredSummary` y `fit.preferredSummary` con `one` y `other`; `fit.computedAt` con `{{date}}`; `fit.evidenceTruncated` con `{{count}}`), ninguna vacía.

- [x] **T-FE-68 · Test de paridad y palabras prohibidas de `fit.*`**
  - RF: RF-F3-02 (CA-F3-02-10), constitución IV.
  - Depende de: T-FE-67.
  - Hecho cuando: un test `CA-F3-02-10` falla si falta cualquiera de las 21 claves en un idioma y si algún valor `fit.*` coincide, sin distinguir mayúsculas, con "no sabe", "no tiene", "no conoce", "no domina", "doesn't know", "does not know", "doesn't have", "does not have" o "lacks"; se comprueba que falla introduciendo a propósito "no tiene" en una copia del diccionario dentro del test.

- [x] **T-FE-69 · `formatFitScore` en `format.ts`**
  - RF: RF-F3-01, RF-F3-03 (CA-F3-03-07). Q-18.
  - Depende de: T-FE-64.
  - Hecho cuando: `formatters.test.tsx` (`CA-F3-03-07`) da "99" para 99,5, "67" para 67,86, "100" para 100, "0" para 0 y "3" para 3,57, en `es` y en `en`.

## Fase 1 · Piezas puras de `features/fit` (sin contrato)

- [x] **T-FE-70 · Tipos de dominio provisionales de F3**
  - RF: RF-F3-01, RF-F3-02, RF-F3-03 (plan §4.1).
  - Depende de: —.
  - Hecho cuando: `wire.ts` exporta `ApplicationSort`, `MatchExplanation`, `FitCoverageCount`, `FitRequirement` (con el `SkillEvidence` de la 003) y `ApplicationFit`, y `ApplicationSummary` y `ApplicationDetail` declaran `fitScore`, `coversAllRequiredSkills` y `fit` como `… | null`; `tsc -b` pasa. Un comentario indica que se sustituyen por los generados en T-FE-82.

- [x] **T-FE-71 · `fitScoreNoticeKey` según `analysisStatus`**
  - RF: RF-F3-02 (CA-F3-02-06). Q-14.
  - Depende de: T-FE-67, T-FE-70.
  - Hecho cuando: un test recorre los 5 `AnalysisStatus`: `pending` y `running` → `fit.provisionalScoreNotice`, `failed` → `fit.analysisFailedScoreNotice`, `completed` y `not_applicable` → `null`.

- [x] **T-FE-72 · `fitStatusLabelKey` y `fitSummarySegments`**
  - RF: RF-F3-02 (CA-F3-02-04, CA-F3-02-11).
  - Depende de: T-FE-67, T-FE-70.
  - Hecho cuando: un test comprueba las 4 etiquetas de estado y que el resumen devuelve `required` y después `preferred`, sin `preferred` cuando `preferred.total = 0`, y sin mutar la entrada.

- [x] **T-FE-73 · Fixtures A a E y "sin calcular"**
  - RF: apoyo a RF-F3-01, RF-F3-02, RF-F3-03 (spec §7.1).
  - Depende de: T-FE-70.
  - Hecho cuando: `test/msw/fitFixtures.ts` exporta los cinco candidatos de la spec §7.1 con puntuaciones 67,86 / 25,00 / 57,14 / 0,00 / 3,57 y la cobertura de la tabla, uno con `fit: null`, uno con `evidenceCount = 7` y 5 enlaces y uno con `unverifiedEvidenceCount = 2`; un test comprueba esos valores.

- [x] **T-FE-74 · Componente `FitScore` con su marca**
  - RF: RF-F3-01, RF-F3-02 (CA-F3-02-06), RF-F3-03 (CA-F3-03-07). D-FE-52.
  - Depende de: T-FE-69, T-FE-71.
  - Hecho cuando: un test muestra el número formateado; con `null`, "—" oculto para lectores de pantalla y `fit.notComputed` como texto accesible; y la marca como texto visible para `pending`, `running` y `failed`, sin marca para `completed` y `not_applicable`.

- [x] **T-FE-75 · Componente `CoversRequiredBadge`**
  - RF: RF-F3-03 (spec §10.1). D-FE-52.
  - Depende de: T-FE-67.
  - Hecho cuando: un test muestra `fit.coversRequired` como texto con `true` y nada con `false` o `null`.

- [x] **T-FE-76 · Componente `FitRequirementRow`**
  - RF: RF-F3-02 (CA-F3-02-04, CA-F3-02-07, CA-F3-02-08). D-FE-45, D-FE-51.
  - Depende de: T-FE-72, T-FE-73.
  - Hecho cuando: los tests `CA-F3-02-04`, `CA-F3-02-07` y `CA-F3-02-08` pasan: estado y tipo traducidos; en `partial`, repos y última actividad con las etiquetas de `verifiedProfile.*`; aviso de evidencias sin verificar cuando `unverifiedEvidenceCount > 0`; "Mostrando 5 de 7" cuando `evidenceCount > evidence.length` y nada cuando son iguales; enlaces con `EvidenceLinkList` (`target="_blank"`, `rel="noopener noreferrer"`).

- [x] **T-FE-77 · Componente `FitExplanation`**
  - RF: RF-F3-02 (CA-F3-02-05, CA-F3-02-11, CA-F3-02-13).
  - Depende de: T-FE-74, T-FE-76.
  - Hecho cuando: con el fixture A muestra puntuación, `fit.computedAt` con la fecha formateada en `es` y en `en`, el resumen "2 de 2 · 0 de 1" en ese orden y una fila por requisito en el orden recibido; sin deseables omite su segmento; con `fit: null` muestra solo `fit.notComputed`. Tests `CA-F3-02-05`, `CA-F3-02-11` y `CA-F3-02-13`.

## Fase 2 · Parámetros del listado y router (sin contrato)

- [x] **T-FE-78 · `applicationListParams.ts`: leer y validar la URL**
  - RF: RF-F3-03 (CA-F3-03-04, CA-F3-03-05). D-FE-46, D-FE-49.
  - Depende de: T-FE-70.
  - Hecho cuando: un test da los valores por defecto (`best_fit`, `false`, `null`, `1`) con la URL vacía, respeta `sort=newest`, `only_covering_required_skills=true`, una etapa válida y `page=3`, y marca `hadInvalidValues` con `sort=foo`, `only_covering_required_skills=1`, `stage=bar`, `page=0` y `page=x`, descartando solo el valor erróneo.

- [x] **T-FE-79 · `applicationListParams.ts`: escribir la URL y volver a la página 1**
  - RF: RF-F3-03 (CA-F3-03-05). D-FE-49.
  - Depende de: T-FE-78.
  - Hecho cuando: un test comprueba que no escribe los valores por defecto (sin `sort=best_fit`, sin `page=1`, sin la casilla en `false`), que leer lo escrito da los mismos parámetros y que cambiar `sort`, la casilla o `stage` pone `page = 1`. `stageFilterParams.ts` se elimina y sus tests pasan a este archivo sin perder casos.

- [x] **T-FE-80 · `navigate` con `state` en el router**
  - RF: RF-F3-03 (CA-F3-03-04). D-FE-47.
  - Depende de: —.
  - Hecho cuando: `RouterProvider.test.tsx` comprueba que `navigate(to, { state })` guarda el estado en `history.state`, que `useRouter` lo expone, que `replace` sigue funcionando y que las llamadas actuales sin `state` no cambian de comportamiento.

## Fase 3 · Contrato y acceso a la API (sobre el contrato simulado)

Reescrita el 23 de noviembre de 2026: el backend de la 004 aún no existe y el `frontend/openapi/openapi.json` real tampoco tiene los endpoints de postulaciones (003, T-FE-58 a T-FE-61 pendientes). Igual que la 002 y la 003, esta fase se construye contra el contrato **simulado** `frontend/openapi/applications.mock.json`, ampliado con los campos de F3 de la spec §8, y sus tipos `applications.mock.gen.ts`. El paso al contrato real queda en la Fase 7 (⛔).

- [x] **T-FE-81 · Ampliar el contrato simulado y regenerar sus tipos**
  - RF: transversal, constitución XI (CA-API-47).
  - Depende de: —.
  - Hecho cuando: `applications.mock.json` declara, según la spec §8, `ApplicationSort`, `MatchExplanation`, `RequirementType`, `FitCoverageCount`, `FitRequirement`, `ApplicationFit`, `fit_score` y `covers_all_required_skills` en el resumen, `fit` en el detalle (y por tanto en `/stage`, `/reject` y `/analysis`) y los parámetros `sort` y `only_covering_required_skills` del listado, sin tocar el seguimiento; `npm run generate:api:mock` los deja en `applications.mock.gen.ts`, una segunda ejecución no produce diff, `applicationsContract.test.ts` lo comprueba y `tsc -b` pasa.

- [x] **T-FE-82 · Mapeo de `fit` en `wire.ts` con los tipos generados**
  - RF: RF-F3-01, RF-F3-02; constitución XI.
  - Depende de: T-FE-81, T-FE-70.
  - Hecho cuando: los tipos provisionales de T-FE-70 se derivan del contrato generado; `applicationWire.test.ts` comprueba el mapeo `snake_case` → `camelCase` del resumen y del detalle (con `fit` completo y con `fit: null`) y que el seguimiento no tiene campos de F3.

- [x] **T-FE-83 · Handlers de MSW con orden, filtro y validación**
  - RF: RF-F3-03 (apoyo a CA-F3-03-04 a CA-F3-03-06).
  - Depende de: T-FE-82, T-FE-73.
  - Hecho cuando: `applicationHandlers.test.ts` comprueba que el listado ordena por `best_fit` (nulos al final, desempate `created_at` e `id`) y por `newest`, filtra con `only_covering_required_skills=true` junto con `stage`, cuenta `total` tras los filtros, pagina y responde `422 validation_error` a un `sort` o una casilla no válidos; el detalle, `/stage` y `/reject` devuelven `fit`.

- [x] **T-FE-84 · `listApplicationsRequest` con `sort` y la casilla**
  - RF: RF-F3-03. D-FE-49.
  - Depende de: T-FE-83.
  - Hecho cuando: `recruiterApplicationsApi.test.ts` comprueba que la petición lleva siempre `sort`, lleva `only_covering_required_skills=true` solo si la casilla está marcada (nunca `false` ni otro valor) y conserva `stage`, `page` y `page_size`.

## Fase 4 · Listado del panel ⛔

Hecha el 24 de noviembre de 2026 sobre el contrato **simulado** y los handlers de MSW, igual que la Fase 3: el backend de la 004 aún no existe. El ⛔ sigue vigente: el paso al contrato real se hace en la Fase 7 y T-FE-98 vuelve a pasar estos tests contra él. T-FE-86 aplica D-FE-48 (páginas en lugar de "Cargar más") a falta de la confirmación de Raúl (plan §9 riesgo 2). Los textos de paginación y la etiqueta del selector de orden van en `recruiterApplications.pagination.*` y `recruiterApplications.sort.label`, fuera de la lista cerrada `fit.*`; `recruiterApplications.empty`, `emptyFiltered`, `loadMore` y `loadingMore` se retiran porque el listado usa ya `fit.emptyState` y `fit.emptyFilteredState`.

- [x] **T-FE-85 · Columna de encaje en el listado** ⛔
  - RF: RF-F3-01, RF-F3-02 (CA-F3-02-06, listado), RF-F3-03 (spec §10.1).
  - Depende de: T-FE-74, T-FE-75, T-FE-84.
  - Hecho cuando: `ApplicationListPage.test.tsx` muestra en la columna `fit.scoreColumn` la puntuación de A a E en el orden que devuelve MSW, "Cubre los obligatorios" solo en A, "—" con texto accesible en la postulación sin calcular y la marca de `pending` y de `failed` (test `CA-F3-02-06` del listado).

- [x] **T-FE-86 · Paginación por páginas con `page` en la URL** ⚠️ ⛔
  - RF: RF-F3-03 (CA-F3-03-04, CA-F3-03-05). D-FE-48, plan §9 riesgo 2.
  - Depende de: T-FE-79, T-FE-85 y la confirmación de D-FE-48 en la revisión.
  - Hecho cuando: el test muestra los botones anterior y siguiente con "Página N de M", cambiar de página actualiza `page` en la URL y la petición, `page=2` en la URL carga la página 2 y desaparece "Cargar más"; los tests de la 002 que lo usaban se adaptan sin perder casos.

- [x] **T-FE-87 · Selector de orden y casilla de cobertura** ⛔
  - RF: RF-F3-03 (CA-F3-03-04, CA-F3-03-05).
  - Depende de: T-FE-86.
  - Hecho cuando: los tests `CA-F3-03-04` y `CA-F3-03-05` pasan: sin `sort` en la URL la primera petición lleva `best_fit`; el selector (`fit.sortBestFit` / `fit.sortNewest`) y la casilla (`fit.onlyCovering`) tienen etiqueta accesible, actualizan la URL, se combinan con la etapa y vuelven a `page=1` desde la página 3.

- [x] **T-FE-88 · URL no válida reescrita sin llamar a la API** ⛔
  - RF: RF-F3-03 (CA-F3-03-05). D-FE-46.
  - Depende de: T-FE-87.
  - Hecho cuando: al abrir `?sort=foo`, `?only_covering_required_skills=1`, `?stage=bar` y `?page=x`, la URL se reescribe con `replace` sin el valor erróneo, el historial no gana una entrada y MSW no registra ninguna petición con ese valor.

- [x] **T-FE-89 · Estados de carga, vacío y error del listado** ⛔
  - RF: RF-F3-03 (CA-F3-03-06).
  - Depende de: T-FE-87.
  - Hecho cuando: el test `CA-F3-03-06` muestra el estado de carga mientras MSW espera, `fit.emptyState` sin filtros, `fit.emptyFilteredState` con la casilla y con una etapa, y con un `500` `fit.errorState` con `fit.retry`, que vuelve a pedir con los mismos parámetros.

- [x] **T-FE-90 · El listado guarda su búsqueda al abrir un detalle** ⛔
  - RF: RF-F3-03 (CA-F3-03-04). D-FE-47.
  - Depende de: T-FE-80, T-FE-87.
  - Hecho cuando: un test comprueba que pulsar una postulación navega a su detalle con `history.state.listSearch` igual a la búsqueda actual del listado y que el `href` del enlace no cambia (abrir en pestaña nueva sigue funcionando).

## Fase 5 · Detalle del panel ⛔

Hecha el 24 de noviembre de 2026 sobre el contrato **simulado** y los handlers de MSW, igual que las Fases 3 y 4: el backend de la 004 aún no existe. El ⛔ sigue vigente: T-FE-98 vuelve a pasar estos tests contra el contrato real tras la Fase 7. El título del bloque va en `recruiterApplications.detail.fitTitle`, fuera de la lista cerrada `fit.*`. Un fallo de carga del detalle que no sea `404` muestra `fit.errorState` y `fit.retry` en lugar del mensaje por código de error. "Volver" relee `history.state.listSearch` con `parseApplicationListParams` y solo conserva los cuatro parámetros válidos.

- [x] **T-FE-91 · Bloque de encaje en el detalle** ⛔
  - RF: RF-F3-02 (CA-F3-02-04, CA-F3-02-05, CA-F3-02-06). D-FE-44.
  - Depende de: T-FE-77, T-FE-82.
  - Hecho cuando: `ApplicationDetailPage.test.tsx` muestra `FitExplanation` con los fixtures A y D y la marca según `analysisStatus`; con `fit: null` muestra `fit.notComputed` y el perfil, la etapa y los botones de la 002 se ven igual que antes.

- [x] **T-FE-92 · Error del detalle distinto de "sin calcular"** ⛔
  - RF: RF-F3-02 (CA-F3-02-09).
  - Depende de: T-FE-91.
  - Hecho cuando: el test `CA-F3-02-09` con MSW respondiendo `500` muestra `fit.errorState` con reintento y no muestra `fit.notComputed`; el reintento carga el detalle con su bloque de encaje.

- [x] **T-FE-93 · Detalle sustituido tras `/stage` y `/reject`** ⛔
  - RF: RF-F3-02 (CA-F3-02-14), RF-F3-04. D-FE-53.
  - Depende de: T-FE-91.
  - Hecho cuando: el test `CA-F3-02-14` avanza una etapa y descarta otra postulación: el bloque de encaje sigue visible con el `fit` de la respuesta y MSW registra solo la petición de la acción, sin un `GET` del detalle después.

- [x] **T-FE-94 · El encaje se actualiza con el sondeo del análisis** ⛔
  - RF: RF-F3-02 (CA-F3-02-06). D-FE-54.
  - Depende de: T-FE-91.
  - Hecho cuando: `ApplicationDetailPolling.test.tsx` con relojes falsos pasa de `running` a `completed`: la marca provisional desaparece y la puntuación cambia a la nueva sin recargar; no se añade ninguna petición aparte de las del sondeo de la 003.

- [x] **T-FE-95 · "Volver" al listado con sus parámetros** ⛔
  - RF: RF-F3-03 (CA-F3-03-04). D-FE-47.
  - Depende de: T-FE-90, T-FE-91.
  - Hecho cuando: el test `CA-F3-03-04` abre un detalle desde `?sort=newest&only_covering_required_skills=true&stage=in_review&page=2`, pulsa "Volver" y recupera esa URL y esa misma petición; el botón Atrás del navegador da el mismo resultado; un detalle abierto directamente vuelve al listado sin parámetros, que pide `best_fit`.

## Fase 6 · Garantías y cierre

Avanzada el 24 de noviembre de 2026 sobre el contrato **simulado** y los handlers de MSW: T-FE-96 y T-FE-97 hechas. Son tests de garantía y pasan sin cambiar código de producción; una mutación temporal (el detalle haciendo un `POST` a `/stage` al cargar) los pone en rojo. El ciclo de sondeo de T-FE-96 se comprueba en `ApplicationDetailPolling.test.tsx` con relojes falsos y el resto en `NoAutomaticStageChange.test.tsx`. T-FE-98 a T-FE-100 siguen pendientes porque no se pueden cerrar todavía: T-FE-98 y T-FE-100 dependen de la Fase 7 y del backend real de la 004, y T-FE-99 de T-FE-98 y de capturas y Lighthouse en el MR. Sobre el simulado ya pasan `npm run test` (1431 tests), `npm run lint` y `npm run build`, y `npm run generate:api` no cambia el contenido de los tipos.

- [x] **T-FE-96 · Nada cambia la etapa por sí solo** ⛔
  - RF: RF-F3-04, constitución IV.
  - Depende de: T-FE-89, T-FE-94.
  - Hecho cuando: un test abre el listado y el detalle, cambia orden y casilla y deja pasar un ciclo de sondeo, y MSW no registra ninguna petición a `/stage` ni a `/reject`; los botones de etapa son los mismos que en la 002.

- [x] **T-FE-97 · El seguimiento no muestra nada de F3**
  - RF: RF-B-08 (CA-API-45).
  - Depende de: T-FE-67.
  - Hecho cuando: el test `CA-API-45` de `TrackingPage` con MSW devolviendo por error `fit_score`, `covers_all_required_skills` y `fit` comprueba que el DOM no contiene la puntuación, estados por requisito ni ningún texto `fit.*`.

- [ ] **T-FE-98 · Job `frontend-contract` en verde** ⛔
  - RF: CA-API-47, constitución XI.
  - Depende de: T-FE-82 a T-FE-95 y T-FE-103 (Fase 7).
  - Hecho cuando: en el MR, `npm run generate:api` no produce diff, y `npm run test`, `npm run lint`, `npm run build` y el job `frontend-contract` pasan sin avisos nuevos (RNF-FE-02).

- [ ] **T-FE-99 · Revisión adaptable y Lighthouse**
  - RF: RNF-FE-03 a RNF-FE-07.
  - Depende de: T-FE-98.
  - Hecho cuando: el MR adjunta capturas del listado (columna, selector, casilla, paginación) y del bloque de encaje a 360, 768 y 1280 px sin scroll horizontal, y Lighthouse sobre `vite preview` con Accessibility ≥ 95 y Performance ≥ 90; el contraste de las marcas es ≥ 4,5:1.

- [ ] **T-FE-100 · Paso 5 de la demo contra el backend real** ⛔
  - RF: RF-F3-01, RF-F3-02, RF-F3-03, RF-F3-04.
  - Depende de: T-FE-99, T-FE-103 (Fase 7) y el backend de la 004 en local (`docker compose up` con el seed de demo).
  - Hecho cuando: con `VITE_ENABLE_MOCKS` vacío, en `es` y en `en`, la vacante "Backend Python semi-senior" abre ordenada por encaje, la casilla filtra, el detalle explica cada requisito con enlaces que abren GitHub en pestaña nueva y volver conserva los filtros; el MR adjunta capturas y las peticiones de DevTools con `sort=best_fit`.

## Fase 7 · Actualización al contrato real de la 004 ⛔

Añadida el 23 de noviembre de 2026. Las Fases 3 a 6 se construyen contra el contrato simulado `frontend/openapi/applications.mock.json` (ampliado con F3 en T-FE-81) y contra los handlers de MSW. Esta fase lo cambia por el `/openapi.json` real cuando el backend de la 004 lo publique. Requiere antes la Fase 6 de la 003 (T-FE-58 a T-FE-61), que trae los endpoints de postulaciones al contrato real. Ninguna tarea se cierra antes.

Hecha el 24 de noviembre de 2026, con el backend de la 004 ya en `main` (!44). El contrato simulado ya lo había retirado `0705e24`: F3 vivía escrito a mano en `src/lib/api/pendingContract.ts`, así que esta fase sustituye esos tipos por los generados. Exportar `/openapi.json` desde `backend/` y regenerar `types.gen.ts` no cambia nada respecto a lo que hay en el repo. Diferencias con el provisional (las de `backend/plan.md` §6.3, más dos de validación) y su cambio:

| Diferencia | Contrato real | Provisional | Cambio |
|---|---|---|---|
| Nombres de esquema | `FitDetail`, `FitCount`, `FitRequirement` | `ApplicationFit`, `FitCoverageCount`, `FitRequirement` | Fuera de `pendingContract.ts`; `wire.ts`, MSW y tests usan `AppSchemas['FitDetail']`. Los tipos de dominio conservan sus nombres |
| Última actividad del requisito | `latest_activity_at` | `last_activity_at` | `wire.ts` lo lee como `lastActivityAt` (mismo nombre de dominio que la 003); handlers y tests lo escriben con el nombre real |
| Evidencias de cuentas sin verificar | No hay campo: la puntuación usa `evidence_level` (spec Q-09) | `unverified_evidence_count` | Se quitan `unverifiedEvidenceCount`, el aviso de `FitRequirementRow` y la clave `fit.unverifiedEvidenceNotice` (quedan 20 claves `fit.*`, las de la spec §10.2). `FIT_E` pasa a ser "solo Docker declarado", que da los mismos 3,57 |
| Puntuación en el detalle | Solo dentro de `fit` | También `fit_score` y `covers_all_required_skills` en el nivel superior, opcionales | `fromWireApplicationDetail` los lee de `fit` |
| Obligatoriedad | `fit_score`, `covers_all_required_skills` (resumen) y `fit` (detalle) obligatorios y nulables | Opcionales | Sin valores por defecto en `wire.ts` |
| `sort` por defecto en la API | `newest` (spec Q-05) | — | Nada: el panel siempre envía `sort`; MSW ya usaba `newest` |
| Códigos de `422` del listado | `fields.sort = ['enum']`, `fields.only_covering_required_skills = ['literal_error']`, los dos si fallan los dos | `validation_error` en cada campo, solo el primero | MSW devuelve los códigos reales y los dos campos |

Sin rutas ni códigos de error nuevos.

- [x] **T-FE-101 · Regenerar los tipos reales con F3 y medir las diferencias** ⛔
  - RF: transversal, constitución XI (CA-API-47).
  - Depende de: backend de la 004 en `main` con `frontend/openapi/openapi.json` actualizado y T-FE-61 de la 003.
  - Hecho cuando: `npm run generate:api` deja en `types.gen.ts` `ApplicationSort`, `MatchExplanation`, `fit` en el detalle, `/stage` y `/reject`, y `fit_score` y `covers_all_required_skills` en el resumen; una segunda ejecución no produce diff; el MR lista cada diferencia entre esos esquemas y los del simulado de T-FE-81 (nombres, nulabilidad, enums, parámetros y códigos de error).

- [x] **T-FE-102 · `wire.ts`, handlers y fixtures sobre los tipos reales** ⛔
  - RF: RF-F3-01, RF-F3-02, RF-F3-03.
  - Depende de: T-FE-101.
  - Hecho cuando: los tipos de F3 de `wire.ts` y los handlers de MSW se derivan de `types.gen.ts` en lugar de `applications.mock.gen.ts`; cada diferencia de T-FE-101 tiene su cambio en `wire.ts`, en los handlers o en `fitFixtures.ts`; `applicationWire.test.ts`, `applicationsContract.test.ts`, `applicationHandlers.test.ts` y `recruiterApplicationsApi.test.ts` pasan contra los tipos reales y los tipos de dominio (`camelCase`) no cambian, salvo lo que la spec obligue.

- [x] **T-FE-103 · Retirar F3 del contrato simulado** ⛔
  - RF: constitución XI.
  - Depende de: T-FE-102.
  - Hecho cuando: los esquemas y parámetros de F3 añadidos en T-FE-81 desaparecen de `applications.mock.json` (o el archivo entero, si T-FE-61 de la 003 ya lo retiró), `npm run generate:api:mock` no deja rastro de F3 y `npm run test`, `npm run lint` y `npm run build` pasan.

## Trazabilidad RF → tareas

| RF | Tareas |
|---|---|
| RF-F3-01 | T-FE-64, T-FE-69, T-FE-70, T-FE-73, T-FE-74, T-FE-82, T-FE-85, T-FE-100 |
| RF-F3-02 | T-FE-65 a T-FE-68, T-FE-70 a T-FE-74, T-FE-76, T-FE-77, T-FE-82, T-FE-85, T-FE-91 a T-FE-94, T-FE-100 |
| RF-F3-03 | T-FE-64, T-FE-69, T-FE-75, T-FE-78 a T-FE-80, T-FE-83 a T-FE-90, T-FE-95, T-FE-100 |
| RF-F3-04 | T-FE-93, T-FE-96, T-FE-100 |
| RF-B-08 | T-FE-97 |
| RF-B-10 / RNF-FE-01 | T-FE-65 a T-FE-68 |
| Contrato (CA-API-47) | T-FE-81, T-FE-82, T-FE-98, T-FE-101 a T-FE-103 |
| RNF-FE-02 a RNF-FE-07 | T-FE-98, T-FE-99 |
