# Tasks · 002 Postulaciones · Frontend

Versión 0.1 · 20 de noviembre de 2026 · Aniel
Ruta en el repo: `specs/002-postulaciones/frontend/tasks.md`

Fuente: `specs/002-postulaciones/frontend/plan.md` (v0.1), que consume el contrato de `specs/002-postulaciones/backend/plan.md` §6. Los RF y los criterios `CA` son los de `specs/002-postulaciones/spec.md` (v0.4).

Estado: **propuesta**. El código no empieza hasta que se aprueben este archivo y el `plan.md` (constitución I).

## Convenciones

- Cada tarea dura **menos de 30 min**.
- Orden por dependencia: no se empieza una tarea hasta que las que indica "Depende de" estén en verde.
- `[ ]` pendiente · `[x]` hecha.
- **RF**: requisito y criterios `CA` que cubre o refleja la tarea.
- **Hecho cuando**: condición verificable (un test, un comando o una evidencia en el MR).
- ⛔ **Backend fase N**: necesita el `/openapi.json` real de esa fase del backend (`backend/plan.md` §12). No se usa un contrato mock (D-FE-30).
- Al cerrar cada tarea: `npm run test`, `npm run lint` y `npm run build` en verde, y todo texto nuevo en `es.json` y `en.json`.

## Fase 19 · Piezas sin contrato

- [ ] **T-FE-19.01 · Rutas nuevas**
  - RF: RF-B-08; RF-B-09.
  - Depende de: —.
  - Hecho cuando: `routes.test.ts` resuelve `/tracking` → `tracking`, `/panel/jobs/:id/applications` → `panelJobApplications` (no `panelJobDetail`) y `/panel/applications/:id` → `panelApplicationDetail`, y las rutas de 001 siguen pasando.

- [ ] **T-FE-19.02 · Transiciones de etapa (puro)**
  - RF: RF-B-09 (CA-B-09-04, CA-B-09-07).
  - Depende de: —.
  - Hecho cuando: `stageTransitions.test.ts` comprueba `reachableStages` para las cinco etapas (`offer` y `rejected` → `[]`) y `skipsStages` (`received → in_review` = no; `received → offer` = sí).

- [ ] **T-FE-19.03 · Enlace de seguimiento (puro)**
  - RF: RF-B-07 (CA-B-07-13); RF-B-08.
  - Depende de: —.
  - Hecho cuando: `trackingLink.test.ts` comprueba que `buildTrackingLink(origin, token)` devuelve `<origin>/tracking#<token>`, y que `readTrackingToken` devuelve `null` con `''` y con `'#'`, y el token cuando lo hay.

- [ ] **T-FE-19.04 · Filtro de etapa en la URL (puro)**
  - RF: RF-B-09 (CA-B-09-02).
  - Depende de: —.
  - Hecho cuando: `stageFilterParams.test.ts` comprueba la ida y vuelta `?stage=interview` ↔ `{stage: 'interview'}`, sin filtro → `''`, y que un `?stage=foo` desconocido se ignora.

- [ ] **T-FE-19.05 · Validación previa del formulario (puro)**
  - RF: RF-B-07 (CA-B-07-02, CA-B-07-03); RF-F1-07 (CA-F1-07-02).
  - Depende de: —.
  - Hecho cuando: `applicationValidation.test.ts` cubre cada fila de plan §6.4 para el candidato: sin evidencia → `application_requires_evidence_source`; cuenta sin consentimiento → `repo_analysis_consent_required`; un usuario `"  "` cuenta como ausente; nombre vacío o de 101 caracteres → `validation_error`; email inválido → `validation_error`; 16 habilidades → `too_many_declared_skills`.

- [ ] **T-FE-19.06 · Textos del candidato**
  - RF: RF-B-07; RF-B-08; RNF-FE-01.
  - Depende de: —.
  - Hecho cuando: `applications.*` (campos, ayudas, consentimiento, confirmación y aviso de que el enlace no se recupera) y `tracking.*` (título genérico, etapas visibles, enlace no válido) existen en los dos idiomas, y `dictionaryParity.test.ts` pasa.

- [ ] **T-FE-19.07 · Textos del reclutador**
  - RF: RF-B-09; RF-F6-01; RNF-FE-01.
  - Depende de: —.
  - Hecho cuando: `recruiterApplications.*` (cinco etapas, cuatro motivos, acciones, confirmación de salto, diálogo de descarte con el aviso de que no se puede deshacer) existe en los dos idiomas, y la paridad pasa.

