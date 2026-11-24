# Tasks · 002 Postulaciones · Frontend

Versión 0.1 · 20 de noviembre de 2026 · Aniel
Ruta en el repo: `specs/002-postulaciones/frontend/tasks.md`

Fuente: `specs/002-postulaciones/frontend/plan.md` (v0.1), que consume el contrato de `specs/002-postulaciones/backend/plan.md` §6. Los RF y los criterios `CA` son los de `specs/002-postulaciones/spec.md` (v0.4).

Estado: **en curso**. Fase 19 hecha (20 nov), incluida T-FE-19.09 (A-FE-01 aprobada). Fase 20 hecha (20 nov) sobre el contrato simulado (D-FE-33): `npm run test` (84 archivos, 884 tests), `npm run lint` y `npm run build` en verde. Fase 21 hecha (20 nov): formulario de postulación en el detalle público; `npm run test` (86 archivos, 917 tests), `npm run lint` y `npm run build` en verde. Fase 22 hecha (20 nov): confirmación con enlace, copiar y sin guardar el token; `npm run test` (87 archivos, 933 tests), `npm run lint` y `npm run build` en verde. Fase 23 hecha (20 nov): página de seguimiento `/tracking#<token>`; `npm run test` (88 archivos, 949 tests), `npm run lint` y `npm run build` en verde. Fase 24 hecha (20 nov): listado de postulaciones del panel con filtro y "Cargar más"; `npm run test` (90 archivos, 979 tests), `npm run lint` y `npm run build` en verde. Fase 25 hecha (21 nov): detalle de la postulación, avance de etapa con confirmación al saltar y diálogo de descarte; `npm run test` (93 archivos, 1000 tests), `npm run lint` y `npm run build` en verde. Fase 27 hecha (23 nov): contrato real, clientes y MSW sobre `types.gen.ts`, GitLab fuera del formulario y del panel (spec v0.5) y mock retirado; `npm run test` (94 archivos, 1025 tests), `npm run lint` y `npm run build` en verde; recorrido contra el backend real con `docker compose up`, 30/30 comprobaciones. Fase 26 (24 nov): hechas 26.01, 26.03 y 26.04; `npm run test` (96 archivos, 1075 tests, sin avisos), `npm run lint` y `npm run build` en verde. Pendientes: 26.02 y 26.05 (necesitan el MR y su pipeline o la vista previa de Cloudflare), 26.06 (falta postularse con una cuenta de GitHub: sin `GITHUB_TOKEN` en local) y 26.07 (depende de las anteriores).

## Convenciones

- Cada tarea dura **menos de 30 min**.
- Orden por dependencia: no se empieza una tarea hasta que las que indica "Depende de" estén en verde.
- `[ ]` pendiente · `[x]` hecha.
- **RF**: requisito y criterios `CA` que cubre o refleja la tarea.
- **Hecho cuando**: condición verificable (un test, un comando o una evidencia en el MR).
- ⛔ **Backend fase N**: la tarea cubre endpoints de esa fase del backend (`backend/plan.md` §12). Desde el 20 nov ya no bloquea: se hace sobre el contrato simulado (D-FE-33) y la fase 27 la revisa contra el `/openapi.json` real.
- Al cerrar cada tarea: `npm run test`, `npm run lint` y `npm run build` en verde, y todo texto nuevo en `es.json` y `en.json`.

## Fase 19 · Piezas sin contrato

- [x] **T-FE-19.01 · Rutas nuevas**
  - RF: RF-B-08; RF-B-09.
  - Depende de: —.
  - Hecho cuando: `routes.test.ts` resuelve `/tracking` → `tracking`, `/panel/jobs/:id/applications` → `panelJobApplications` (no `panelJobDetail`) y `/panel/applications/:id` → `panelApplicationDetail`, y las rutas de 001 siguen pasando.

- [x] **T-FE-19.02 · Transiciones de etapa (puro)**
  - RF: RF-B-09 (CA-B-09-04, CA-B-09-07).
  - Depende de: —.
  - Hecho cuando: `stageTransitions.test.ts` comprueba `reachableStages` para las cinco etapas (`offer` y `rejected` → `[]`) y `skipsStages` (`received → in_review` = no; `received → offer` = sí).

- [x] **T-FE-19.03 · Enlace de seguimiento (puro)**
  - RF: RF-B-07 (CA-B-07-13); RF-B-08.
  - Depende de: —.
  - Hecho cuando: `trackingLink.test.ts` comprueba que `buildTrackingLink(origin, token)` devuelve `<origin>/tracking#<token>`, y que `readTrackingToken` devuelve `null` con `''` y con `'#'`, y el token cuando lo hay.

- [x] **T-FE-19.04 · Filtro de etapa en la URL (puro)**
  - RF: RF-B-09 (CA-B-09-02).
  - Depende de: —.
  - Hecho cuando: `stageFilterParams.test.ts` comprueba la ida y vuelta `?stage=interview` ↔ `{stage: 'interview'}`, sin filtro → `''`, y que un `?stage=foo` desconocido se ignora.

