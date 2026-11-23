# Tasks · 003 Perfil verificado · Frontend

Versión 0.1 · 23 de noviembre de 2026 · Raúl y Aniel
Ruta en el repo: `specs/003-perfil-verificado/frontend/tasks.md`

Fuente: `specs/003-perfil-verificado/frontend/plan.md` (v0.1) y `specs/003-perfil-verificado/spec.md` (v0.3). Estado: **propuesta**. No se escribe código hasta que la spec y el plan estén aprobados (constitución I). Solo se marca este archivo; `spec.md`, `plan.md`, `docs/` y la constitución no se tocan.

## Convenciones

- Cada tarea dura **menos de 30 min**. El orden es el de dependencia: no se empieza una hasta que la anterior esté en verde.
- `[ ]` pendiente · `[x]` hecha. No se marca `[x]` hasta que sus tests, `npm run lint` y `npm run build` pasan (constitución VII).
- **RF**: requisitos y criterios `CA` que cubre la tarea.
- **Hecho cuando**: condición verificable (test con id de criterio, comando o evidencia en el MR).
- ⛔: depende del contrato real del backend (`/openapi.json` de la spec 003 §11); no se cierra hasta que esté publicado.
- Requiere que los módulos `applications` y `recruiter-applications` del frontend de 002 estén en `main`. No se reconstruyen aquí.
- Ninguna dependencia nueva (constitución X).

## Fase 0 · Piezas puras y textos (sin contrato)

- [ ] **T-FE-27 · Claves de textos de F1 en los dos idiomas**
  - RF: RF-B-10, RNF-FE-01; apoyo a RF-F1-01, RF-F1-03, RF-F1-04, RF-F1-06.
  - Depende de: —.
  - Hecho cuando: `dictionaryParity.test.ts` y `noHardcodedText.test.ts` pasan con los espacios `verifiedProfile.*`, `ownershipVerification.*`, `analysis.*` y los tres textos nuevos de `errors.*`; no hay claves vacías en `es.json` ni en `en.json`.

- [ ] **T-FE-28 · Etiquetas puras de estados, niveles y resultados**
  - RF: RF-F1-01 (CA-F1-04-02), RF-F1-03 (CA-F1-04-08), RF-F1-04, RF-F1-06; RF-B-10.
  - Depende de: T-FE-27.
  - Hecho cuando: un test unitario recorre los 5 `AnalysisStatus`, los 4 `AnalysisError`, `strong`/`weak`, los 4 resultados de propiedad y "sin evidencia", y falla si alguna clave no existe en los dos idiomas.

- [ ] **T-FE-29 · Agrupación de habilidades por categoría**
  - RF: RF-F1-02 (vista), RF-F1-04 (CA-F1-04-01).
  - Depende de: —.
  - Hecho cuando: `groupDetectedSkills.test.ts` comprueba que respeta el orden de la API, agrupa categorías repetidas, no muta la entrada y devuelve `[]` con un perfil sin detectadas.

- [ ] **T-FE-30 · Máquina de sondeo del análisis**
  - RF: RF-F1-01, RF-F1-04 (CA-F1-04-07).
  - Depende de: —.
  - Hecho cuando: un test con relojes falsos verifica una llamada cada 5 s en `pending`/`running`, parada en `completed`/`failed` y a los 2 minutos con estado `timedOut`, y ninguna llamada en `not_applicable`.

- [ ] **T-FE-31 · Copia del código con respaldo accesible**
  - RF: RF-F1-06 (CA-F1-06-11).
  - Depende de: T-FE-27.
  - Hecho cuando: un test simula `navigator.clipboard.writeText`, su fallo y su ausencia; el código queda seleccionable y el resultado se anuncia por `aria-live` con texto traducido.

- [ ] **T-FE-32 · Avisos del formulario y casilla de consentimiento**
  - RF: RF-B-07, RF-F1-06 (CA-F1-06-12), RF-F1-07.
  - Depende de: T-FE-27 y frontend de 002 en `main`.
  - Hecho cuando: un test de `ApplicationForm` muestra el aviso de repos fijados, el de repos solo personales y la casilla que dice que la cuenta es del candidato, y comprueba que no se envía ninguna petición nueva.