- [ ] **T-FE-19.08 · Cabeceras de `/tracking` en Cloudflare**
  - RF: RF-B-08 (CA-B-08-07); RNF-FE-10; RNF-FE-11.
  - Depende de: —.
  - Hecho cuando: existe `frontend/public/_headers` con el bloque `/tracking` (`Referrer-Policy: no-referrer` y `X-Robots-Tag: noindex`), un test lo lee y comprueba las dos cabeceras, y `npm run build` copia el archivo a `dist/`.

- [ ] **T-FE-19.09 · Cabeceras de `/tracking` en nginx (plan B)** · *solo si se aprueba A-FE-01*
  - RF: RF-B-08 (CA-B-08-07); RNF-FE-10; RNF-FE-11.
  - Depende de: T-FE-19.08 y la aprobación de A-FE-01.
  - Hecho cuando: `nginx.conf` tiene `location = /tracking` con las dos cabeceras y el `try_files` de la SPA, el test de T-FE-19.08 también lee `nginx.conf`, y `curl -I http://localhost:<puerto>/tracking` con `docker compose up` las muestra.

## Fase 20 · Contrato y cliente

- [ ] **T-FE-20.01 · Regenerar los tipos (crear)** ⛔ Backend fase 2
  - RF: RF-B-07; RNF-BE-21.
  - Depende de: —.
  - Hecho cuando: `openapi/openapi.json` es una copia del `/openapi.json` del backend, `npm run generate:api` deja `ApplicationCreate` y `ApplicationCreated` en `types.gen.ts`, y `contract.test.ts` y `npm run build` pasan.

- [ ] **T-FE-20.02 · Códigos de error nuevos**
  - RF: RF-B-07; RF-B-08; RF-B-09; RF-F6-01; RNF-BE-22.
  - Depende de: T-FE-19.06, T-FE-19.07.
  - Hecho cuando: los 10 códigos de plan §8 están en `API_ERROR_CODES` con texto en `ERROR_MESSAGE_KEYS` en los dos idiomas; `errors.test.ts` comprueba que ninguno sale como `unknown`; `fields.unknown_skill_ids` queda en `unknownSkillIds` y no entre los códigos; y `errorMessages.test.tsx` pasa.

- [ ] **T-FE-20.03 · Mapeo de la postulación en `wire.ts`**
  - RF: RF-B-07; RF-F1-07.
  - Depende de: T-FE-20.01.
  - Hecho cuando: `wire.test.ts` comprueba lo siguiente:
    - `toWireApplicationCreate` envía los usuarios vacíos como `null` y `repo_analysis_consent: false` sin cuentas.
    - `fromWireApplicationCreated` hace el mapeo de vuelta.
    - Los seis alias nuevos de `FIELD_ALIASES` funcionan (p. ej. `github_username` → `githubUsername`).

- [ ] **T-FE-20.04 · `createApplicationRequest`**
  - RF: RF-B-07 (CA-B-07-01).
  - Depende de: T-FE-20.03.
  - Hecho cuando: un test con MSW comprueba que la petición va a `POST /api/v1/job-openings/{id}/applications` con el cuerpo en `snake_case` y sin `Authorization`, que un `201` devuelve el dominio y que un `422` devuelve `ApiFailure` con `fieldErrors`.

- [ ] **T-FE-20.05 · MSW: crear postulación**
  - RF: RF-B-07.
  - Depende de: T-FE-20.04.
  - Hecho cuando: `handlers.ts` y `state.ts` crean postulaciones en memoria con un token sintético y responden `409 application_already_exists` con un email repetido; `handlers.test.ts` lo comprueba con los tipos generados.

- [ ] **T-FE-20.06 · Seguimiento: tipos, cliente y MSW** ⛔ Backend fase 3
  - RF: RF-B-08 (CA-B-08-01).
  - Depende de: T-FE-20.05.
  - Hecho cuando: se regenera `types.gen.ts`, existe `fromWireTracking`, y `getTrackingRequest(token)` envía `X-Tracking-Token`. Un test con MSW comprueba que la URL de la petición **no** contiene el token, y que el handler responde `404 application_not_found` con un token desconocido.

