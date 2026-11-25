# Tasks · 005 Retroalimentación al candidato descartado (F6) · Frontend

Versión 0.1 · 24 de noviembre de 2026 · Aniel, revisa Raúl
Ruta en el repo: `specs/005-retroalimentacion/frontend/tasks.md`

Fuente: `specs/005-retroalimentacion/frontend/plan.md` (v0.1) y `specs/005-retroalimentacion/spec.md` (v0.2). Estado: **propuesta**. No se escribe código hasta que la spec y el plan estén aprobados (constitución I).

## Convenciones

- Cada tarea dura **menos de 30 min**. Van en orden de dependencia: una tarea no se empieza hasta que las de su línea "Depende de" estén en verde.
- `[ ]` pendiente · `[x]` hecha. Una tarea se marca `[x]` cuando pasan sus tests, `npm run lint` y `npm run build` (constitución VII).
- **RF**: requisitos y criterios `CA` que cubre la tarea, y la decisión del plan (`D-FE-…`) que aplica.
- **Hecho cuando**: condición verificable. Los tests llevan el id del criterio en el nombre.
- ⛔: depende del contrato real del backend de la 005. No se cierra hasta que ese contrato esté en `main`.
- ⚠️: depende de una pregunta que el plan deja abierta (plan §9). Si la revisión la cambia, la tarea se reescribe antes de empezarla.
- Requiere en `main` el frontend de la 002, la 003 y la 004 (D-FE-53, `features/fit`, `applicationListParams`).
- Ninguna dependencia nueva (constitución X).

## Fase 0 · Textos y códigos de error (sin contrato)

- [x] **T-FE-104 · Códigos de error de F6**
  - RF: RF-F6-04.6, RF-F6-02.21, constitución IX.
  - Depende de: —.
  - Hecho cuando: `API_ERROR_CODES` incluye `feedback_already_published`, `feedback_has_edits` y `application_not_rejected`; `ERROR_MESSAGE_KEYS` tiene una clave `errors.*` para cada uno, redactada en `es.json` y `en.json`; `errors.test.ts` y `errorMessages.test.tsx` comprueban que `normalizeError` reconoce los tres códigos y que `errorMessageKey` devuelve su clave.

- [x] **T-FE-105 · Claves `feedback.*` del panel**
  - RF: RF-F6-T.1 (CA-F6-T-01), RF-F6-02, RF-F6-04, RF-F6-05; plan §6.
  - Depende de: —.
  - Hecho cuando: `es.json` y `en.json` tienen todas las claves `feedback.*` de la tabla del plan §6 (título, ayuda, `generatedAt` con `{{date}}`, fallo de generación, los cuatro avisos `fallback.*`, `withoutAnalysis`, `learningPathShortened`, editor, `counter` con `{{count}}` y `{{max}}`, `issues.*`, `actions.*`, los dos diálogos, éxitos, vista publicada y `overdueBadge`), y ninguna está vacía. Además, `recruiterApplications.rejectDialog.rejecting` dice "Descartando y preparando el borrador…". `dictionaryParity.test.ts` pasa.

- [x] **T-FE-106 · Claves `tracking.feedback.*` del candidato**
  - RF: RF-F6-04.8, RF-F6-T.1.
  - Depende de: —.
  - Hecho cuando: existen `tracking.feedback.title` y `tracking.feedback.publishedOn` (con `{{date}}`) en los dos idiomas; `tracking.stageDescriptions.rejected` remite a la retroalimentación de debajo; pasan la paridad y `noHardcodedText.test.ts`.

- [x] **T-FE-107 · Palabras prohibidas en los textos de F6**
  - RF: CA-F6-T-01, RF-F6-02.6, constitución IV.
  - Depende de: T-FE-105, T-FE-106.
  - Hecho cuando: el test de la regex de la 004 se amplía a `feedback.*` y `tracking.feedback.*`; un caso del test mete a propósito "no sabe" en una copia del diccionario y comprueba que el test falla.

## Fase 1 · Tipos y funciones puras (sin contrato)