- [ ] **T-FE-33 · Tres códigos de error estables**
  - RF: RF-B-10 (CA-API-36, CA-API-37), RF-F1-01, RF-F1-06.
  - Depende de: T-FE-27.
  - Hecho cuando: un test mapea `analysis_not_relaunchable`, `application_has_no_accounts` y `too_many_ownership_checks` sin caer en `unknown`, conserva `fieldErrors` y nunca devuelve el `message` del servidor.

## Fase 1 · Contrato y acceso a la API ⛔

- [ ] **T-FE-34 · Regenerar tipos desde el contrato real** ⛔
  - RF: transversal, constitución XI; apoyo a RF-F1-01, RF-F1-04, RF-F1-06.
  - Depende de: `backend/plan.md` aprobado y `frontend/openapi/openapi.json` actualizado.
  - Hecho cuando: `npm run generate:api` incluye `ownership_challenge_code`, los campos de análisis, `verified_profile`, `ownership_check` y los dos endpoints nuevos; una segunda ejecución no produce diff y `tsc -b` pasa.

- [ ] **T-FE-35 · Frontera `wire.ts` del perfil y los campos aditivos** ⛔
  - RF: RF-B-08, RF-B-09, RF-F1-04 (CA-F1-04-04, 05), RF-F1-06.
  - Depende de: T-FE-34.
  - Hecho cuando: un test de `wire.ts` mapea las dos formas de `verified_profile`, `ownership_check` y `analysis_*` a dominio `camelCase`, y el tipo del candidato no expone usuarios, fechas de verificación ni `evidence`.

- [ ] **T-FE-36 · Handlers MSW y fixtures de los dos endpoints** ⛔
  - RF: transversal; da soporte a RF-F1-01, RF-F1-04, RF-F1-06.
  - Depende de: T-FE-34, T-FE-35.
  - Hecho cuando: MSW responde la verificación y el relanzamiento con las formas de la spec §11.4 y los casos `200`, `202`, `404`, `409`, `429` y `503`, usando solo tipos generados y sin llamadas de red reales.

- [ ] **T-FE-37 · Llamada de verificación de propiedad** ⛔
  - RF: RF-F1-06 (CA-F1-06-03, CA-F1-06-05).
  - Depende de: T-FE-34, T-FE-35, T-FE-36.
  - Hecho cuando: un test con MSW comprueba que `verifyOwnershipRequest` envía `X-Tracking-Token` sin sesión, que el token no aparece en la URL y que devuelve `ownershipCheck` tal cual llegó.

- [ ] **T-FE-38 · Llamada de relanzamiento del análisis** ⛔
  - RF: RF-F1-01 (CA-F1-01-12, CA-F1-01-13).
  - Depende de: T-FE-34, T-FE-35, T-FE-36.
  - Hecho cuando: un test con MSW comprueba que `relaunchAnalysisRequest` envía `Bearer`, recibe el detalle del `202` y no expone el código de error como texto visible.

## Fase 2 · Vista compartida `features/verified-profile`

- [ ] **T-FE-39 · `VerifiedProfileView` para el candidato**
  - RF: RF-F1-04 (CA-F1-04-04, 05), RF-F1-06, RF-F1-07 (CA-F1-07-03, 04).
  - Depende de: T-FE-28, T-FE-29, T-FE-35.
  - Hecho cuando: un test de render con datos del panel comprueba que no aparecen usuarios, nombres de repo, enlaces ni fechas de verificación, y que las declaradas sin detectar van en su bloque.

- [ ] **T-FE-40 · `VerifiedProfileView` para el reclutador y lista de pruebas**
  - RF: RF-F1-02, RF-F1-03, RF-F1-04 (CA-F1-04-01, 08, 10).
  - Depende de: T-FE-28, T-FE-39.
  - Hecho cuando: un test con 6 evidencias muestra como máximo 5, cada enlace con `target="_blank"` y `rel="noopener noreferrer"`, los dos niveles y la marca de cuenta sin verificar; nunca aparece "no sabe".

