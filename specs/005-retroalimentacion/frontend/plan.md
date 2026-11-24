# Plan frontend · 005 Retroalimentación al candidato descartado (F6)

Versión 0.1 · 24 de noviembre de 2026 · Aniel, revisa Raúl
Ruta en el repo: `specs/005-retroalimentacion/frontend/plan.md`

Estado: **borrador para revisar**. Se basa en `specs/005-retroalimentacion/spec.md` v0.2 (también en borrador). Todavía no hay `backend/plan.md` de la 005, así que el contrato de §3 es una **propuesta del frontend**: si el backend lo cierra de otra forma, se corrige este plan antes de tocar código. No se escribe código hasta que la spec y este plan estén aprobados (constitución I). Precedencia: constitución → `docs/producto.md` y RNF → `spec.md` de la 005 → este plan. Si algo aquí contradice la spec, manda la spec.

## 1. Alcance y punto de partida

### 1.1. Qué cubre este plan

La parte visible de F6: el borrador en el detalle del panel (pasos 6 de la demo), la marca de "pendiente de publicar" en el listado y en el detalle, y la retroalimentación publicada en el seguimiento del candidato (paso 7). El frontend **no monta ni redacta nada**: pinta y edita el texto que devuelve el backend. La plantilla, las frases fijas, la validación de la prosa del LLM, la ruta de aprendizaje y el cálculo de `feedback_overdue` son del backend.

| RF | Parte que cubre el frontend | Criterios con trabajo en frontend |
|---|---|---|
| RF-F6-02 (borrador) | Mostrar el borrador que devuelve `/reject` sin pedir otra vez el detalle; estado "No se pudo generar" con **Generar**; **Regenerar** con la confirmación del `409 feedback_has_edits`; avisos de la última generación; espera larga del LLM | CA-F6-02-01, 09, 10, 12, 13, 14 (avisos), 15 (avisos y fecha), 16, 18 |
| RF-F6-03 (ruta) | Solo el aviso de ruta acortada; la ruta llega dentro del texto | CA-F6-03-04 (aviso) |
| RF-F6-04 (revisión y publicación) | Editor de texto plano con contador, validación previa, guardar, publicar con confirmación, vista de solo lectura tras publicar, manejo de `409`; en el seguimiento, texto, fecha y enlaces seguros | CA-F6-04-01, 02, 03, 05, 06, 08, 09, 10, 11, 12 |
| RF-F6-05 (pendientes) | Marca visible en la fila del listado y en el detalle a partir de `feedbackOverdue` | CA-F6-05-01 (interfaz), CA-F6-05-03 (sin marca) |
| RF-F6-T.1 / constitución IX | Claves `feedback.*` y `tracking.feedback.*` en `es` y `en`, y los cuatro códigos de error nuevos en `errors.*` | CA-F6-T-01 (parte de interfaz) |
| Constitución IV | La interfaz nunca publica sola: ni al cargar, ni al sondear, ni al vencer el plazo | CA-F6-05-04 (barrera en el cliente) |
| Contrato (constitución XI) | Tipos del bloque `feedback` y de `feedback_overdue` | Job `frontend-contract` |

### 1.2. Supuestos

- El frontend de la 002 (detalle, `/reject`, `RejectDialog`, seguimiento), la 003 (sondeo del análisis) y la 004 (`features/fit`, `applicationListParams`, D-FE-53) **ya están en `main`**. Este plan los amplía; no crea rutas de la aplicación.
- Se mantienen D-FE-01 a D-FE-54: organización por feature, router propio, i18n propio con `translateWithValues`, cliente `fetch` centralizado, `wire.ts` como única frontera `snake_case` → `camelCase`, `ConfirmDialog` sobre `<dialog>`, sin estado optimista, sin E2E automatizado y **ninguna dependencia nueva**.
- El contrato de las postulaciones sigue tipándose con `openapi/applications.mock.json` → `applications.mock.gen.ts` (riesgo 4 del plan de la 004). F6 se añade a ese contrato simulado hasta que el backend de la 005 publique su `/openapi.json`; entonces se regenera `types.gen.ts` y se borra lo simulado que sobre.

### 1.3. Fuera del alcance

Lo excluye la spec §3 y no se construye: publicar sola o por plazo, editar o retirar lo publicado, regenerar tras publicar, revertir el descarte, enviar por otro canal, respuesta del candidato, historial o deshacer, control de versiones entre pestañas, traducción del texto, Markdown o HTML, filtro de pendientes, aviso de incoherencia motivo/F3, RF-F3-05 y elegir proveedor LLM.

Tampoco se hace en el frontend, porque no lo pide la spec (constitución II):

- Previsualizar o montar el borrador en el cliente, ni repetir la plantilla.
- Avisar al salir de la página con cambios sin guardar (`beforeunload`). Se anota en §9.
- Guardado automático del borrador mientras se escribe.

## 2. Módulos