- [x] **T-FE-108 · Tipos de dominio provisionales de F6**
  - RF: RF-F6-02, RF-F6-04, RF-F6-05; plan §4.1.
  - Depende de: —.
  - Hecho cuando: `wire.ts` exporta `FeedbackSource`, `FeedbackFallbackReason`, `RecruiterFeedback`, `PublishedFeedback`, `SaveFeedbackRequest`, `PublishFeedbackRequest` y `GenerateFeedbackRequest`. `ApplicationSummary` y `ApplicationDetail` declaran `feedbackOverdue: boolean`, `ApplicationDetail` declara `feedback: RecruiterFeedback | null` y `ApplicationTracking` declara `feedback: PublishedFeedback | null`. `tsc -b` pasa, y un comentario indica que estos tipos se sustituyen en T-FE-139.

- [x] **T-FE-109 · `countFeedbackCharacters` y `validateFeedbackText`**
  - RF: RF-F6-04.2 (CA-F6-04-02). D-FE-60.
  - Depende de: —.
  - Hecho cuando: un test `CA-F6-04-02` comprueba que `''`, `'   \n'`, 8 001 puntos de código y un texto con `\u0000` devuelven `empty`, `empty`, `tooLong` y `nullCharacter`. También comprueba que 8 000 caracteres con emojis (más de 8 000 unidades UTF-16) devuelven `null`, y que `<b>hola</b>` devuelve `null`, porque el HTML lo decide el servidor.

- [x] **T-FE-110 · `feedbackViewMode`**
  - RF: RF-F6-02.10, RF-F6-04.6, RF-F6-04.12.
  - Depende de: T-FE-108.
  - Hecho cuando: un test comprueba los tres casos. Con `publishedAt` devuelve `published`, aunque `text` sea nulo. Sin `publishedAt` y con `text` nulo devuelve `generationFailed`. Sin `publishedAt` y con texto devuelve `draft`.

- [x] **T-FE-111 · `feedbackNoticeKeys`**
  - RF: RF-F6-02.17, RF-F6-02.18, RF-F6-03.5, RF-F6-04.12 (CA-F6-02-12, 13, 14, CA-F6-03-04). D-FE-65.
  - Depende de: T-FE-105, T-FE-108.
  - Hecho cuando: un test comprueba lo siguiente:
    - cada `fallbackReason` da su clave;
    - `source = llm` sin otras marcas da una lista vacía;
    - las tres marcas juntas salen en el orden fijo (origen, sin F1, ruta acortada);
    - con `publishedAt` la lista siempre está vacía.

- [x] **T-FE-112 · `splitTextIntoLinkSegments`**
  - RF: RF-F6-04.9 (CA-F6-04-09). D-FE-63.
  - Depende de: —.
  - Hecho cuando: un test `CA-F6-04-09` comprueba lo siguiente:
    - `https://ejemplo.dev/curso.` da un enlace sin el punto final;
    - `(ver https://a.dev/x)` deja fuera el paréntesis de cierre;
    - `http://` sin dominio queda como texto;
    - `javascript:alert(1)`, `data:text/html,…` y `ftp://…` quedan como texto;
    - un texto sin URLs da un único segmento;
    - unir los `value` de todos los segmentos reproduce el texto original exacto.

## Fase 2 · Contrato simulado, API y MSW

- [x] **T-FE-113 · F6 en el contrato pendiente** ⚠️
  - RF: constitución XI; plan §3 (pendiente del plan de backend, riesgo 1).
  - Depende de: T-FE-108.
  - Reescrita antes de empezarla (24-11-2026): `applications.mock.json` y `npm run generate:api:mock` ya no existen. Desde T-FE-27.05, lo que el backend aún no publica vive en `lib/api/pendingContract.ts` (patrón de la 003 y la 004), y F6 sigue el mismo patrón (plan §9, riesgo 5).
  - Hecho cuando: `pendingContract.ts` declara los enums `FeedbackSource` y `FeedbackFallbackReason`, `RecruiterFeedback` (bloque `feedback` del detalle), `PublishedFeedback` (`{text, published_at}` del seguimiento), los cuerpos `SaveFeedbackRequest`, `PublishFeedbackRequest` y `GenerateFeedbackRequest`, y `feedback_overdue` y `feedback` como campos opcionales del resumen, el detalle y el seguimiento. `PENDING_FEEDBACK_OPERATIONS` declara las rutas `PUT …/feedback`, `POST …/feedback/generate` y `POST …/feedback/publish`, que responden `ApplicationDetail`, con sus `409`/`422`. `applicationsContract.test.ts` comprueba las formas, que todos los códigos de error están en `API_ERROR_CODES` y que ningún esquema ni ruta de F6 está aún en el `openapi.json` real.