- [x] **T-FE-19.05 · Validación previa del formulario (puro)**
  - RF: RF-B-07 (CA-B-07-02, CA-B-07-03); RF-F1-07 (CA-F1-07-02).
  - Depende de: —.
  - Hecho cuando: `applicationValidation.test.ts` cubre cada fila de plan §6.4 para el candidato: sin evidencia → `application_requires_evidence_source`; cuenta sin consentimiento → `repo_analysis_consent_required`; un usuario `"  "` cuenta como ausente; nombre vacío o de 101 caracteres → `validation_error`; email inválido → `validation_error`; 16 habilidades → `too_many_declared_skills`.

- [x] **T-FE-19.06 · Textos del candidato**
  - RF: RF-B-07; RF-B-08; RNF-FE-01.
  - Depende de: —.
  - Hecho cuando: `applications.*` (campos, ayudas, consentimiento, confirmación y aviso de que el enlace no se recupera) y `tracking.*` (título genérico, etapas visibles, enlace no válido) existen en los dos idiomas, y `dictionaryParity.test.ts` pasa.

- [x] **T-FE-19.07 · Textos del reclutador**
  - RF: RF-B-09; RF-F6-01; RNF-FE-01.
  - Depende de: —.
  - Hecho cuando: `recruiterApplications.*` (cinco etapas, cuatro motivos, acciones, confirmación de salto, diálogo de descarte con el aviso de que no se puede deshacer) existe en los dos idiomas, y la paridad pasa.

- [x] **T-FE-19.08 · Cabeceras de `/tracking` en Cloudflare**
  - RF: RF-B-08 (CA-B-08-07); RNF-FE-10; RNF-FE-11.
  - Depende de: —.
  - Hecho cuando: existe `frontend/public/_headers` con el bloque `/tracking` (`Referrer-Policy: no-referrer` y `X-Robots-Tag: noindex`), un test lo lee y comprueba las dos cabeceras, y `npm run build` copia el archivo a `dist/`.

- [x] **T-FE-19.09 · Cabeceras de `/tracking` en nginx (plan B)** · *A-FE-01 aprobada (20 nov)*
  - RF: RF-B-08 (CA-B-08-07); RNF-FE-10; RNF-FE-11.
  - Depende de: T-FE-19.08 y la aprobación de A-FE-01.
  - Hecho cuando: `nginx.conf` tiene `location = /tracking` con las dos cabeceras y el `try_files` de la SPA, el test de T-FE-19.08 también lee `nginx.conf`, y `curl -I http://localhost:<puerto>/tracking` con `docker compose up` las muestra.

## Fase 20 · Contrato y cliente

Con el backend aún sin endpoints de 002, esta fase se hace sobre un **contrato simulado** (D-FE-33, autorizado el 20 nov): `openapi/applications.mock.json`, escrito a partir de `backend/plan.md` §6, con sus tipos en `src/lib/api/applications.mock.gen.ts` (`npm run generate:api:mock`). `openapi/openapi.json` y `types.gen.ts` no se tocan. La fase 27 lo sustituye por el `/openapi.json` real.

- [x] **T-FE-20.01 · Contrato simulado y tipos (crear)** · *mock, D-FE-33*
  - RF: RF-B-07; RNF-BE-21.
  - Depende de: —.
  - Hecho cuando: `openapi/applications.mock.json` describe las seis operaciones y los esquemas de `backend/plan.md` §6; `npm run generate:api:mock` deja `ApplicationCreate` y `ApplicationCreated` en `applications.mock.gen.ts`; `applicationsContract.test.ts` fija rutas, seguridad, campos y enums (y que `Stage` es el enum `ApplicationStage`); y `npm run build` pasa.

- [x] **T-FE-20.02 · Códigos de error nuevos**
  - RF: RF-B-07; RF-B-08; RF-B-09; RF-F6-01; RNF-BE-22.
  - Depende de: T-FE-19.06, T-FE-19.07.
  - Hecho cuando: los 10 códigos de plan §8 están en `API_ERROR_CODES` con texto en `ERROR_MESSAGE_KEYS` en los dos idiomas; `errors.test.ts` comprueba que ninguno sale como `unknown`; `fields.unknown_skill_ids` queda en `unknownSkillIds` y no entre los códigos; y `errorMessages.test.tsx` pasa.

- [x] **T-FE-20.03 · Mapeo de la postulación en `wire.ts`**
  - RF: RF-B-07; RF-F1-07.
  - Depende de: T-FE-20.01.
  - Hecho cuando: `applicationWire.test.ts` comprueba lo siguiente:
    - `toWireApplicationCreate` envía los usuarios vacíos como `null` y `repo_analysis_consent: false` sin cuentas.
    - `fromWireApplicationCreated` hace el mapeo de vuelta.
    - Los seis alias nuevos de `FIELD_ALIASES` funcionan (p. ej. `github_username` → `githubUsername`).

- [x] **T-FE-20.04 · `createApplicationRequest`**
  - RF: RF-B-07 (CA-B-07-01).
  - Depende de: T-FE-20.03.
  - Hecho cuando: un test con MSW (`applicationApi.test.ts`) comprueba que la petición va a `POST /api/v1/job-openings/{id}/applications` con el cuerpo en `snake_case` y sin `Authorization`, que un `201` devuelve el dominio y que un `422` devuelve `ApiFailure` con `fieldErrors`.