- [ ] **T-FE-41 · Badge de estado y motivo del análisis**
  - RF: RF-F1-01 (CA-F1-04-02), RF-F1-04.
  - Depende de: T-FE-28.
  - Hecho cuando: un test parametrizado muestra los 5 estados con texto traducido y, solo con `failed`, su `AnalysisError`; con `pending`/`running` no se pinta un perfil vacío.

- [ ] **T-FE-42 · Botón de relanzar (presentación)**
  - RF: RF-F1-01 (CA-F1-04-09).
  - Depende de: T-FE-28, T-FE-33.
  - Hecho cuando: un test de componente renderiza el botón solo con `failed`, lo deshabilita mientras envía y no lo renderiza con `completed`, `not_applicable`, `pending` ni `running`.

## Fase 3 · Candidato: formulario, confirmación y seguimiento

- [ ] **T-FE-43 · Código de verificación en la confirmación**
  - RF: RF-F1-06 (CA-F1-06-01, 11).
  - Depende de: T-FE-31, T-FE-35.
  - Hecho cuando: un test con una `201` que trae código muestra los grupos, el botón de copiar y el anuncio; sin cuentas no aparece nada y el código no queda en la URL ni en almacenamiento.

- [ ] **T-FE-44 · Seguimiento: estado del análisis y perfil**
  - RF: RF-B-08, RF-F1-01, RF-F1-04 (CA-F1-04-02, 05).
  - Depende de: T-FE-35, T-FE-36, T-FE-39, T-FE-41.
  - Hecho cuando: tests con `pending`, `failed` y `completed` muestran estado o perfil según corresponda, sin campos del reclutador y sin romperse con un `verified_profile` vacío.

- [ ] **T-FE-45 · Bloque de verificación en el seguimiento**
  - RF: RF-F1-06 (CA-F1-06-01, 09, 11).
  - Depende de: T-FE-28, T-FE-31, T-FE-37, T-FE-43.
  - Hecho cuando: un test pulsa "verificar", comprueba la cabecera `X-Tracking-Token`, pinta el código y los avisos, y actualiza el estado de cada cuenta con la respuesta sin recargar la página.

- [ ] **T-FE-46 · Resultados parciales por cuenta**
  - RF: RF-F1-06 (CA-F1-06-03, 05).
  - Depende de: T-FE-45.
  - Hecho cuando: un test con `verified` en GitHub y `code_not_found` en GitLab muestra ambos mensajes junto a su cuenta; con todas verificadas no se repite ninguna comprobación que llame al proveedor.

- [ ] **T-FE-47 · Límites y errores de la verificación**
  - RF: RF-F1-06 (CA-F1-06-06), RF-B-08.
  - Depende de: T-FE-33, T-FE-45.
  - Hecho cuando: tests de `429` muestran la espera de 10 minutos y deshabilitan el botón sin reintentos; `503` ofrece reintento manual; `404` muestra "enlace no válido" sin botón de reintento.

- [ ] **T-FE-48 · Sondeo del análisis en el seguimiento**
  - RF: RF-F1-01, RF-F1-04 (CA-F1-04-07).
  - Depende de: T-FE-30, T-FE-44.
  - Hecho cuando: un test con relojes falsos registra una petición cada 5 s en `pending`, ninguna tras `completed` y una opción de recargar a los 2 minutos; la verificación de cuentas nunca se sondea sola.

- [ ] **T-FE-49 · Nivel con cuentas verificadas tras verificar**
  - RF: RF-F1-03 (CA-F1-03-04), RF-F1-04 (CA-F1-04-08).
  - Depende de: T-FE-40, T-FE-45.
  - Hecho cuando: un test cambia el fixture tras la verificación y comprueba que un nuevo `GET` del seguimiento pinta el `verifiedEvidenceLevel` devuelto y quita la marca de dependencia cuando ya coincide.