- [x] **T-FE-114 · Mapeos de `wire.ts` y barrera del seguimiento**
  - RF: RF-F6-04.10 (CA-F6-04-10), RF-F6-05.1.
  - Depende de: T-FE-113.
  - Hecho cuando: `applicationWire.test.ts` cubre los mapeos de `snake_case` a `camelCase`:
    - el bloque `feedback` y `feedback_overdue`, en el detalle y en el resumen;
    - `feedback: null` en el detalle;
    - un seguimiento cuyo `feedback` trae además `source`, `fallback_reason`, `internal_note` y `fit_score`, del que `fromWireTracking` copia solo `text` y `publishedAt`.

  Además, los mapeos de las tres peticiones envían `{ text }` y `{ discard_edits }`.

- [x] **T-FE-115 · Peticiones de F6 y espera larga**
  - RF: RF-F6-02.1, RF-F6-02.20, RF-F6-04.1, RF-F6-04.4. D-FE-57.
  - Depende de: T-FE-114.
  - Hecho cuando: `recruiterApplicationsApi` exporta `saveFeedbackRequest`, `generateFeedbackRequest` y `publishFeedbackRequest`. `rejectRequest` y `generateFeedbackRequest` pasan `timeoutMs: 30000`. `recruiterApplicationsApi.test.ts` comprueba el método, la ruta y el cuerpo de cada petición, y comprueba con temporizadores falsos que una respuesta a los 14 s no aborta `/reject`. Las peticiones de guardar y publicar siguen con 10 s.

- [x] **T-FE-116 · MSW: estado de F6 y borrador al descartar**
  - RF: RF-F6-02.1, RF-F6-02.10; apoyo a CA-F6-02-01, 09, 12 a 14.
  - Depende de: T-FE-113.
  - Hecho cuando: `state.ts` guarda el bloque `feedback` de cada postulación, y el handler de `/reject` devuelve el detalle con un borrador fijo del fixture. Los interruptores de escenario (`llm`, `template` con cada motivo, `withoutAnalysis`, `shortened`, `totalFailure`, `delayMs`) cambian la respuesta, y `totalFailure` responde `200` con `text: null`. Los fixtures incluyen una postulación pendiente y otra no pendiente (`feedback_overdue`). `applicationHandlers.test.ts` cubre cada escenario.

- [x] **T-FE-117 · MSW: guardar y publicar**
  - RF: RF-F6-04.1, .2, .4, .6 (reglas de la spec §10); RF-F6-04.3, .8.
  - Depende de: T-FE-116.
  - Hecho cuando: los handlers de `PUT …/feedback` y `…/feedback/publish` cumplen la spec §10:
    - `422 validation_error` con un texto vacío, de más de 8 000 caracteres o con el carácter nulo;
    - `422 html_not_allowed` con un texto que contiene `<b>`;
    - `409 feedback_already_published` si ya está publicada;
    - `409 application_not_rejected` si la postulación no está descartada;
    - `edited = true` si el texto cambia.

  Al publicar, el seguimiento pasa a `stage: rejected` con `feedback: {text, published_at}`; antes de publicar, es `in_review` con `feedback: null`. Los tests de los handlers cubren cada regla.