- [x] **T-FE-20.05 · MSW: crear postulación**
  - RF: RF-B-07.
  - Depende de: T-FE-20.04.
  - Hecho cuando: `handlers.ts` y `state.ts` crean postulaciones en memoria con un token sintético y responden `409 application_already_exists` con un email repetido; `applicationHandlers.test.ts` lo comprueba con los tipos generados del mock. El mock sigue el orden de `backend/plan.md` §7.3 y simula GitHub/GitLab con `MOCK_CODE_HOST_USERNAMES`.

- [x] **T-FE-20.06 · Seguimiento: tipos, cliente y MSW** · *mock, D-FE-33*
  - RF: RF-B-08 (CA-B-08-01).
  - Depende de: T-FE-20.05.
  - Hecho cuando: existe `fromWireTracking`, y `getTrackingRequest(token)` envía `X-Tracking-Token`. Un test con MSW comprueba que la URL de la petición **no** contiene el token, y que el handler responde `404 application_not_found` con un token desconocido.

- [x] **T-FE-20.07 · Panel: listado y detalle en el cliente** · *mock, D-FE-33*
  - RF: RF-B-09 (CA-B-09-01, CA-B-09-02).
  - Depende de: T-FE-20.05.
  - Hecho cuando: existen `fromWireApplicationSummary`, `fromWireApplicationDetail` y `fromWireApplicationPage`; y los tests de `listApplicationsRequest(token, jobOpeningId, {stage, page})` y `getApplicationRequest` con MSW pasan, con `?stage=` solo cuando hay filtro.

- [x] **T-FE-20.08 · Panel: etapa y descarte en el cliente** · *mock, D-FE-33*
  - RF: RF-B-09 (CA-B-09-03); RF-F6-01 (CA-F6-01-01).
  - Depende de: T-FE-20.07.
  - Hecho cuando: los tests con MSW comprueban que `changeStageRequest` envía `{stage}` y que `rejectRequest` envía `{reasons, internal_note}` (nota vacía → `null`). Los dos devuelven el detalle y el handler responde `409 invalid_stage_transition` al retroceder o con una postulación `rejected`.

## Fase 21 · Formulario de postulación

- [x] **T-FE-21.01 · Campos básicos**
  - RF: RF-B-07.
  - Depende de: T-FE-19.06, T-FE-20.04.
  - Hecho cuando: un test de `ApplicationForm` encuentra por su etiqueta el nombre, el email, el usuario de GitHub, el de GitLab y el idioma preferido. El idioma sale marcado con el idioma activo, tanto con `es` como con `en`, y se puede cambiar.

- [x] **T-FE-21.02 · Consentimiento condicional**
  - RF: RF-B-07 (CA-B-07-03).
  - Depende de: T-FE-21.01.
  - Hecho cuando: un test comprueba que la casilla no existe sin usuarios, que aparece al escribir uno, y que desaparece y deja de enviarse (`false`) al borrarlo.

- [x] **T-FE-21.03 · Habilidades declaradas (máx. 15)**
  - RF: RF-F1-07 (CA-F1-07-02).
  - Depende de: T-FE-21.01.
  - Hecho cuando: el formulario usa `SkillPicker` con el catálogo de `GET /v1/skills`, y un test comprueba que con 15 elegidas no se puede añadir la 16.ª y que se anuncia el límite. Si hace falta una prop `maxSelected` en `SkillPicker`, los tests de `SkillPicker` siguen pasando.

- [x] **T-FE-21.04 · Comprobación previa sin envío**
  - RF: RF-B-07 (CA-B-07-02, CA-B-07-03).
  - Depende de: T-FE-19.05, T-FE-21.02, T-FE-21.03.
  - Hecho cuando: un test comprueba que, sin cuenta ni habilidad, enviar muestra `application_requires_evidence_source`, y con usuario y sin consentimiento muestra el error en la casilla. En los dos casos MSW no recibe ninguna petición y el foco va al primer campo inválido (`focusFirstInvalid`).

- [x] **T-FE-21.05 · Envío y estado de envío**
  - RF: RF-B-07 (CA-B-07-01).
  - Depende de: T-FE-21.04.
  - Hecho cuando: un test comprueba que enviar un formulario válido hace **una sola** petición aunque se pulse dos veces, que el botón queda deshabilitado con su texto de "enviando" y que, con `201`, se llama a `onCreated` con el resultado.

- [x] **T-FE-21.06 · Errores por campo del `422`**
  - RF: RF-B-07 (CA-B-07-05, CA-B-07-06); RF-F1-07 (CA-F1-07-02).
  - Depende de: T-FE-21.05, T-FE-20.02.
  - Hecho cuando: un test comprueba que, con `invalid_code_host_accounts`, `account_is_organization` aparece en GitHub y `unavailable` en GitLab a la vez; que con `invalid_declared_skills` aparecen sus motivos y se marcan las habilidades de `unknownSkillIds`; y que el `message` del servidor no aparece nunca.

- [x] **T-FE-21.07 · Errores generales y conservar lo escrito**
  - RF: RF-B-07 (CA-B-07-07, CA-B-07-09, CA-B-07-14).
  - Depende de: T-FE-21.06.
  - Hecho cuando: un test comprueba que, con `503 code_host_unavailable` y con un error de red, se ve el mensaje y los siete valores siguen en el formulario; que `409 application_already_exists` explica que el enlace no se recupera; y que `409 job_opening_not_accepting_applications` y `404 job_opening_not_found` muestran su texto.