## Fase 4 · Panel del reclutador

- [ ] **T-FE-50 · Estado del análisis en el listado**
  - RF: RF-B-09, RF-F1-01 (CA-F1-04-03).
  - Depende de: T-FE-35, T-FE-36, T-FE-41.
  - Hecho cuando: un test de `ApplicationRow` muestra el badge de `analysisStatus` en cada fila y no pide el perfil completo.

- [ ] **T-FE-51 · Perfil completo en el detalle**
  - RF: RF-F1-02, RF-F1-04 (CA-F1-04-01, 04, 08), RF-F1-06 (CA-F1-06-09).
  - Depende de: T-FE-35, T-FE-40, T-FE-41.
  - Hecho cuando: un test del detalle muestra cuentas verificadas/no verificadas, niveles, pruebas y declaradas aparte; con `pending`/`running`/`failed` muestra el estado en lugar de un perfil vacío.

- [ ] **T-FE-52 · Relanzar un análisis fallido**
  - RF: RF-F1-01 (CA-F1-01-12, CA-F1-04-09).
  - Depende de: T-FE-36, T-FE-38, T-FE-42.
  - Hecho cuando: un test con `failed` envía `POST …/analysis` con sesión, pinta el detalle `running` del `202` y un doble clic no genera dos peticiones.

- [ ] **T-FE-53 · Conflicto y no encontrado al relanzar**
  - RF: RF-F1-01 (CA-F1-01-13, CA-API-36).
  - Depende de: T-FE-33, T-FE-52.
  - Hecho cuando: un test de `409 analysis_not_relaunchable` recarga el detalle y avisa con texto traducido; un `404 application_not_found` muestra no encontrada; el `message` del servidor no aparece.

- [ ] **T-FE-54 · Sondeo del análisis en el detalle del panel**
  - RF: RF-F1-01, RF-F1-04 (CA-F1-04-07); RF-F1-06 (D-FE-38).
  - Depende de: T-FE-30, T-FE-51.
  - Hecho cuando: un test con relojes falsos sondea cada 5 s solo en `pending`/`running`, para al terminar o a los 2 minutos, y no incluye ninguna petición de verificación de propiedad.

## Fase 5 · Cierre y calidad

- [ ] **T-FE-55 · Puertas estáticas y paridad final**
  - RF: RF-B-10, RNF-FE-01, RNF-FE-02; apoyo a todos los RF de la feature.
  - Depende de: T-FE-27 a T-FE-54.
  - Hecho cuando: `npm run test`, `npm run lint` y `npm run build` pasan sin avisos nuevos, y los tests de paridad y textos fijos cubren todas las claves añadidas.

- [ ] **T-FE-56 · Recorrido de la demo (pasos 3 y 4) y privacidad**
  - RF: RF-B-07, RF-B-08, RF-F1-01, RF-F1-04, RF-F1-06, RF-F1-07; RF-B-10.
  - Depende de: T-FE-32, T-FE-43 a T-FE-49, T-FE-51 a T-FE-54.
  - Hecho cuando: un test de integración recorre postular → copiar código → verificar → ver perfil en el panel, en `es` y en `en`, y afirma que el token y el código no aparecen en URL, `localStorage`, `sessionStorage`, título ni logs.

- [ ] **T-FE-57 · Revisión manual y evidencia de RNF**
  - RF: RNF-FE-03 a RNF-FE-11; apoyo a RF-F1-04 y RF-F1-06.
  - Depende de: T-FE-55, T-FE-56.
  - Hecho cuando: se adjuntan capturas a 360/768/1280 px sin scroll horizontal ni solapamientos, resultados de Lighthouse sobre `vite preview` (Performance ≥ 90, Accessibility ≥ 95, Best Practices ≥ 90, SEO ≥ 90) y comprobación en DevTools de las cabeceras de `/tracking` y de que el código no se guarda.