| Módulo | Responsabilidad | RF que cubre | Depende de |
|---|---|---|---|
| **`features/feedback/` (nuevo)** | Panel del reclutador. `FeedbackSection` (elige la vista según el estado); `FeedbackEditor` (`<textarea>`, contador, **Guardar**, **Publicar**, **Regenerar**); `FeedbackGenerationFailed` ("No se pudo generar el borrador" + **Generar** + editor vacío); `FeedbackPublishedView` (texto de solo lectura y fecha, sin avisos); `FeedbackNotices`; `PublishFeedbackDialog` y `DiscardEditsDialog` (sobre `ConfirmDialog`); `FeedbackOverdueBadge`. Funciones puras: `feedbackViewMode`, `feedbackNoticeKeys`, `validateFeedbackText`, `countFeedbackCharacters` | RF-F6-02, RF-F6-03 (aviso), RF-F6-04, RF-F6-05 | `features/i18n`, `components/ui`, `lib/api/wire` (tipos) |
| `features/recruiter-applications/` (amplía) | `ApplicationDetailPage`: monta `FeedbackSection` si `stage = rejected`, orquesta las peticiones de F6 con el mismo cerrojo `pendingRef` / `actionSeqRef` que las de etapa, sustituye el detalle por cada respuesta y recarga en su sitio ante `409` de F6; muestra `FeedbackOverdueBadge` junto a `StageBadge`. `ApplicationListPage`: la marca en la celda de etapa. `recruiterApplicationsApi`: `saveFeedbackRequest`, `generateFeedbackRequest`, `publishFeedbackRequest` y `rejectRequest` con espera larga. `RejectDialog`: texto de espera "Descartando y preparando el borrador…" | RF-F6-02, RF-F6-04, RF-F6-05 | `features/feedback`, `lib/api`, `auth`, `i18n` |
| `features/applications/` (seguimiento, amplía) | `TrackingPage` monta `PublishedFeedback` solo si `feedback` no es nulo. `PublishedFeedback`: texto con saltos de línea, enlaces `http`/`https` seguros y fecha sin hora. Función pura `splitTextIntoLinkSegments` | RF-F6-04.3, .8, .9, .10 | `features/i18n` |
| `lib/api/` | En `wire.ts`: `RecruiterFeedback`, `PublishedFeedback`, `feedbackOverdue`, peticiones y mapeos. En `errors.ts`: `feedback_already_published`, `feedback_has_edits`, `application_not_rejected` (`html_not_allowed` y `validation_error` ya existen). `applications.mock.json` ampliado y tipos regenerados | Todos; constitución XI | Contrato §3 |
| `features/i18n/errorMessages.ts` | Clave `errors.*` por cada código nuevo | RF-F6-04.6, RF-F6-02.21 | — |
| `locales/es.json`, `locales/en.json` | Espacios `feedback.*` (panel) y `tracking.feedback.*` (candidato), redactados en cada idioma | RF-F6-T.1 | — |
| `test/msw/` | `state.ts` guarda por postulación el bloque `feedback`; handlers de `/reject`, `PUT /feedback`, `/feedback/generate` y `/feedback/publish` con las reglas de `409`/`422` de la spec §10; interruptores de escenario (LLM, plantilla, sin F1, ruta acortada, fallo total, retraso); fixtures de pendiente y no pendiente; el seguimiento devuelve `feedback` y `stage` según la publicación | Soporte de todos los tests | Contrato §3 |
| `app/` | **Sin cambios** de rutas. Solo se amplía `demoJourney.test.tsx` con los pasos 6 y 7 | — | — |

Regla de importación: `features/feedback` no llama a la API, no conoce la sesión ni el router; recibe el bloque `feedback` ya normalizado y emite callbacks (`onSave(text)`, `onPublish(text)`, `onGenerate(discardEdits)`). Las peticiones viven en `recruiter-applications`, como las de etapa (mismo patrón que D-FE-44). `PublishedFeedback` vive en `applications` y **no** importa nada de `features/feedback`: la vista del candidato no puede arrastrar por error avisos ni origen del panel (RF-F6-04.10).

## 3. Contrato que consume (propuesta, pendiente del plan de backend)

La spec deja las rutas exactas al plan (spec, cabecera de §6). Esta es la forma que necesita la interfaz; el backend puede renombrar, pero no quitar nada sin revisar este plan.