- [x] **T-FE-21.08 · Sección de postulación en el detalle público**
  - RF: RF-B-07.
  - Depende de: T-FE-21.07.
  - Hecho cuando: `PublicJobDetailPage` monta `ApplicationSection` solo con `status = published`; los tests comprueban que con `closed` no hay formulario y sí el aviso de cerrada; y `PublicJobDetailPage.test.tsx` y `detailPhoto.test.tsx` siguen pasando.

## Fase 22 · Confirmación

- [x] **T-FE-22.01 · Confirmación en lugar del formulario**
  - RF: RF-B-07 (CA-B-07-13).
  - Depende de: T-FE-19.03, T-FE-21.08.
  - Hecho cuando: un test comprueba que, tras `201`, el formulario desaparece y se ve el enlace `<origin>/tracking#<token>` en un campo de solo lectura, con el aviso de que no se recupera, y que el foco va al título de la confirmación. La URL de la página no cambia.

- [x] **T-FE-22.02 · Botón de copiar**
  - RF: RF-B-07 (CA-B-07-13).
  - Depende de: T-FE-22.01.
  - Hecho cuando: un test con `navigator.clipboard.writeText` simulado comprueba que se copia el enlace exacto y que "copiado" se anuncia en `aria-live`. Si `clipboard` no existe o falla, el enlace queda seleccionado y se pide copiarlo a mano.

- [x] **T-FE-22.03 · El token no se guarda en ningún sitio**
  - RF: RF-B-07; RF-B-08; RNF-FE-09.
  - Depende de: T-FE-22.02.
  - Hecho cuando: un test comprueba que, tras `201`, el token no aparece en `localStorage`, `sessionStorage`, `window.location.href` ni `document.title`, y que `console` no recibe ninguna llamada que lo contenga.

## Fase 23 · Seguimiento

- [x] **T-FE-23.01 · Página de seguimiento: enlace no válido**
  - RF: RF-B-08 (CA-B-08-06).
  - Depende de: T-FE-19.01, T-FE-19.03, T-FE-19.06.
  - Hecho cuando: `/tracking` sin fragmento (o con `#` solo) muestra "enlace no válido" sin botón de reintento, MSW no recibe ninguna petición, y el título del documento es el genérico `tracking.title`.

- [x] **T-FE-23.02 · Seguimiento cargado** ⛔ Backend fase 3
  - RF: RF-B-08 (CA-B-08-01).
  - Depende de: T-FE-23.01, T-FE-20.06.
  - Hecho cuando: un test con `/tracking#<token>` comprueba que se ven el título de la vacante, la fecha con `Intl` en el idioma activo, la etapa visible traducida (`received`, `in_review` y `rejected`) y las habilidades declaradas; y que, al cambiar de idioma, cambian la etapa y la fecha pero no el título.

- [x] **T-FE-23.03 · `404`, errores y cambio de fragmento**
  - RF: RF-B-08 (CA-B-08-06).
  - Depende de: T-FE-23.02.
  - Hecho cuando: un test comprueba que `404` muestra "enlace no válido" sin reintento; que `500` y un error de red muestran un error con reintento que vuelve a pedir; y que, al cambiar el fragmento (`hashchange`), se pide con el token nuevo.

## Fase 24 · Panel: listado

- [x] **T-FE-24.01 · Etiquetas y badge de etapa**
  - RF: RF-B-09.
  - Depende de: T-FE-19.07.
  - Hecho cuando: un test de `StageBadge` comprueba que las cinco etapas muestran su texto en los dos idiomas, que el color no es la única pista (texto visible) y que `stageLabels` cubre las cinco etapas y los cuatro motivos.

- [x] **T-FE-24.02 · Página de listado** ⛔ Backend fase 4
  - RF: RF-B-09 (CA-B-09-01).
  - Depende de: T-FE-19.01, T-FE-20.07, T-FE-24.01.
  - Hecho cuando: un test comprueba que `/panel/jobs/:id/applications` (dentro de `ProtectedRoute`) muestra el título de la vacante y una fila por postulación en el orden de la API, con nombre, fecha `Intl`, etapa y usuarios, y sin email; que cada fila enlaza a `/panel/applications/:id`; que hay un estado vacío; y que `404 job_opening_not_found` muestra no encontrada.

- [x] **T-FE-24.03 · "Cargar más"**
  - RF: RF-B-09 (CA-B-09-01).
  - Depende de: T-FE-24.02.
  - Hecho cuando: un test con 25 postulaciones y `page_size` 20 comprueba que se ven 20, que "Cargar más" añade las 5 restantes sin repetir ninguna y que el botón desaparece al llegar a `total`.

- [x] **T-FE-24.04 · Filtro por etapa**
  - RF: RF-B-09 (CA-B-09-02).
  - Depende de: T-FE-19.04, T-FE-24.03.
  - Hecho cuando: un test comprueba que elegir `interview` pone `?stage=interview` en la URL, que la petición lleva ese filtro, que la lista vuelve a la página 1 y que, al recargar con `?stage=interview`, el filtro se mantiene. "Todas" quita el parámetro.

- [x] **T-FE-24.05 · Enlace desde la vacante y vacante cerrada**
  - RF: RF-B-09 (CA-B-09-06).
  - Depende de: T-FE-24.02.
  - Hecho cuando: un test comprueba que `JobPostingDetailPage` muestra "Ver postulaciones" con `published` y con `closed`, pero no con `draft`, y que el listado de una vacante `closed` se carga. Los tests de 001 siguen pasando.