- [ ] **T-FE-20.07 · Panel: listado y detalle en el cliente** ⛔ Backend fase 4
  - RF: RF-B-09 (CA-B-09-01, CA-B-09-02).
  - Depende de: T-FE-20.05.
  - Hecho cuando: se regenera `types.gen.ts`; existen `fromWireApplicationSummary`, `fromWireApplicationDetail` y `fromWireApplicationPage`; y los tests de `listApplicationsRequest(token, jobOpeningId, {stage, page})` y `getApplicationRequest` con MSW pasan, con `?stage=` solo cuando hay filtro.

- [ ] **T-FE-20.08 · Panel: etapa y descarte en el cliente** ⛔ Backend fase 5
  - RF: RF-B-09 (CA-B-09-03); RF-F6-01 (CA-F6-01-01).
  - Depende de: T-FE-20.07.
  - Hecho cuando: los tests con MSW comprueban que `changeStageRequest` envía `{stage}` y que `rejectRequest` envía `{reasons, internal_note}` (nota vacía → `null`). Los dos devuelven el detalle y el handler responde `409 invalid_stage_transition` al retroceder o con una postulación `rejected`.

## Fase 21 · Formulario de postulación

- [ ] **T-FE-21.01 · Campos básicos**
  - RF: RF-B-07.
  - Depende de: T-FE-19.06, T-FE-20.04.
  - Hecho cuando: un test de `ApplicationForm` encuentra por su etiqueta el nombre, el email, el usuario de GitHub, el de GitLab y el idioma preferido. El idioma sale marcado con el idioma activo, tanto con `es` como con `en`, y se puede cambiar.

- [ ] **T-FE-21.02 · Consentimiento condicional**
  - RF: RF-B-07 (CA-B-07-03).
  - Depende de: T-FE-21.01.
  - Hecho cuando: un test comprueba que la casilla no existe sin usuarios, que aparece al escribir uno, y que desaparece y deja de enviarse (`false`) al borrarlo.

- [ ] **T-FE-21.03 · Habilidades declaradas (máx. 15)**
  - RF: RF-F1-07 (CA-F1-07-02).
  - Depende de: T-FE-21.01.
  - Hecho cuando: el formulario usa `SkillPicker` con el catálogo de `GET /v1/skills`, y un test comprueba que con 15 elegidas no se puede añadir la 16.ª y que se anuncia el límite. Si hace falta una prop `maxSelected` en `SkillPicker`, los tests de `SkillPicker` siguen pasando.

- [ ] **T-FE-21.04 · Comprobación previa sin envío**
  - RF: RF-B-07 (CA-B-07-02, CA-B-07-03).
  - Depende de: T-FE-19.05, T-FE-21.02, T-FE-21.03.
  - Hecho cuando: un test comprueba que, sin cuenta ni habilidad, enviar muestra `application_requires_evidence_source`, y con usuario y sin consentimiento muestra el error en la casilla. En los dos casos MSW no recibe ninguna petición y el foco va al primer campo inválido (`focusFirstInvalid`).

- [ ] **T-FE-21.05 · Envío y estado de envío**
  - RF: RF-B-07 (CA-B-07-01).
  - Depende de: T-FE-21.04.
  - Hecho cuando: un test comprueba que enviar un formulario válido hace **una sola** petición aunque se pulse dos veces, que el botón queda deshabilitado con su texto de "enviando" y que, con `201`, se llama a `onCreated` con el resultado.

- [ ] **T-FE-21.06 · Errores por campo del `422`**
  - RF: RF-B-07 (CA-B-07-05, CA-B-07-06); RF-F1-07 (CA-F1-07-02).
  - Depende de: T-FE-21.05, T-FE-20.02.
  - Hecho cuando: un test comprueba que, con `invalid_code_host_accounts`, `account_is_organization` aparece en GitHub y `unavailable` en GitLab a la vez; que con `invalid_declared_skills` aparecen sus motivos y se marcan las habilidades de `unknownSkillIds`; y que el `message` del servidor no aparece nunca.

- [ ] **T-FE-21.07 · Errores generales y conservar lo escrito**
  - RF: RF-B-07 (CA-B-07-07, CA-B-07-09, CA-B-07-14).
  - Depende de: T-FE-21.06.
  - Hecho cuando: un test comprueba que, con `503 code_host_unavailable` y con un error de red, se ve el mensaje y los siete valores siguen en el formulario; que `409 application_already_exists` explica que el enlace no se recupera; y que `409 job_opening_not_accepting_applications` y `404 job_opening_not_found` muestran su texto.