| Método y ruta | Cuerpo | Respuesta | Uso en la interfaz | RF |
|---|---|---|---|---|
| `POST /v1/recruiter/applications/{id}/reject` (existente) | El de la 002 | `ApplicationDetail` con `feedback` ya generado (o con `text = null` si falló todo) | Pintar el borrador sin `GET` extra | RF-F6-02.1, .10 |
| `GET /v1/recruiter/applications/{id}` (existente) | — | `ApplicationDetail` con `feedback` y `feedback_overdue` | Detalle y sondeo | RF-F6-02, RF-F6-05 |
| `GET /v1/recruiter/job-openings/{id}/applications` (existente) | — | Cada resumen con `feedback_overdue` | Marca en la fila | RF-F6-05.1 |
| `PUT /v1/recruiter/applications/{id}/feedback` (nueva) | `{ text }` | `ApplicationDetail` | Guardar | RF-F6-04.1, .2, RF-F6-02.11 |
| `POST /v1/recruiter/applications/{id}/feedback/generate` (nueva) | `{ discard_edits: boolean }` | `ApplicationDetail` | Generar y regenerar | RF-F6-02.20, .21, .23 |
| `POST /v1/recruiter/applications/{id}/feedback/publish` (nueva) | `{ text }` | `ApplicationDetail` | Publicar el texto del editor | RF-F6-04.4, .6 |
| `GET /v1/applications/tracking` (existente) | — | `feedback: { text, published_at } \| null`; `stage` según `candidate_visible_stage` | Vista del candidato | RF-F6-04.3, .8, .10 |

Que las tres rutas nuevas respondan el `ApplicationDetail` completo es la continuación de D-FE-53 (§5, D-FE-58). Errores que trata la interfaz: `409 feedback_already_published`, `409 feedback_has_edits`, `409 application_not_rejected`, `422 validation_error`, `422 html_not_allowed`, más los existentes (`401`, `404 application_not_found`, `503`, red).

## 4. Modelo de datos del cliente

### 4.1. Tipos de dominio (en `wire.ts`)

| Tipo | Campos | Origen | RF |
|---|---|---|---|
| `FeedbackSource` | `'llm' \| 'template'` | Enum del contrato | RF-F6-02.14, .17 |
| `FeedbackFallbackReason` | `'no_llm_configured' \| 'llm_error' \| 'llm_timeout' \| 'output_rejected'` | Enum del contrato | RF-F6-02.17 |
| `RecruiterFeedback` | `text: string \| null`, `source: FeedbackSource \| null`, `fallbackReason: FeedbackFallbackReason \| null`, `generatedWithoutAnalysis: boolean`, `learningPathShortened: boolean`, `generatedAt: string \| null`, `edited: boolean`, `publishedAt: string \| null` | `feedback` del detalle (columnas de la spec §6, "Datos que añade la 005") | RF-F6-02, RF-F6-03.5, RF-F6-04 |
| `ApplicationSummary` (amplía) | `feedbackOverdue: boolean` | Elemento del listado | RF-F6-05.1 |
| `ApplicationDetail` (amplía) | `feedback: RecruiterFeedback \| null` (nulo si la postulación no está `rejected`), `feedbackOverdue: boolean` | Detalle, `/reject` y rutas de F6 | RF-F6-02, RF-F6-05 |
| `PublishedFeedback` | `text: string`, `publishedAt: string` | `feedback` del seguimiento | RF-F6-04.8, .10 |
| `ApplicationTracking` (amplía) | `feedback: PublishedFeedback \| null` | Seguimiento | RF-F6-04.3 |
| `SaveFeedbackRequest` / `PublishFeedbackRequest` | `{ text: string }` | Cuerpo de `PUT` y `/publish` | RF-F6-04.1, .4 |
| `GenerateFeedbackRequest` | `{ discardEdits: boolean }` | Cuerpo de `/generate` | RF-F6-02.21 |

`fromWireTracking` copia **solo** `text` y `published_at` del bloque `feedback`, aunque la API enviara más campos: es la barrera del cliente para RF-F6-04.10 (como CA-API-45 en la 004). La nota interna sigue viviendo solo en `ApplicationDetail.rejectionInternalNote`; ningún tipo de F6 la incluye (RF-F6-02.8).

### 4.2. Modelos locales

| Modelo | Forma conceptual | Dónde vive | RF |
|---|---|---|---|
| `FeedbackViewMode` | `'generationFailed' \| 'draft' \| 'published'`: `published` si hay `publishedAt`; `generationFailed` si `text` es nulo y no está publicada; `draft` en otro caso | `feedback/feedbackViewMode.ts` | RF-F6-02.10, RF-F6-04.6, .12 |
| `FeedbackNoticeKey[]` | Lista ordenada de avisos de la última generación: origen plantilla con su motivo (`feedback.notices.fallback.<reason>`), sin datos de F1, ruta acortada. Vacía si está publicada | `feedback/feedbackNoticeKeys.ts` | RF-F6-02.17, .18, RF-F6-03.5, RF-F6-04.12 |
| `FeedbackEditorDraft` | `{ baseText: string, localText: string }`; `isDirty = localText !== baseText` | Estado de `FeedbackEditor` | RF-F6-04.1, RF-F6-02.21 |
| `FeedbackTextIssue` | `'empty' \| 'tooLong' \| 'nullCharacter' \| null` | `feedback/validateFeedbackText.ts` | RF-F6-04.2 |
| `FeedbackAction` | `'save' \| 'publish' \| 'generate'`, añadido a `Pending` del detalle | `ApplicationDetailPage` | Todos los de F6 |
| `TextSegment` | `{ kind: 'text', value } \| { kind: 'link', href, value }` | `applications/splitTextIntoLinkSegments.ts` | RF-F6-04.9 |