- [x] **T-FE-24.06 · Rutas nuevas protegidas**
  - RF: RF-B-09; CA-API-32 (reflejo).
  - Depende de: T-FE-24.02.
  - Hecho cuando: `ProtectedRoute.test.tsx` (o `global401.test.tsx`) comprueba que `/panel/jobs/:id/applications` y `/panel/applications/:id` sin sesión redirigen a `/login?returnTo=…`, y que un `401` durante la carga limpia la sesión.

## Fase 25 · Panel: detalle, etapa y descarte

- [x] **T-FE-25.01 · Detalle de la postulación** ⛔ Backend fase 4
  - RF: RF-B-09; CA-API-30 (reflejo).
  - Depende de: T-FE-20.07, T-FE-24.01.
  - Hecho cuando: un test comprueba que `/panel/applications/:id` muestra todos los campos de spec §9.2 (email, usuarios, idioma, consentimiento, habilidades, etapa real, fechas con `Intl`), que hay un enlace de vuelta al listado de su vacante, y que `404 application_not_found` muestra no encontrada con reintento.

- [x] **T-FE-25.02 · `ConfirmDialog` con contenido y variante**
  - RF: RF-B-09 (CA-B-09-07); RF-F6-01 (CA-F6-01-03).
  - Depende de: —.
  - Hecho cuando: `ConfirmDialog` acepta `children` y `confirmVariant` (`danger` por defecto); `ConfirmDialog.test.tsx` sigue pasando sin cambios; y un test nuevo comprueba que se renderizan los `children` y que se usa la variante primaria.

- [x] **T-FE-25.03 · Avanzar de etapa** ⛔ Backend fase 5
  - RF: RF-B-09 (CA-B-09-03, CA-B-09-04).
  - Depende de: T-FE-19.02, T-FE-20.08, T-FE-25.01.
  - Hecho cuando: un test comprueba lo siguiente:
    - Con `received` hay botones para `in_review`, `interview` y `offer`; con `offer` y con `rejected` no hay ninguno.
    - Avanzar una etapa no abre ningún diálogo y la etapa y `updated_at` salen de la respuesta, sin cambio previo.
    - Los botones quedan deshabilitados mientras se procesa.

- [x] **T-FE-25.04 · Confirmar el salto de etapas**
  - RF: RF-B-09 (CA-B-09-07).
  - Depende de: T-FE-25.02, T-FE-25.03.
  - Hecho cuando: un test comprueba que `received → offer` abre la confirmación nombrando la etapa destino, que "Cancelar" no envía nada y que "Confirmar" envía `{stage: 'offer'}`.

- [x] **T-FE-25.05 · `409` al cambiar de etapa**
  - RF: RF-B-09 (CA-B-09-05).
  - Depende de: T-FE-25.03.
  - Hecho cuando: un test comprueba que, con `409 invalid_stage_transition`, el detalle se recarga en su sitio (sin pasar por la carga) y muestra la etapa nueva del servidor y el aviso traducido.

- [x] **T-FE-25.06 · Diálogo de descarte**
  - RF: RF-F6-01 (CA-F6-01-02, CA-F6-01-03).
  - Depende de: T-FE-25.02, T-FE-19.07.
  - Hecho cuando: un test comprueba lo siguiente:
    - El diálogo muestra los cuatro motivos como casillas, la nota con su contador y el aviso de que no se puede deshacer.
    - Confirmar sin motivos muestra `rejection_reason_required` sin hacer ninguna petición.
    - Una nota de más de 2000 caracteres se marca como inválida sin hacer ninguna petición.

- [x] **T-FE-25.07 · Descartar** ⛔ Backend fase 5
  - RF: RF-F6-01 (CA-F6-01-01); RF-B-09 (CA-B-09-04).
  - Depende de: T-FE-25.06, T-FE-20.08.
  - Hecho cuando: un test comprueba que se envían los motivos y la nota recortada; que el detalle pasa a `rejected` con los motivos y la nota, y sin acciones; y que un `409` al descartar recarga y avisa.

- [x] **T-FE-25.08 · Gestionar las postulaciones de una vacante cerrada**
  - RF: RF-B-09 (CA-B-09-06).
  - Depende de: T-FE-25.03, T-FE-25.07.
  - Hecho cuando: un test con `job_opening.status = closed` comprueba que se puede avanzar de etapa y descartar igual que con `published`.

## Fase 27 · Reconciliación con el contrato real

Se hace **antes** de la fase 26, en cuanto el backend publique su `/openapi.json` con los endpoints de 002 (lo ideal: al terminar su fase 5; como mínimo, la fase 2 para la parte del candidato). Sustituye el contrato simulado de D-FE-33 por el real y deja el repositorio sin rastro del mock.

- [x] **T-FE-27.01 · Copiar el contrato real y regenerar los tipos** ⛔ Backend fase 2 (crear), 3–5 (resto)
  - RF: RNF-BE-21; constitución XI.
  - Depende de: T-FE-20.01 a T-FE-20.08.
  - Hecho cuando: `openapi/openapi.json` es una copia del `/openapi.json` del backend, `npm run generate:api` deja los esquemas de 002 en `types.gen.ts`, y `contract.test.ts` incluye las seis rutas nuevas y su seguridad (Bearer solo en `/v1/recruiter/`).