- [ ] **T-FE-21.08 · Sección de postulación en el detalle público**
  - RF: RF-B-07.
  - Depende de: T-FE-21.07.
  - Hecho cuando: `PublicJobDetailPage` monta `ApplicationSection` solo con `status = published`; los tests comprueban que con `closed` no hay formulario y sí el aviso de cerrada; y `PublicJobDetailPage.test.tsx` y `detailPhoto.test.tsx` siguen pasando.

## Fase 22 · Confirmación

- [ ] **T-FE-22.01 · Confirmación en lugar del formulario**
  - RF: RF-B-07 (CA-B-07-13).
  - Depende de: T-FE-19.03, T-FE-21.08.
  - Hecho cuando: un test comprueba que, tras `201`, el formulario desaparece y se ve el enlace `<origin>/tracking#<token>` en un campo de solo lectura, con el aviso de que no se recupera, y que el foco va al título de la confirmación. La URL de la página no cambia.

- [ ] **T-FE-22.02 · Botón de copiar**
  - RF: RF-B-07 (CA-B-07-13).
  - Depende de: T-FE-22.01.
  - Hecho cuando: un test con `navigator.clipboard.writeText` simulado comprueba que se copia el enlace exacto y que "copiado" se anuncia en `aria-live`. Si `clipboard` no existe o falla, el enlace queda seleccionado y se pide copiarlo a mano.

- [ ] **T-FE-22.03 · El token no se guarda en ningún sitio**
  - RF: RF-B-07; RF-B-08; RNF-FE-09.
  - Depende de: T-FE-22.02.
  - Hecho cuando: un test comprueba que, tras `201`, el token no aparece en `localStorage`, `sessionStorage`, `window.location.href` ni `document.title`, y que `console` no recibe ninguna llamada que lo contenga.

## Fase 23 · Seguimiento

- [ ] **T-FE-23.01 · Página de seguimiento: enlace no válido**
  - RF: RF-B-08 (CA-B-08-06).
  - Depende de: T-FE-19.01, T-FE-19.03, T-FE-19.06.
  - Hecho cuando: `/tracking` sin fragmento (o con `#` solo) muestra "enlace no válido" sin botón de reintento, MSW no recibe ninguna petición, y el título del documento es el genérico `tracking.title`.

- [ ] **T-FE-23.02 · Seguimiento cargado** ⛔ Backend fase 3
  - RF: RF-B-08 (CA-B-08-01).
  - Depende de: T-FE-23.01, T-FE-20.06.
  - Hecho cuando: un test con `/tracking#<token>` comprueba que se ven el título de la vacante, la fecha con `Intl` en el idioma activo, la etapa visible traducida (`received`, `in_review` y `rejected`) y las habilidades declaradas; y que, al cambiar de idioma, cambian la etapa y la fecha pero no el título.

- [ ] **T-FE-23.03 · `404`, errores y cambio de fragmento**
  - RF: RF-B-08 (CA-B-08-06).
  - Depende de: T-FE-23.02.
  - Hecho cuando: un test comprueba que `404` muestra "enlace no válido" sin reintento; que `500` y un error de red muestran un error con reintento que vuelve a pedir; y que, al cambiar el fragmento (`hashchange`), se pide con el token nuevo.

## Fase 24 · Panel: listado

- [ ] **T-FE-24.01 · Etiquetas y badge de etapa**
  - RF: RF-B-09.
  - Depende de: T-FE-19.07.
  - Hecho cuando: un test de `StageBadge` comprueba que las cinco etapas muestran su texto en los dos idiomas, que el color no es la única pista (texto visible) y que `stageLabels` cubre las cinco etapas y los cuatro motivos.

- [ ] **T-FE-24.02 · Página de listado** ⛔ Backend fase 4
  - RF: RF-B-09 (CA-B-09-01).
  - Depende de: T-FE-19.01, T-FE-20.07, T-FE-24.01.
  - Hecho cuando: un test comprueba que `/panel/jobs/:id/applications` (dentro de `ProtectedRoute`) muestra el título de la vacante y una fila por postulación en el orden de la API, con nombre, fecha `Intl`, etapa y usuarios, y sin email; que cada fila enlaza a `/panel/applications/:id`; que hay un estado vacío; y que `404 job_opening_not_found` muestra no encontrada.

- [ ] **T-FE-24.03 · "Cargar más"**
  - RF: RF-B-09 (CA-B-09-01).
  - Depende de: T-FE-24.02.
  - Hecho cuando: un test con 25 postulaciones y `page_size` 20 comprueba que se ven 20, que "Cargar más" añade las 5 restantes sin repetir ninguna y que el botón desaparece al llegar a `total`.