### 4.3. Persistencia y formato

- **Nada en `localStorage` ni `sessionStorage`.** El borrador es del servidor; lo no guardado vive solo en el estado del editor (§9, riesgo 3).
- Fecha de publicación con `formatDate` de `features/i18n/format.ts` (`dateStyle: 'long'`, sin hora) en el idioma activo de la interfaz (RF-F6-04.8). `generatedAt` en el panel, igual.
- Contador "N / 8 000" con `formatNumber`. Se cuentan **puntos de código** (`Array.from(text).length`), no unidades UTF-16 (D-FE-60).
- El texto del reclutador y el publicado se muestran tal cual, sin traducir (constitución IX), con `whitespace-pre-wrap` y `break-words`.

## 5. Decisiones y alternativas descartadas

Se conservan D-FE-01 a D-FE-54. Las nuevas:

| ID | Decisión | Motivo | Alternativa descartada | RF |
|---|---|---|---|---|
| D-FE-55 | Módulo nuevo `features/feedback` de presentación pura; las peticiones las hace `ApplicationDetailPage` | Mismo patrón que `features/fit` (D-FE-44): `ApplicationDetailPage` ya tiene 480 líneas y un cerrojo de acciones que F6 debe compartir para no solapar `/reject`, sondeo y guardar. Las piezas puras se prueban sin MSW | Un `useFeedback` con sus propias peticiones dentro de `features/feedback` descartado: dos cerrojos independientes permitirían, por ejemplo, que un sondeo pise el detalle mientras se publica | RF-F6-02, RF-F6-04 |
| D-FE-56 | La vista del candidato (`PublishedFeedback`) vive en `features/applications` y no comparte componentes con la del panel | RF-F6-04.10: el seguimiento no puede mostrar avisos, origen ni nota. Separarlas hace imposible que un cambio en el panel llegue al candidato | Un único `FeedbackText` con `variant="recruiter" \| "candidate"` (como `VerifiedProfileView`) descartado: aquí las dos vistas casi no comparten nada y un `variant` mal pasado filtraría datos internos | RF-F6-04.8, .10 |
| D-FE-57 | `/reject` y `/feedback/generate` usan `timeoutMs: 30 000` en el cliente; el resto sigue con los 10 s por defecto | El cliente corta hoy a los 10 s (`lib/api/client.ts`) y el backend puede esperar al LLM 15 s (RNF-BE-14) más la plantilla y la escritura. Con 10 s, la interfaz daría error en un descarte que el servidor sí completó | Subir el tiempo por defecto de todo el cliente descartado: alarga la espera de errores en rutas rápidas; dejar 10 s y recargar tras el error descartado: el reclutador vería un fallo falso en el paso 6 de la demo | RF-F6-02.1, .15, .20 |
| D-FE-58 | Cada respuesta de F6 sustituye el detalle completo, sin actualización optimista; tras `409 feedback_already_published` o `409 application_not_rejected` se recarga el detalle en su sitio y se avisa | Continúa D-FE-28 y D-FE-53. Así la vista publicada, la fecha y la desaparición de los avisos salen siempre del servidor (CA-F6-04-06, CA-F6-02-18) | Respuesta con solo el bloque `feedback` y fusión en el cliente descartado: `feedbackOverdue`, `stage` y `updatedAt` también cambian y habría que fusionar a mano | RF-F6-02.23, RF-F6-04.6 |
| D-FE-59 | **Publicar** envía el texto actual del editor en la propia petición; no guarda antes | Lo pide RF-F6-04.4 (validar, guardar y publicar en una transacción el texto enviado). Lo que ve el reclutador al confirmar es exactamente lo que se publica | Guardar y luego publicar descartado: dos peticiones, no atómicas; si la segunda falla queda un estado intermedio. Obligar a guardar antes de habilitar Publicar descartado: un paso más en la demo sin beneficio | RF-F6-04.4 |
| D-FE-60 | Validación previa en el cliente de vacío/espacios, más de 8 000 puntos de código y carácter nulo; **HTML solo lo decide el servidor** (`422 html_not_allowed`), y el error se muestra conservando lo escrito | Las tres primeras reglas son exactas y baratas, y evitan una petición inútil (mismo criterio que `RejectDialog`). Contar puntos de código iguala el `len()` de Python: un texto con emojis no se rechaza en un lado y se acepta en el otro | Copiar en el cliente la detección de HTML descartado: la regla exacta es del backend y una versión aproximada daría falsos positivos (`a < b`) o falsos negativos; contar con `.length` descartado: un emoji cuenta 2 y el cliente bloquearía textos válidos | RF-F6-04.2 |
| D-FE-61 | **Regenerar**: si el editor tiene cambios sin guardar, se pide confirmación antes y se envía `discard_edits: true`. Si no, se envía `false`; ante `409 feedback_has_edits` se abre `DiscardEditsDialog` y, al confirmar, se repite con `true` | RF-F6-02.21 fija el segundo camino. El primero cubre lo que el servidor no puede saber: los cambios que aún no se han guardado | Confirmar siempre antes de regenerar descartado: un diálogo de más cuando no hay nada que perder; confirmar solo tras el `409` descartado: los cambios sin guardar se perderían sin aviso | RF-F6-02.20, .21 |
| D-FE-62 | El editor se reinicia (`key` = `generatedAt` + `publishedAt` + contador de acciones propias) solo tras una acción propia; un sondeo que trae el detalle no toca el `<textarea>` | El detalle sondea mientras el análisis está `pending`/`running` (D-FE-37), justo el caso de un borrador sin F1. Sin esto, cada sondeo borraría lo que se está escribiendo | Sincronizar el editor con cada respuesta descartado: pierde lo escrito; pausar el sondeo mientras se edita descartado: el perfil y el encaje dejarían de actualizarse | RF-F6-04.1, RF-F6-02.22 |
| D-FE-63 | Enlaces del texto publicado con un tokenizador propio (`splitTextIntoLinkSegments`): solo `http://` y `https://`, validados con `new URL()`, sin la puntuación final (`.,;:!?` y `)` sin pareja); se pintan como nodos de React (`<a target="_blank" rel="noopener noreferrer">` y texto), nunca con `dangerouslySetInnerHTML` | RF-F6-04.9 y CA-F6-04-09. React escapa el texto, así que nada del contenido se interpreta como HTML; cualquier otro esquema (`javascript:`, `data:`) no casa y queda como texto | Una librería tipo `linkify` descartado: dependencia nueva para una regex (constitución X); generar HTML y sanearlo descartado: más superficie de ataque y la spec prohíbe HTML en el texto | RF-F6-04.9 |
| D-FE-64 | `FeedbackOverdueBadge` en texto visible (no solo color ni icono), en la celda de etapa del listado y junto a `StageBadge` en el detalle; solo depende de `feedbackOverdue` | El cálculo usa el reloj de la base (spec §5); el cliente no repite la regla ni conoce N | Calcular la marca en el cliente con `rejectedAt` y N descartado: duplicaría la regla con otro reloj (CA-F6-05-01 distingue un minuto); columna nueva descartado: la tabla ya es ancha a 360 px (RNF-FE-03) | RF-F6-05.1, .3 |
| D-FE-65 | Los avisos y el origen se pintan solo en `draft` y `generationFailed`; en `published`, `FeedbackPublishedView` no recibe esas props | RF-F6-04.12: siguen tras editar y cambian al regenerar porque salen del servidor; desaparecen tras publicar por construcción, no por una condición que alguien pueda olvidar | Ocultarlos con un `if (publishedAt)` dentro del mismo componente descartado: más frágil y peor de probar | RF-F6-04.12 |
| D-FE-66 | `PublishFeedbackDialog` reutiliza `ConfirmDialog` con `confirmVariant="primary"` y el aviso de irreversibilidad dentro; el foco inicial sigue en Cancelar | RF-F6-04.5. Mismo comportamiento accesible que el descarte (D-FE-26) | Un diálogo propio descartado: duplicaría foco, `Esc` e inercia de la página | RF-F6-04.5 |
| D-FE-67 | Durante una petición de F6 (y del descarte), todos los botones del detalle se deshabilitan y el de la acción muestra su texto de espera; el doble clic no envía dos peticiones (`pendingRef`) | Una generación puede tardar 15 s; sin cerrojo, Publicar y Regenerar podrían salir a la vez. El servidor ya resuelve la carrera (RF-F6-02.23), pero la interfaz no debe provocarla | Dejar los botones activos y confiar en el `409` descartado: el reclutador vería errores evitables en la demo | RF-F6-02.23, RF-F6-04.6 |