- [x] **T-FE-118 · MSW: generar y regenerar**
  - RF: RF-F6-02.20, .21, .23.
  - Depende de: T-FE-116.
  - Hecho cuando: el handler de `…/feedback/generate` cumple estas reglas:
    - con `discard_edits: false` sobre un borrador editado, responde `409 feedback_has_edits` sin cambiar el texto;
    - con `true`, regenera, pone `edited = false` y actualiza `generated_at` y los avisos;
    - si la retroalimentación está publicada, responde `409 feedback_already_published`;
    - si el escenario `publishDuringGenerate` está activo, la retroalimentación se publica durante el retraso y la respuesta es `409 feedback_already_published`.

  Los tests de los handlers cubren las cuatro reglas.

## Fase 3 · Componentes de `features/feedback`

- [x] **T-FE-119 · `FeedbackOverdueBadge`**
  - RF: RF-F6-05.1 (CA-F6-05-01). D-FE-64.
  - Depende de: T-FE-105.
  - Hecho cuando: un test comprueba que, con `overdue = true`, se ve el texto de `feedback.overdueBadge` en `es` y en `en`, y que con `false` no se pinta nada. La marca es texto visible, no solo color.

- [x] **T-FE-120 · `FeedbackNotices`**
  - RF: RF-F6-02.17, .18, RF-F6-03.5 (CA-F6-02-12, 13, 14, CA-F6-03-04).
  - Depende de: T-FE-111.
  - Hecho cuando: un test de componente pinta cada combinación de avisos en los dos idiomas y comprueba que el aviso de `output_rejected` no menciona URL, habilidad, JSON ni longitud.

- [x] **T-FE-121 · `FeedbackEditor`: campo, contador y validación**
  - RF: RF-F6-04.1, .2 (CA-F6-04-02). D-FE-60.
  - Depende de: T-FE-105, T-FE-109.
  - Hecho cuando: un test de componente comprueba lo siguiente:
    - el `<textarea>` tiene etiqueta y `aria-describedby` hacia el contador y el error;
    - el contador cuenta puntos de código y se formatea con `formatNumber`;
    - con un texto vacío, demasiado largo o con el carácter nulo, Guardar y Publicar muestran el error junto al campo y no llaman a `onSave` ni a `onPublish`;
    - con un texto válido, se llama al callback con el texto.

  Un `errorKey` que llega como prop (por ejemplo, `html_not_allowed`) se muestra sin borrar lo escrito.

- [x] **T-FE-122 · `FeedbackEditor`: acciones y estado ocupado**
  - RF: RF-F6-02.20, RF-F6-04.4. D-FE-59, D-FE-61, D-FE-67.
  - Depende de: T-FE-121.
  - Hecho cuando: un test comprueba lo siguiente:
    - Publicar llama a `onPublish` con el texto local aunque no se haya guardado;
    - Regenerar llama a `onGenerate({ hasUnsavedChanges })` con `true` solo si el texto local difiere del base;
    - con `busy`, los tres botones están deshabilitados y el pulsado muestra su texto de espera.

- [x] **T-FE-123 · `PublishFeedbackDialog` y `DiscardEditsDialog`**
  - RF: RF-F6-04.5 (CA-F6-04-05), RF-F6-02.21. D-FE-66.
  - Depende de: T-FE-105.
  - Hecho cuando: un test `CA-F6-04-05` comprueba lo siguiente en `es` y en `en`:
    - el diálogo de publicar muestra el aviso de que la retroalimentación no se podrá editar;
    - el foco inicial está en Cancelar;
    - `Esc` no cierra mientras `busy`;
    - Confirmar llama a `onConfirm`.

  El diálogo de descartar cambios hace lo mismo con sus claves.

- [x] **T-FE-124 · `FeedbackPublishedView` y `FeedbackGenerationFailed`**
  - RF: RF-F6-02.10, .11, RF-F6-04.6, .12. D-FE-65.
  - Depende de: T-FE-105, T-FE-121.
  - Hecho cuando: un test comprueba que la vista publicada muestra el texto con `whitespace-pre-wrap` y la fecha formateada, sin botones ni avisos, y que no recibe props de avisos. También comprueba que la vista de fallo muestra `feedback.generationFailed`, el botón Generar (que llama a `onGenerate`) y un editor vacío que permite guardar.