- [x] **T-FE-27.02 · Diferencias entre el mock y el contrato real**
  - RF: RNF-BE-21; RNF-BE-22.
  - Depende de: T-FE-27.01.
  - Hecho cuando: `applicationsContract.test.ts` lee `openapi/openapi.json` en vez del mock y pasa, y el MR lista cada diferencia encontrada (nombres de esquema como `JobOpeningRef` o `ApplicationJobOpening`, campos, nulabilidad, enums, códigos de respuesta y motivos de `fields`) con la decisión tomada para cada una.

- [x] **T-FE-27.03 · Clientes y `wire.ts` sobre `types.gen.ts`**
  - RF: RF-B-07; RF-B-08; RF-B-09; RF-F6-01.
  - Depende de: T-FE-27.02.
  - Hecho cuando: `wire.ts`, `applicationApi.ts` y `recruiterApplicationsApi.ts` importan de `types.gen.ts`; los mapeos absorben las diferencias de T-FE-27.02 sin cambiar los tipos de dominio (o, si cambian, se ajustan las pantallas en la misma tarea); y `applicationWire.test.ts`, `applicationApi.test.ts` y `recruiterApplicationsApi.test.ts` pasan.

- [x] **T-FE-27.04 · MSW alineado con el backend real**
  - RF: RF-B-07; RF-B-08; RF-B-09.
  - Depende de: T-FE-27.03.
  - Hecho cuando: los handlers de 002 en `handlers.ts` usan los tipos de `types.gen.ts` y reproducen el orden de comprobaciones, los códigos y los motivos de `fields` del backend real (se contrasta con sus tests de la fase 2–5); `applicationHandlers.test.ts` pasa.

- [x] **T-FE-27.05 · Retirar el contrato simulado**
  - RF: constitución XI; D-FE-30.
  - Depende de: T-FE-27.04.
  - Hecho cuando: no existen `openapi/applications.mock.json`, `src/lib/api/applications.mock.gen.ts` ni el script `generate:api:mock`; un test comprueba que ningún archivo de `src/` importa `applications.mock`; y `npm run test`, `npm run lint` y `npm run build` están en verde.

- [x] **T-FE-27.06 · Prueba contra el backend real**
  - RF: RF-B-07; RF-B-08; RF-B-09; RF-F6-01.
  - Depende de: T-FE-27.05.
  - Hecho cuando: con `docker compose up` (sin MSW), se crea una postulación, se consulta su seguimiento con el token, se lista y filtra en el panel, se avanza de etapa y se descarta; y una petición repetida da `409 application_already_exists`. Se anota el resultado en el MR.
  - Resultado (23 nov): `docker compose up -d --build` y peticiones por el proxy de la web (`http://127.0.0.1:8080/api`), con un reclutador de prueba creado con `app.scripts.create_recruiter`. Sin `GITHUB_TOKEN`, así que la postulación lleva solo habilidades declaradas. 30/30 comprobaciones:
    - Crear da `201` con `ApplicationCreated` y `Cache-Control: no-store`; repetir el email da `409 application_already_exists`; `gitlab_username` da `422` con `extra_forbidden`; HTML en el nombre da `422 html_not_allowed`.
    - El seguimiento con el token en `X-Tracking-Token` da `200` con solo vacante, fecha, etapa y habilidades; un token falso da `404`.
    - Panel: sin sesión `401`; el listado incluye la postulación sin email ni GitLab; `?stage=received` e `?stage=interview` filtran; `?stage=foo` da `422` con `fields.stage: ["enum"]`; el detalle lleva el email, y un id mal formado da `404`.
    - Avanzar a `interview` (saltando `in_review`) da `200`; retroceder da `409 invalid_stage_transition`; el candidato ve `in_review`.
    - Descartar sin motivos da `422 rejection_reason_required`; con motivo, `200 rejected`; otra vez, `409`; el candidato sigue viendo `in_review`.
    - `/tracking` lleva `Referrer-Policy: no-referrer` y `X-Robots-Tag: noindex`; el bundle servido no contiene GitLab ni MSW.
  - Para poder levantarlo hubo que restaurar `docker-compose.yml` desde `main`: el merge `23214dd` lo había dejado con la sangría rota (`additional properties 'api' not allowed`). Solo cambia la sangría.

### Diferencias entre el mock y el contrato real (T-FE-27.02, 23 nov)

El contrato ya lo copiaba el backend en cada commit (job `contract-export`); exportarlo de nuevo desde `app.main` y ejecutar `npm run generate:api` no dio diferencias.