**Dependencias nuevas: ninguna.** Se usan React, `fetch`, `URL`, `Intl.DateTimeFormat`, `Intl.NumberFormat`, Vitest, Testing Library, `user-event` y MSW, ya instalados (constitución X).

## 6. Textos, estados y errores

Todas las claves viven en `es.json` y `en.json`, redactadas en cada idioma. Ninguna dice "no sabe" o equivalentes (constitución IV); se amplía a `feedback.*` y `tracking.feedback.*` la regex de palabras prohibidas que la 004 aplica a `fit.*`.

| Situación | Claves | Comportamiento | RF |
|---|---|---|---|
| Título de la sección | `feedback.title` | `<h2>` de la sección en el detalle, solo si `stage = rejected` | RF-F6-02 |
| Descartando | `recruiterApplications.rejectDialog.rejecting` (texto nuevo: "Descartando y preparando el borrador…") | Mientras dura `/reject` | RF-F6-02.1 |
| Borrador listo | `feedback.draftHint`, `feedback.generatedAt` (`{{date}}`) | Explica que el candidato no lo ve hasta publicar | RF-F6-04.3 |
| Fallo total | `feedback.generationFailed`, `feedback.actions.generate` | Mensaje, botón Generar y editor vacío para escribir a mano | RF-F6-02.10, .11 |
| Avisos | `feedback.notices.fallback.no_llm_configured`, `.llm_error`, `.llm_timeout`, `.output_rejected`, `feedback.notices.withoutAnalysis`, `feedback.notices.learningPathShortened` | Lista de avisos; `output_rejected` no dice qué regla falló | RF-F6-02.17, .18, RF-F6-03.5 |
| Editor | `feedback.editorLabel`, `feedback.counter` (`{{count}}`, `{{max}}`), `feedback.issues.empty`, `.tooLong`, `.nullCharacter` | Contador siempre visible; error junto al campo | RF-F6-04.1, .2 |
| Acciones | `feedback.actions.save`, `.saving`, `.publish`, `.publishing`, `.regenerate`, `.generating` | Texto de espera en el botón pulsado | RF-F6-02.20, RF-F6-04 |
| Confirmar publicación | `feedback.publishDialog.title`, `.description`, `.irreversible`, `.confirm` | Diálogo antes de publicar | RF-F6-04.5 |
| Confirmar regenerar | `feedback.discardEditsDialog.title`, `.description`, `.confirm` | Diálogo del `409` o de cambios sin guardar | RF-F6-02.21 |
| Éxitos | `feedback.saved`, `feedback.published`, `feedback.regenerated` | Región viva del detalle | RF-F6-04 |
| Publicada (panel) | `feedback.publishedOn` (`{{date}}`), `feedback.publishedReadOnly` | Texto de solo lectura, sin avisos | RF-F6-04.6, .12 |
| Pendiente | `feedback.overdueBadge` | Marca en el listado y en el detalle | RF-F6-05.1 |
| Seguimiento | `tracking.feedback.title`, `tracking.feedback.publishedOn` (`{{date}}`) | Solo con `feedback` no nulo | RF-F6-04.8 |
| Errores | `errors.feedback_already_published`, `errors.feedback_has_edits`, `errors.application_not_rejected`; `errors.html_not_allowed` y `errors.validation_error` existentes | Por `code`, nunca `message` (constitución IX) | RF-F6-04.2, .6 |