- [x] **T-FE-125 · `FeedbackSection`: elección de vista y reinicio del editor**
  - RF: RF-F6-02, RF-F6-04.1, RF-F6-04.12. D-FE-62.
  - Depende de: T-FE-110, T-FE-120, T-FE-122, T-FE-124.
  - Hecho cuando: un test pinta los tres modos con su vista; los avisos aparecen en `draft` y `generationFailed` y no en `published`. Además comprueba lo siguiente sobre el texto local del editor:
    - con el mismo `generatedAt`, `publishedAt` y contador de acciones, se conserva aunque cambie el objeto `feedback`, como pasa con un sondeo;
    - si sube el contador de acciones, se reinicia.

## Fase 4 · Integración en el panel

- [x] **T-FE-126 · Marca de pendiente en el listado**
  - RF: RF-F6-05.1, .3 (CA-F6-05-01, CA-F6-05-03).
  - Depende de: T-FE-114, T-FE-116, T-FE-119.
  - Hecho cuando: los tests `CA-F6-05-01` y `CA-F6-05-03` de `ApplicationListPage` comprueban que la fila con `feedbackOverdue = true` muestra la marca en la celda de etapa, también en una vacante cerrada, y que las filas con `false` no la muestran. A 360 px no aparece scroll horizontal.

- [x] **T-FE-127 · Sección de F6 en el detalle y borrador tras descartar**
  - RF: RF-F6-02.1, .10 (CA-F6-02-01, CA-F6-02-09), RF-F6-05.1.
  - Depende de: T-FE-115, T-FE-116, T-FE-125.
  - Hecho cuando: `ApplicationDetailPage` monta `FeedbackSection` solo con `stage = rejected` y muestra `FeedbackOverdueBadge` junto a `StageBadge`. Los tests comprueban lo siguiente:
    - `CA-F6-02-01`: tras confirmar el descarte, se ve el borrador de la respuesta y MSW registra una sola petición, sin `GET` del detalle;
    - `CA-F6-02-09`: con `totalFailure`, la etapa es "Descartada" y se ve el modo de fallo;
    - el diálogo de descarte muestra el nuevo texto de espera mientras dura la petición.

- [x] **T-FE-128 · Guardar desde el detalle**
  - RF: RF-F6-04.1, .2, RF-F6-02.11 (CA-F6-04-01, CA-F6-04-02, CA-F6-02-10). D-FE-58.
  - Depende de: T-FE-117, T-FE-127.
  - Hecho cuando: los tests comprueban lo siguiente:
    - `CA-F6-04-01`: guardar envía `PUT`, pinta la respuesta con `edited = true` y anuncia `feedback.saved` en la región viva;
    - `CA-F6-02-10`: en el modo de fallo, guardar un texto propio pasa a `draft`;
    - `CA-F6-04-02`: un `422 html_not_allowed` deja el error visible y el texto escrito intacto.

- [x] **T-FE-129 · Publicar desde el detalle**
  - RF: RF-F6-04.4, .5, .6, .12 (CA-F6-04-05, CA-F6-04-06, CA-F6-04-12). D-FE-59, D-FE-67.
  - Depende de: T-FE-117, T-FE-123, T-FE-127.
  - Hecho cuando: los tests comprueban lo siguiente:
    - Publicar abre el diálogo;
    - Cancelar no envía nada;
    - Confirmar envía `/publish` con el texto local sin guardar y pinta la vista publicada sin avisos;
    - un doble clic en Confirmar envía una única petición.