- [ ] **T-FE-24.04 · Filtro por etapa**
  - RF: RF-B-09 (CA-B-09-02).
  - Depende de: T-FE-19.04, T-FE-24.03.
  - Hecho cuando: un test comprueba que elegir `interview` pone `?stage=interview` en la URL, que la petición lleva ese filtro, que la lista vuelve a la página 1 y que, al recargar con `?stage=interview`, el filtro se mantiene. "Todas" quita el parámetro.

- [ ] **T-FE-24.05 · Enlace desde la vacante y vacante cerrada**
  - RF: RF-B-09 (CA-B-09-06).
  - Depende de: T-FE-24.02.
  - Hecho cuando: un test comprueba que `JobPostingDetailPage` muestra "Ver postulaciones" con `published` y con `closed`, pero no con `draft`, y que el listado de una vacante `closed` se carga. Los tests de 001 siguen pasando.

- [ ] **T-FE-24.06 · Rutas nuevas protegidas**
  - RF: RF-B-09; CA-API-32 (reflejo).
  - Depende de: T-FE-24.02.
  - Hecho cuando: `ProtectedRoute.test.tsx` (o `global401.test.tsx`) comprueba que `/panel/jobs/:id/applications` y `/panel/applications/:id` sin sesión redirigen a `/login?returnTo=…`, y que un `401` durante la carga limpia la sesión.

## Fase 25 · Panel: detalle, etapa y descarte

- [ ] **T-FE-25.01 · Detalle de la postulación** ⛔ Backend fase 4
  - RF: RF-B-09; CA-API-30 (reflejo).
  - Depende de: T-FE-20.07, T-FE-24.01.
  - Hecho cuando: un test comprueba que `/panel/applications/:id` muestra todos los campos de spec §9.2 (email, usuarios, idioma, consentimiento, habilidades, etapa real, fechas con `Intl`), que hay un enlace de vuelta al listado de su vacante, y que `404 application_not_found` muestra no encontrada con reintento.

- [ ] **T-FE-25.02 · `ConfirmDialog` con contenido y variante**
  - RF: RF-B-09 (CA-B-09-07); RF-F6-01 (CA-F6-01-03).
  - Depende de: —.
  - Hecho cuando: `ConfirmDialog` acepta `children` y `confirmVariant` (`danger` por defecto); `ConfirmDialog.test.tsx` sigue pasando sin cambios; y un test nuevo comprueba que se renderizan los `children` y que se usa la variante primaria.

- [ ] **T-FE-25.03 · Avanzar de etapa** ⛔ Backend fase 5
  - RF: RF-B-09 (CA-B-09-03, CA-B-09-04).
  - Depende de: T-FE-19.02, T-FE-20.08, T-FE-25.01.
  - Hecho cuando: un test comprueba lo siguiente:
    - Con `received` hay botones para `in_review`, `interview` y `offer`; con `offer` y con `rejected` no hay ninguno.
    - Avanzar una etapa no abre ningún diálogo y la etapa y `updated_at` salen de la respuesta, sin cambio previo.
    - Los botones quedan deshabilitados mientras se procesa.

- [ ] **T-FE-25.04 · Confirmar el salto de etapas**
  - RF: RF-B-09 (CA-B-09-07).
  - Depende de: T-FE-25.02, T-FE-25.03.
  - Hecho cuando: un test comprueba que `received → offer` abre la confirmación nombrando la etapa destino, que "Cancelar" no envía nada y que "Confirmar" envía `{stage: 'offer'}`.

- [ ] **T-FE-25.05 · `409` al cambiar de etapa**
  - RF: RF-B-09 (CA-B-09-05).
  - Depende de: T-FE-25.03.
  - Hecho cuando: un test comprueba que, con `409 invalid_stage_transition`, el detalle se recarga en su sitio (sin pasar por la carga) y muestra la etapa nueva del servidor y el aviso traducido.

- [ ] **T-FE-25.06 · Diálogo de descarte**
  - RF: RF-F6-01 (CA-F6-01-02, CA-F6-01-03).
  - Depende de: T-FE-25.02, T-FE-19.07.
  - Hecho cuando: un test comprueba lo siguiente:
    - El diálogo muestra los cuatro motivos como casillas, la nota con su contador y el aviso de que no se puede deshacer.
    - Confirmar sin motivos muestra `rejection_reason_required` sin hacer ninguna petición.
    - Una nota de más de 2000 caracteres se marca como inválida sin hacer ninguna petición.