La descripción de la etapa `rejected` del seguimiento (`tracking.stageDescriptions.rejected`) ya existe en la 002; se revisa su texto para que remita a la retroalimentación de debajo.

## 7. Estrategia de tests

### 7.1. Capas

| Capa | Herramientas | Qué cubre | RF |
|---|---|---|---|
| Unidad pura | Vitest | `feedbackViewMode`, `feedbackNoticeKeys`, `validateFeedbackText`, `countFeedbackCharacters` (emojis), `splitTextIntoLinkSegments` (esquemas, puntuación final, paréntesis, URLs inválidas), mapeos de `wire.ts` (incluida la barrera del seguimiento) | RF-F6-02.17, RF-F6-04.2, .9, .10 |
| Componente | Vitest + Testing Library | `FeedbackSection` en sus tres modos, `FeedbackNotices` con cada combinación, `FeedbackEditor` (contador, errores, botones), `PublishedFeedback`, `FeedbackOverdueBadge`; en `es` y `en` | RF-F6-02, RF-F6-04, RF-F6-05 |
| Integración de pantallas | Vitest + Testing Library + `user-event` + MSW | `ApplicationDetailPage` (descartar → borrador; guardar; regenerar con `409`; publicar; carreras), `ApplicationListPage` (marca), `TrackingPage` (antes y después de publicar). MSW registra cada petición y su cuerpo | Todos los de F6 |
| Recorrido | `demoJourney.test.tsx` ampliado | Pasos 6 y 7 seguidos: descartar, editar, publicar, abrir el enlace de seguimiento; en los dos idiomas | Spec §12.4 |
| Contrato y tipos | `generate:api:mock`, `tsc -b`, job `frontend-contract` | Que `feedback`, `feedback_overdue` y las tres rutas lleguen a los tipos y que los fixtures se tipen con ellos | Constitución XI |
| Estáticos | Paridad de diccionarios, `noHardcodedText`, regex de palabras prohibidas, `npm run lint`, `npm run build` | CA-F6-T-01 (interfaz), RNF-FE-01/02 | RF-F6-T.1 |
| Manual | DevTools y Lighthouse sobre `vite preview` | Editor y marca a 360, 768 y 1280 px; contraste de avisos y marca; recorrido con lector de pantalla del diálogo de publicar | RNF-FE-03 a 07 |

Se mantiene el descarte de E2E de D-FE-17. Cada test lleva el id del criterio en el nombre (constitución VII). La espera de 15 s se simula con un retraso de MSW y temporizadores falsos de Vitest, sin esperas reales.