- [x] **T-FE-130 · Generar y regenerar desde el detalle** ⚠️
  - RF: RF-F6-02.20, .21 (CA-F6-02-15, CA-F6-02-16). D-FE-61. Pendiente del riesgo 2 del plan (fallo total al regenerar).
  - Depende de: T-FE-118, T-FE-123, T-FE-127.
  - Hecho cuando: los tests comprueban lo siguiente:
    - `CA-F6-02-15`: regenerar pinta el texto nuevo, el nuevo `generatedAt` y los avisos nuevos;
    - `CA-F6-02-16`, sin cambios locales y con `edited = true`: se envía `discard_edits: false`; tras el `409` se abre el diálogo, Confirmar repite la petición con `true` y Cancelar deja el texto como estaba;
    - `CA-F6-02-16`, con cambios locales: el diálogo aparece antes de la primera petición;
    - si `/generate` responde `503`, se muestra el error y el editor no cambia (lo que supone el plan).

- [x] **T-FE-131 · Conflictos `409` en el detalle**
  - RF: RF-F6-02.23, RF-F6-04.6 (CA-F6-02-18, CA-F6-04-06). D-FE-58.
  - Depende de: T-FE-129, T-FE-130.
  - Hecho cuando: `feedback_already_published` y `application_not_rejected` recargan el detalle en su sitio. Los tests comprueban lo siguiente:
    - `CA-F6-02-18`: con `publishDuringGenerate`, se ve la vista publicada con el texto de la otra pestaña y el aviso de error;
    - `CA-F6-04-06`: guardar sobre una retroalimentación publicada recarga y muestra la vista publicada;
    - una postulación que deja de estar descartada pierde la sección.

- [x] **T-FE-132 · El sondeo no pisa el editor**
  - RF: RF-F6-04.1, RF-F6-02.22. D-FE-62, D-FE-67.
  - Depende de: T-FE-127.
  - Hecho cuando: un test comprueba dos cosas sobre un borrador generado sin F1:
    - con el análisis `running`, lo escrito sigue en el `<textarea>` después de dos sondeos (temporizadores falsos);
    - un sondeo que llega mientras hay una petición de F6 en vuelo no sustituye el detalle.

## Fase 5 · Seguimiento del candidato

- [x] **T-FE-133 · `PublishedFeedback`**
  - RF: RF-F6-04.8, .9 (CA-F6-04-08, CA-F6-04-09). D-FE-56, D-FE-63.
  - Depende de: T-FE-106, T-FE-112.
  - Hecho cuando: los tests de componente comprueban lo siguiente:
    - `CA-F6-04-08`: la fecha sale sin hora, en `es` y en `en`, y cambia al cambiar de idioma;
    - `CA-F6-04-09`: se conservan los saltos de línea; las URL `https` son enlaces con `target="_blank"` y `rel="noopener noreferrer"`; `javascript:` y `<script>` quedan como texto, y el DOM no contiene ningún `<script>` ni ningún `href` que no sea `http(s)`.

  El componente no importa nada de `features/feedback`.

- [x] **T-FE-134 · Retroalimentación en `TrackingPage`**
  - RF: RF-F6-04.3, .8, .10 (CA-F6-04-03, CA-F6-04-08, CA-F6-04-10).
  - Depende de: T-FE-114, T-FE-117, T-FE-133.
  - Hecho cuando: los tests de `TrackingPage` comprueban lo siguiente:
    - `CA-F6-04-03`: con `in_review` y `feedback: null` no aparece la sección;
    - después de publicar, se ven la etapa "Descartada", el texto y la fecha;
    - `CA-F6-04-10`: si MSW devuelve campos internos en `feedback`, el DOM no muestra la nota, los avisos, el origen ni la puntuación.

## Fase 6 · Garantías y cierre

- [x] **T-FE-135 · La interfaz nunca publica sola**
  - RF: RF-F6-05.4 (CA-F6-05-04), constitución IV.
  - Depende de: T-FE-126, T-FE-132.
  - Hecho cuando: un test abre el detalle de una postulación pendiente, deja pasar varios ciclos de sondeo y vuelve al listado, y MSW no registra ninguna petición a `/publish`, a `PUT …/feedback` ni a `/generate`.

- [x] **T-FE-136 · Autenticación y cualquier reclutador**
  - RF: RF-F6-04.11 (CA-F6-04-11).
  - Depende de: T-FE-128 a T-FE-130.
  - Hecho cuando: el test `CA-F6-04-11` comprueba que un `401` en cualquiera de las tres rutas de F6 lleva al login con la vuelta al detalle, con el mismo mecanismo que `global401.test.tsx`. También comprueba que una sesión de un reclutador distinto del que descartó ve y usa los mismos botones.