| Diferencia | Mock (D-FE-33) | Contrato real | Decisión |
|---|---|---|---|
| Cuenta de GitLab | `gitlab_username` en `ApplicationCreate`, `ApplicationSummary` y `ApplicationDetail` | No existe (spec v0.5). Enviarlo da `422 validation_error` con `extra_forbidden` | Fuera del dominio, del formulario, del listado, del detalle, de `FIELD_ALIASES` y de los textos (los mensajes ya solo nombran GitHub). MSW lo rechaza igual que el backend |
| Vacante del seguimiento y del detalle | `ApplicationJobOpening` | `TrackedJobOpening` (mismos campos) | Solo cambia el tipo de entrada del mapeo; el dominio sigue siendo `ApplicationJobOpening` |
| Ids en la ruta | `format: uuid` | `string` sin formato; uno mal formado da `404`, no `422` | Sin cambio en el cliente. MSW ya respondía `404` |
| Respuestas declaradas | Seguimiento `200/404/503`, detalle `200/401/404/503` | Añaden `422` (validación de la cabecera y del id) | Sin cambio: el `422` llega como `ApiFailure` igual que antes |
| Usuario de GitHub | `^[A-Za-z0-9-]{1,39}$` | `^[A-Za-z0-9-]+$` con `maxLength: 39`; no se recorta y solo `""` pasa a `null` | Equivalente para el cliente (envía el usuario recortado). MSW deja de recortarlo y distingue `string_too_long` de `string_pattern_mismatch` |
| `candidate_email` del detalle | `format: email` | Texto sin formato | Sin efecto: el dominio ya era `string` |
| `internal_note` | `default: null` | Sin `default` (sigue siendo opcional) | Sin cambio: se envía siempre, `null` si está vacía |
| Comprobación de la cuenta | Dos cuentas; `503` solo si todas fallan por disponibilidad | Una cuenta: `422 invalid_code_host_accounts` o `503 code_host_unavailable`, con el motivo en `fields.github_username` | MSW igual que el backend |
| Motivos de `declared_skill_ids` | Con más de 15 solo `too_many_declared_skills` | `too_many_declared_skills` y `duplicate_skill` juntos; con más de 15 no se consulta el catálogo (sin `unknown_skill`) | MSW igual que el backend |
| HTML en el nombre o en la nota interna | No se comprobaba | `422 html_not_allowed` con el motivo en el campo | MSW lo comprueba (con `containsHtmlTag`, la misma regla del formulario de vacantes) |
| Campos desconocidos en `/stage` y `/reject` | Se ignoraban | `extra="forbid"` → `extra_forbidden` | MSW igual que el backend |
| `?stage=` desconocido | `422` sin `fields` | `422` con `fields.stage: ["enum"]` | MSW igual que el backend |

Nombres de esquema, enums (`ApplicationStage`, `CandidateVisibleStage`, `RejectionReason`, `PreferredLanguage`), códigos de error y la seguridad (Bearer solo en `/v1/recruiter/`) coinciden.

## Fase 26 · Cierre

- [x] **T-FE-26.01 · Repaso de textos y errores**
  - RF: RNF-FE-01; RNF-FE-02; constitución IX.
  - Depende de: todas las de las fases 19–25.
  - Hecho cuando: pasan `dictionaryParity.test.ts`, `noHardcodedText.test.ts` y `sourceEncoding.test.ts`; cada código y motivo de plan §8 tiene texto en `es` y `en`; y `npm run test`, `npm run lint` y `npm run build` están sin errores ni avisos.
  - Resultado (24 nov): `errorTexts002.test.ts` recorre los códigos y motivos de §8 en los dos idiomas. Aparecieron dos huecos en el descarte, ya corregidos con `rejectErrors.ts`: `html_not_allowed` en la nota interna (el backend real lo devuelve) salía como «error inesperado», y `duplicate_value` no tenía texto propio (`rejectDialog.duplicateReason`). La salida de los tests tenía avisos `ExperimentalWarning` del `localStorage` de Node ≥ 25: `vitest.config.ts` lo apaga con `--no-experimental-webstorage` (comprobado también en `node:22-alpine`, la imagen del CI).

- [ ] **T-FE-26.02 · Contrato sin deriva**
  - RF: RNF-BE-21; constitución XI.
  - Depende de: T-FE-26.01, la fase 27 y el backend en su fase 7.
  - Hecho cuando: `npm run generate:api` sobre el `/openapi.json` final no produce diferencias y el job `frontend-contract` está en verde en el MR.
  - Parcial (24 nov): exportado el contrato desde `app.main` (lo que hace `contract-export`) y regenerados los tipos, sin diferencias. Falta ver `frontend-contract` en verde en el MR.

- [x] **T-FE-26.03 · Responsive y teclado**
  - RF: RNF-FE-03; RNF-FE-05.
  - Depende de: T-FE-26.01.
  - Hecho cuando: a 360, 768 y 1280 px no hay scroll horizontal ni solapamientos en el detalle público con formulario, la confirmación, el seguimiento, el listado y el detalle del panel; y todo se puede usar con teclado (diálogos con `Esc` y foco devuelto). Se adjuntan capturas en el MR.
  - Resultado (24 nov): Chrome 158 headless sobre `vite preview` con el backend real, 35/35 comprobaciones. En las seis pantallas (también la descripción antes de «Postularme») y en los tres anchos, `scrollWidth` es igual al ancho de la ventana y ningún elemento se sale de ella; las capturas a 360 px se revisaron a ojo, sin solapamientos. Teclado: los diálogos «Descartar» y «Pasar a oferta» (salto) se abren con `Enter`, el foco queda dentro, caben a 360 px, se cierran con `Esc`, el foco vuelve al botón que los abrió y la etapa no cambia; en el formulario, `Tab` llega al nombre, el email, GitHub y «Enviar postulación». Las capturas (18 de pantalla y 4 de diálogo) van en el MR.