### 7.2. Casos previstos

| Criterio | Test | RF |
|---|---|---|
| CA-F6-02-01 | Tras confirmar el descarte, el editor muestra el texto de la respuesta de `/reject` y `generatedAt`; MSW registra una sola petición (sin `GET` del detalle). La petición no se aborta con un retraso de 14 s (D-FE-57) | RF-F6-02.1 |
| CA-F6-02-09 | Con el escenario de fallo total, `/reject` responde `200`, la etapa es "Descartada", se ve `feedback.generationFailed` y el botón Generar llama a `/generate` | RF-F6-02.10 |
| CA-F6-02-10 | En el modo `generationFailed`, escribir y Guardar envía `PUT` con el texto y pasa a `draft` | RF-F6-02.11 |
| CA-F6-02-12 / 13 | Para cada `fallbackReason`, se ve su aviso; con `source = llm`, ninguno; el aviso de `output_rejected` no menciona reglas | RF-F6-02.17 |
| CA-F6-02-14 | Con `generatedWithoutAnalysis = true`, se ve el aviso de análisis incompleto y el botón Regenerar sigue disponible | RF-F6-02.18 |
| CA-F6-02-15 | Tras regenerar, el editor muestra el texto nuevo, `generatedAt` cambia y los avisos son los de la respuesta | RF-F6-02.20 |
| CA-F6-02-16 | Con `edited = true` y sin cambios locales, Regenerar envía `discard_edits: false`; MSW responde `409 feedback_has_edits`; se abre el diálogo; al confirmar, segunda petición con `true`; al cancelar, el texto no cambia. Con cambios locales sin guardar, el diálogo sale **antes** de la primera petición | RF-F6-02.21 |
| CA-F6-02-18 | Regenerar con MSW respondiendo `409 feedback_already_published`: se recarga el detalle, se ve la vista publicada con el texto de la otra pestaña y el aviso de error | RF-F6-02.23 |
| CA-F6-03-04 | Con `learningPathShortened = true`, se ve su aviso | RF-F6-03.5 |
| CA-F6-04-01 | Guardar un texto distinto envía `PUT` y la respuesta (con `edited = true`) se pinta; los avisos siguen | RF-F6-04.1 |
| CA-F6-04-02 | Vacío, solo espacios, 8 001 puntos de código y `\u0000`: error junto al campo y **ninguna** petición; 8 000 caracteres con emojis sí se envía. Texto con `<b>`: MSW responde `422 html_not_allowed`, se ve el error y el editor conserva lo escrito. Igual al publicar | RF-F6-04.2 |
| CA-F6-04-03 | Seguimiento con `stage = in_review` y `feedback = null`: no hay sección de retroalimentación | RF-F6-04.3 |
| CA-F6-04-05 | Publicar abre el diálogo con el aviso de que no se podrá editar, en `es` y en `en`; Cancelar no envía nada; Confirmar envía `/publish` con el texto del editor (aunque no se haya guardado) | RF-F6-04.4, .5 |
| CA-F6-04-06 | Doble clic en Confirmar envía una sola petición; un `409 feedback_already_published` recarga y muestra la vista publicada; un `409 application_not_rejected` recarga y quita la sección | RF-F6-04.6 |
| CA-F6-04-08 | Seguimiento publicado: etapa "Descartada", texto y fecha sin hora formateada en `es` y en `en` al cambiar de idioma | RF-F6-04.8 |
| CA-F6-04-09 | Texto con saltos de línea, `https://ejemplo.dev/curso.` (enlace sin el punto, `rel="noopener noreferrer"`, `target="_blank"`), `javascript:alert(1)` y `<script>` como texto plano; el DOM no contiene ningún `<script>` ni `href` que no sea `http(s)` | RF-F6-04.9 |
| CA-F6-04-10 | Aunque MSW devuelva en `feedback` del seguimiento `source`, `fallback_reason`, `internal_note` y `fit_score`, el DOM no los muestra y `fromWireTracking` no los copia | RF-F6-04.10 |
| CA-F6-04-11 | Un `401` en cualquier ruta de F6 lleva al login con la vuelta al detalle (mecanismo de `global401.test.tsx`); un reclutador distinto del que descartó ve los botones igual | RF-F6-04.11 |
| CA-F6-04-12 | Avisos visibles en `draft`, siguen tras Guardar, cambian tras Regenerar y no aparecen en la vista publicada | RF-F6-04.12 |
| CA-F6-05-01 / 03 | Con `feedbackOverdue = true`, la marca aparece en la fila (también en una vacante cerrada) y en el detalle; con `false` o publicada, no aparece | RF-F6-05.1, .3 |
| CA-F6-05-04 / constitución IV | Cargar el detalle de un pendiente, esperar varios ciclos de sondeo y volver al listado no envía nunca `/publish` ni `PUT /feedback` | RF-F6-05.4 |
| D-FE-62 | Con el análisis `running`, escribir en el editor y avanzar los temporizadores hasta dos sondeos: lo escrito sigue en el `<textarea>` | RF-F6-04.1 |
| CA-F6-T-01 | Paridad de todas las claves `feedback.*`, `tracking.feedback.*` y `errors.*` nuevas; regex de palabras prohibidas sobre `feedback.*` y `tracking.feedback.*` | RF-F6-T.1 |
| Accesibilidad | El `<textarea>` tiene etiqueta y `aria-describedby` al contador y al error; la marca y los avisos son texto; el diálogo de publicar abre con el foco en Cancelar y `Esc` no cierra mientras publica | RNF-FE-05 |