- [x] **T-FE-137 · Accesibilidad de F6**
  - RF: RNF-FE-05; RF-F6-04.5.
  - Depende de: T-FE-129, T-FE-134.
  - Hecho cuando: `accessibility.test.tsx` cubre lo siguiente sin infracciones nuevas:
    - la sección de F6 en sus tres modos y la retroalimentación del seguimiento;
    - el foco vuelve al título del detalle tras publicar;
    - la marca de pendiente y los avisos son texto.

- [x] **T-FE-138 · Pasos 6 y 7 en `demoJourney.test.tsx`**
  - RF: RF-F6-02, RF-F6-04 (spec §12.4 y §12.6).
  - Depende de: T-FE-131, T-FE-134.
  - Hecho cuando: el recorrido sigue con descartar, editar, publicar y abrir el enlace de seguimiento, en `es` y en `en`. Antes de publicar, el seguimiento muestra "En revisión"; después, "Descartada" con el texto publicado exacto.

## Fase 7 · Contrato real de la 005 ⛔

Estas tareas cambian el contrato simulado (T-FE-113) por el `/openapi.json` real cuando el backend de la 005 lo publique.

Hechas el 24 de noviembre de 2026 en la rama del backend (`feat/005-retroalimentacion-backend`), a la vez que T-BE-04.01 a T-BE-04.05. Diferencias con T-FE-113: ninguna en rutas, forma de la respuesta (detalle completo), nulabilidad, enums ni códigos de error. Solo cambian los nombres de los cuerpos: `FeedbackTextRequest` (guardar y publicar) y `FeedbackGenerateRequest`; `pendingContract.ts` les da los nombres de antes. `feedback`, `feedback_overdue` y los campos de `RecruiterFeedback` son obligatorios, así que `wire.ts` deja de rellenar `feedback_overdue`. `PENDING_FEEDBACK_OPERATIONS` se retira y `applicationsContract.test.ts` comprueba las tres rutas sobre el `openapi.json` real. `applications.mock.json` ya no existía.

- [x] **T-FE-139 · Regenerar los tipos reales con F6 y medir las diferencias** ⛔
  - RF: constitución XI.
  - Depende de: backend de la 005 en `main` con `frontend/openapi/openapi.json` actualizado.
  - Hecho cuando: `npm run generate:api` añade a `types.gen.ts` el bloque `feedback`, `feedback_overdue`, las tres rutas y los códigos de error, y una segunda ejecución no produce diff. El MR lista cada diferencia con T-FE-113 (rutas, nombres, nulabilidad, enums y forma de la respuesta). Si la respuesta no es el detalle completo, se para y se revisa D-FE-58.

- [x] **T-FE-140 · `wire.ts` y MSW sobre los tipos reales** ⛔
  - RF: RF-F6-02, RF-F6-04, RF-F6-05.
  - Depende de: T-FE-139.
  - Hecho cuando: los tipos de F6 de `wire.ts` y los handlers de MSW se derivan de `types.gen.ts`, y cada diferencia de T-FE-139 tiene su cambio. Los tests de `applicationWire`, `applicationsContract`, `applicationHandlers` y `recruiterApplicationsApi` pasan sin cambiar los tipos de dominio, salvo lo que obligue la spec.

- [x] **T-FE-141 · Retirar F6 del contrato simulado** ⛔
  - RF: constitución XI.
  - Depende de: T-FE-140.
  - Hecho cuando: lo que T-FE-113 añadió a `applications.mock.json` desaparece y `npm run generate:api:mock` no deja rastro de F6. Pasan `npm run test`, `npm run lint`, `npm run build` y el job `frontend-contract`, sin avisos nuevos (RNF-FE-02).

Evidencia de T-FE-142 y T-FE-143 (24 nov), contra el backend real de esta rama en local (base `nexotech_005` aparte, seed de demo, `VITE_ENABLE_MOCKS` vacío), con Chrome sin interfaz:

- **Adaptable:** capturas a 360, 768 y 1280 px del borrador con el aviso de plantilla, el diálogo de publicar, la vista publicada, la marca de pendiente en el listado y en el detalle, y la retroalimentación del seguimiento, en `es` y en `en`. Ninguna tiene scroll horizontal. Capturas en el MR.
- **Lighthouse** sobre `vite preview` (build de producción): detalle con borrador, listado con la marca y seguimiento publicado dan Accessibility 100 y Performance 96–98, en móvil y en escritorio.
- **Contraste:** la marca de pendiente y el aviso de plantilla, 7,24:1 sobre el fondo (tema claro).
- **Pasos 6 y 7 sin LLM**, en `es` y en `en`: descartar (`/reject` 100–126 ms, borrador de plantilla con el aviso `no_llm_configured`), editar y guardar (`edited = true`), publicar desde el diálogo y leer en el seguimiento el texto editado exacto, con la etapa "Finalizada" / "Closed". Un descarte con `rejected_at` de hace 4 días muestra la marca de pendiente solo en esa fila.
- **Con LLM:** pendiente. La clave de DeepSeek solo está en FastAPI Cloud; se completa tras desplegar.

- [x] **T-FE-142 · Revisión adaptable y Lighthouse**
  - RF: RNF-FE-03 a RNF-FE-07.
  - Depende de: T-FE-141.
  - Hecho cuando: el MR adjunta capturas a 360, 768 y 1280 px del editor, los avisos, el diálogo de publicar, la marca del listado y la retroalimentación del seguimiento, sin scroll horizontal. Lighthouse sobre `vite preview` da Accessibility ≥ 95 y Performance ≥ 90, y los avisos y la marca tienen un contraste de al menos 4,5:1.

- [ ] **T-FE-143 · Pasos 6 y 7 contra el backend real, con y sin LLM** ⛔
  - RF: RF-F6-02, RF-F6-04, RF-F6-05 (spec §12.4, §12.5 y §12.6).
  - Depende de: T-FE-142 y el backend de la 005 en local (`docker compose up` con el seed de demo).
  - Hecho cuando: con `VITE_ENABLE_MOCKS` vacío y en los dos idiomas se completa el recorrido: descartar, ver el borrador antes de que se agote el tiempo del cliente, editar, publicar y leer la retroalimentación en el enlace de seguimiento. Se hace una vez con el LLM configurado y otra sin él (con la plantilla y su aviso). El MR adjunta capturas y la duración de `/reject` medida en DevTools.

## Trazabilidad RF → tareas

| RF | Tareas |
|---|---|
| RF-F6-02 (borrador) | T-FE-104, T-FE-105, T-FE-108, T-FE-110, T-FE-111, T-FE-115, T-FE-116, T-FE-118, T-FE-120, T-FE-122, T-FE-124, T-FE-125, T-FE-127, T-FE-130 a T-FE-132, T-FE-138, T-FE-143 |
| RF-F6-03 (ruta) | T-FE-111, T-FE-120 |
| RF-F6-04 (revisión y publicación) | T-FE-104 a T-FE-106, T-FE-108 a T-FE-110, T-FE-112, T-FE-114, T-FE-115, T-FE-117, T-FE-121 a T-FE-125, T-FE-128, T-FE-129, T-FE-131 a T-FE-134, T-FE-136 a T-FE-138, T-FE-143 |
| RF-F6-05 (pendientes) | T-FE-105, T-FE-108, T-FE-114, T-FE-116, T-FE-119, T-FE-126, T-FE-127, T-FE-135, T-FE-143 |
| RF-F6-T.1 (bilingüe) | T-FE-104 a T-FE-107 |
| Constitución IV | T-FE-107, T-FE-135 |
| Constitución XI (contrato) | T-FE-113, T-FE-114, T-FE-139 a T-FE-141 |
| RNF-FE-02 a RNF-FE-07 | T-FE-137, T-FE-141, T-FE-142 |