- [x] **T-FE-26.04 · Lighthouse**
  - RF: RNF-FE-04 a RNF-FE-08.
  - Depende de: T-FE-26.03.
  - Hecho cuando: Lighthouse sobre `vite preview` en `/jobs/:id` (con formulario) y en `/tracking` da Performance ≥ 90, Accessibility ≥ 95, Best Practices ≥ 90 y SEO ≥ 90 en la página pública. Se adjunta el informe al MR.
  - Resultado (24 nov, Lighthouse 12, perfil móvil por defecto): `/jobs/:id` 98 / 100 / 100 / 100 y `/tracking` 99 / 100 / 100 / 100 (Performance / Accessibility / Best Practices / SEO). La primera pasada dio Accessibility 92 en `/tracking`: el `dl` del resumen tenía un `div` de más alrededor de dos pares `dt`/`dd` (axe `definition-list` y `dlitem`). Corregido en `TrackingPage.tsx`, con un test que fija la estructura. Los informes HTML van en el MR.

- [ ] **T-FE-26.05 · Cabeceras en el despliegue de vista previa**
  - RF: RF-B-08 (CA-B-08-07); RNF-FE-10; RNF-FE-11.
  - Depende de: T-FE-19.08.
  - Hecho cuando: en la vista previa de Cloudflare Pages, DevTools (o `curl -I`) muestra `Referrer-Policy: no-referrer` y `X-Robots-Tag: noindex` en `/tracking`, y no en `/`. Se adjunta captura en el MR.
  - Pendiente (24 nov): la vista previa solo existe al subir la rama y abrir el MR. En local, nginx (`docker compose up`) ya sirve las dos cabeceras en `/tracking` (T-FE-27.06).

- [ ] **T-FE-26.06 · Recorrido de la demo**
  - RF: RF-B-07; RF-B-08; RF-B-09; RF-F1-07; RF-F6-01.
  - Depende de: T-FE-26.01 a T-FE-26.05 y T-FE-27.06.
  - Hecho cuando: con el backend real (`docker compose up` o la vista previa), en `es` y en `en`, se completa el recorrido de los pasos 3, 5 y 6 de la demo:
    - Postularse con una cuenta del equipo y abrir el enlace copiado en otra pestaña.
    - Pasar la postulación a entrevista y filtrar por etapa.
    - Descartar con motivo y comprobar que el candidato sigue viendo `in_review`.

    Se anota el resultado en el MR.
  - Parcial (24 nov): con `vite preview` contra el backend real de `docker compose up`, en `es` y en `en`, 14/14 comprobaciones: postularse, abrir el enlace en otra pestaña (etapa «Recibida»), pasar a entrevista confirmando el salto, filtrar por etapa (`?stage=interview`, solo filas en entrevista), descartar con «El nivel no encaja» y comprobar que el candidato sigue viendo «En revisión». Falta postularse **con una cuenta de GitHub del equipo**: sin `GITHUB_TOKEN` en `.env`, la comprobación responde `503 code_host_unavailable`, así que se usaron habilidades declaradas.

- [ ] **T-FE-26.07 · Cierre de la feature 002 en el frontend**
  - RF: todos los anteriores.
  - Depende de: T-FE-26.06.
  - Hecho cuando: todas las casillas de este archivo están marcadas, la tabla §11 del `plan.md` coincide con los tests (cada CA con parte de interfaz tiene al menos un test con su id en el nombre) y el MR resume qué RF y RNF cubre y qué queda pendiente.
  - Parcial (24 nov): `traceability002.test.ts` comprueba que los 23 CA con parte de interfaz de §11 tienen un test con su id en el nombre. Faltaban CA-B-07-08, CA-B-08-07, CA-B-09-05 y CA-F6-01-02, cuyos tests ya existían sin el id. Queda pendiente hasta cerrar 26.02, 26.05 y 26.06.

## Cobertura

| RF / CA con parte de interfaz | Tareas |
|---|---|
| RF-B-07 · CA-B-07-02, 03 | T-FE-19.05, 21.02, 21.04 |
| RF-B-07 · CA-B-07-05, 06, 07, 09, 14 | T-FE-21.06, 21.07 |
| RF-B-07 · CA-B-07-13 | T-FE-19.03, 22.01, 22.02, 22.03 |
| RF-B-08 · CA-B-08-01 | T-FE-20.06, 23.02 |
| RF-B-08 · CA-B-08-06 | T-FE-23.01, 23.03 |
| RF-B-08 · CA-B-08-07 | T-FE-19.08, 19.09, 26.05 |
| RF-B-09 · CA-B-09-01, 02 | T-FE-24.02, 24.03, 24.04 |
| RF-B-09 · CA-B-09-03, 04, 05 | T-FE-25.03, 25.05, 25.07 |
| RF-B-09 · CA-B-09-06 | T-FE-24.05, 25.08 |
| RF-B-09 · CA-B-09-07 | T-FE-19.02, 25.04 |
| RF-F1-07 · CA-F1-07-02 | T-FE-19.05, 21.03, 21.06 |
| RF-F6-01 · CA-F6-01-01 | T-FE-25.07 |
| RF-F6-01 · CA-F6-01-02, 03 | T-FE-25.06 |
| RNF-FE-01 a 11 | T-FE-19.06–19.09, 26.01–26.05 |
| RNF-BE-21 (contrato real) | T-FE-27.01–27.06, 26.02 |