- [ ] **T-FE-25.07 · Descartar** ⛔ Backend fase 5
  - RF: RF-F6-01 (CA-F6-01-01); RF-B-09 (CA-B-09-04).
  - Depende de: T-FE-25.06, T-FE-20.08.
  - Hecho cuando: un test comprueba que se envían los motivos y la nota recortada; que el detalle pasa a `rejected` con los motivos y la nota, y sin acciones; y que un `409` al descartar recarga y avisa.

- [ ] **T-FE-25.08 · Gestionar las postulaciones de una vacante cerrada**
  - RF: RF-B-09 (CA-B-09-06).
  - Depende de: T-FE-25.03, T-FE-25.07.
  - Hecho cuando: un test con `job_opening.status = closed` comprueba que se puede avanzar de etapa y descartar igual que con `published`.

## Fase 26 · Cierre

- [ ] **T-FE-26.01 · Repaso de textos y errores**
  - RF: RNF-FE-01; RNF-FE-02; constitución IX.
  - Depende de: todas las de las fases 19–25.
  - Hecho cuando: pasan `dictionaryParity.test.ts`, `noHardcodedText.test.ts` y `sourceEncoding.test.ts`; cada código y motivo de plan §8 tiene texto en `es` y `en`; y `npm run test`, `npm run lint` y `npm run build` están sin errores ni avisos.

- [ ] **T-FE-26.02 · Contrato sin deriva**
  - RF: RNF-BE-21; constitución XI.
  - Depende de: T-FE-26.01 y el backend en su fase 7.
  - Hecho cuando: `npm run generate:api` sobre el `/openapi.json` final no produce diferencias y el job `frontend-contract` está en verde en el MR.

- [ ] **T-FE-26.03 · Responsive y teclado**
  - RF: RNF-FE-03; RNF-FE-05.
  - Depende de: T-FE-26.01.
  - Hecho cuando: a 360, 768 y 1280 px no hay scroll horizontal ni solapamientos en el detalle público con formulario, la confirmación, el seguimiento, el listado y el detalle del panel; y todo se puede usar con teclado (diálogos con `Esc` y foco devuelto). Se adjuntan capturas en el MR.

- [ ] **T-FE-26.04 · Lighthouse**
  - RF: RNF-FE-04 a RNF-FE-08.
  - Depende de: T-FE-26.03.
  - Hecho cuando: Lighthouse sobre `vite preview` en `/jobs/:id` (con formulario) y en `/tracking` da Performance ≥ 90, Accessibility ≥ 95, Best Practices ≥ 90 y SEO ≥ 90 en la página pública. Se adjunta el informe al MR.

- [ ] **T-FE-26.05 · Cabeceras en el despliegue de vista previa**
  - RF: RF-B-08 (CA-B-08-07); RNF-FE-10; RNF-FE-11.
  - Depende de: T-FE-19.08.
  - Hecho cuando: en la vista previa de Cloudflare Pages, DevTools (o `curl -I`) muestra `Referrer-Policy: no-referrer` y `X-Robots-Tag: noindex` en `/tracking`, y no en `/`. Se adjunta captura en el MR.

- [ ] **T-FE-26.06 · Recorrido de la demo**
  - RF: RF-B-07; RF-B-08; RF-B-09; RF-F1-07; RF-F6-01.
  - Depende de: T-FE-26.01 a T-FE-26.05.
  - Hecho cuando: con el backend real (`docker compose up` o la vista previa), en `es` y en `en`, se completa el recorrido de los pasos 3, 5 y 6 de la demo:
    - Postularse con una cuenta del equipo y abrir el enlace copiado en otra pestaña.
    - Pasar la postulación a entrevista y filtrar por etapa.
    - Descartar con motivo y comprobar que el candidato sigue viendo `in_review`.

    Se anota el resultado en el MR.

- [ ] **T-FE-26.07 · Cierre de la feature 002 en el frontend**
  - RF: todos los anteriores.
  - Depende de: T-FE-26.06.
  - Hecho cuando: todas las casillas de este archivo están marcadas, la tabla §11 del `plan.md` coincide con los tests (cada CA con parte de interfaz tiene al menos un test con su id en el nombre) y el MR resume qué RF y RNF cubre y qué queda pendiente.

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