Son **solo de backend** y el frontend no los implementa (se apoya en su resultado mediante fixtures): CA-F6-02-02 a 08, CA-F6-02-11, CA-F6-02-17, CA-F6-03-01 a 03, CA-F6-04-04, CA-F6-04-07, CA-F6-05-02, CA-F6-T-02 a 04 y el cálculo de CA-F6-05-01.

### 7.3. Puertas de calidad

- `npm run test`, `npm run lint` y `npm run build` en verde, sin avisos nuevos (RNF-FE-02).
- Tipos regenerados sin diferencias tras integrar el backend de la 005; los fixtures de MSW usan solo los tipos generados.
- Recorrido manual de los pasos 6 y 7 de la demo contra `docker compose up`, en los dos idiomas, **con y sin LLM configurado** (spec §12.4 y §12.5).

## 8. Trazabilidad RF → partes del plan

| RF | Módulos | Modelo de datos | Decisiones | Tests |
|---|---|---|---|---|
| RF-F6-02 | `feedback`, `recruiter-applications` (detalle, API, `RejectDialog`), `lib/api` | `RecruiterFeedback`, `FeedbackSource`, `FeedbackFallbackReason`, `FeedbackViewMode`, `FeedbackNoticeKey[]`, `GenerateFeedbackRequest` | D-FE-55, 57, 58, 61, 62, 65, 67 | CA-F6-02-01, 09, 10, 12 a 16, 18 |
| RF-F6-03 | `feedback` (`FeedbackNotices`) | `RecruiterFeedback.learningPathShortened` | D-FE-65 | CA-F6-03-04 |
| RF-F6-04 | `feedback`, `recruiter-applications`, `applications` (`PublishedFeedback`), `lib/api` | `RecruiterFeedback`, `PublishedFeedback`, `FeedbackEditorDraft`, `FeedbackTextIssue`, `TextSegment`, `Save/PublishFeedbackRequest` | D-FE-56, 58, 59, 60, 62, 63, 65, 66, 67 | CA-F6-04-01 a 03, 05, 06, 08 a 12 |
| RF-F6-05 | `feedback` (`FeedbackOverdueBadge`), `recruiter-applications` (listado y detalle) | `feedbackOverdue` en resumen y detalle | D-FE-64 | CA-F6-05-01, 03, 04 |
| RF-F6-T.1 | `locales`, `i18n/errorMessages`, `lib/api/errors` | Claves `feedback.*`, `tracking.feedback.*`, `errors.*` | — | CA-F6-T-01 |
| Constitución IV | `recruiter-applications` | — | D-FE-58, 64, 67 | Test "nunca publica sola" |
| Constitución XI | `lib/api`, `openapi/applications.mock.json` | Tipos generados | — | Job `frontend-contract` |

## 9. Riesgos y preguntas abiertas

1. **No hay `backend/plan.md` de la 005.** Las rutas y la forma de §3 son una propuesta. Si el backend responde solo el bloque `feedback` en vez del detalle completo, hay que revisar D-FE-58.
2. **Regeneración que falla del todo.** RF-F6-02.10 define el fallo total solo para `/reject`. Si `/feedback/generate` falla (ni LLM ni plantilla), ¿devuelve `200` con `text = null` y se borra el borrador anterior, o un `5xx` y se conserva? El plan asume lo segundo (se muestra el error y el editor no cambia). **Hay que cerrarlo en la spec o en el plan de backend.**
3. **Cambios sin guardar al salir de la página.** La spec no pide aviso (`beforeunload`) y no se añade (constitución II). El riesgo es perder una edición larga en la demo; si la revisión lo considera necesario, hay que añadirlo a la spec.
4. **Texto de espera de 15 s.** El descarte puede tardar hasta 15 s con el LLM lento. El texto "Descartando y preparando el borrador…" lo explica, pero conviene ensayar el paso 6 de la demo con el LLM real para comprobar que la espera es aceptable.
5. **Contrato simulado de postulaciones.** Mientras `applications.mock.json` sea la fuente, F6 se añade allí; el objetivo sigue siendo que todo salga de `types.gen.ts` del `/openapi.json` real.
6. **Siguiente paso:** revisar y aprobar este plan; después generar `specs/005-retroalimentacion/frontend/tasks.md` y detenerse otra vez antes de escribir código (constitución I).
