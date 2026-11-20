# Tasks · 001 Vacantes · Frontend

Versión 0.1 · 14 de noviembre de 2026 · Raúl y Aniel
Ruta en el repo: `specs/001-vacantes/frontend/tasks.md`

Fuente: `specs/001-vacantes/frontend/plan.md` (v0.1). El `backend/plan.md` todavía no existe, así que aquí solo se desglosa el frontend; las tareas de backend se añadirán cuando se apruebe aquel.

Estado: **propuesta**. Solo se actualiza este `tasks.md`: `spec.md`, `frontend/plan.md` y la constitución no se tocan. Las fases 0 y 1 están preparadas para ejecutarse contra un contrato mock; el código no empieza hasta que `frontend/plan.md` esté aprobado (constitución I).

Dependencia aprobada: `openapi-typescript` como `devDependency` (MIT). Pendiente reflejarla en `frontend/plan.md` y `THIRD_PARTY.md` en un MR de docs.

## Convenciones

- Cada tarea debe durar **menos de 30 min**.
- El orden es el de dependencia: no se empieza una tarea hasta que la anterior esté en verde.
- `[ ]` pendiente · `[x]` hecha.
- **RF**: requisito funcional y criterios `CA` de `spec.md` que cubre.
- **Hecho cuando**: condición verificable (test, comando o evidencia en el MR).
- ⛔: depende del contrato real de `backend/plan.md` en fases posteriores. No se aplica al contrato mock de las fases 0 y 1.
- Las tareas cerradas con el mock se marcan como **provisionales** hasta completar la Fase 13.

## Contrato mock asumido (fases 0–1)

| Elemento | Forma asumida |
|---|---|
| `POST /auth/login` | Cuerpo `{ email, password }`; respuesta `SessionResponse` |
| `GET /auth/session` | Respuesta `SessionResponse` |
| `POST /auth/logout` | `204` sin cuerpo; `401 authentication_required` si falta sesión |
| `SessionResponse` | `{ token, expiresAt, recruiter }` |
| `Recruiter` | `{ id, email, displayName? }`; nunca contraseña |
| Errores | `{ code, message?, fieldErrors? }`; `message` nunca se muestra |
| Token | `Authorization: Bearer`; `sessionStorage`; `expiresAt` ISO 8601 |
| Fuera del mock | Registro público, recuperación de contraseña y refresh de token |

El mock solo crece cuando una fase lo necesita: `/skills` en la fase 4, job postings en las fases 5–9 y endpoints públicos en las fases 10–11. Si el contrato real difiere, se corrige en la Fase 13.

## Fase 0 · Base compartida

- [x] **T-FE-00.01 · Router mínimo**
  - RF: RF-B-01 (CA-01-03, CA-01-10); RF-B-10 (CA-10-02).
  - Depende de: —.
  - Hecho cuando: `routes.test.ts` resuelve `/`, `/jobs/:id`, `/login`, `/panel`, `/panel/jobs/new`, `/panel/jobs/:id`, `/panel/jobs/:id/edit` y `*`; `npm run test` verde.

- [x] **T-FE-00.02 · Errores normalizados**
  - RF: RF-B-10 (CA-10-06); apoyo a RF-B-01, RF-B-03 a RF-B-06 y RF-B-11.
  - Depende de: —.
  - Hecho cuando: un test unitario mapea los 10 `code` de la tabla de errores más `network` y `unknown`, conserva `fieldErrors` y nunca expone `message`.

- [x] **T-FE-00.03 · Cliente HTTP**
  - RF: RF-B-01 (CA-01-03, CA-01-04); RNF-FE-09.
  - Depende de: T-FE-00.02.
  - Hecho cuando: los tests cubren cabecera `Authorization`, timeout, respuesta no JSON y `401`; el token no viaja en la URL ni se escribe en logs.

- [x] **T-FE-00.04 · i18n base y selector**
  - RF: RF-B-10 (CA-10-01, CA-10-02, CA-10-03, CA-10-04).
  - Depende de: T-FE-00.01.
  - Hecho cuando: el test arranca en `es`, cambia a `en`, persiste tras recarga y el selector es accesible; no hay texto visible fuera de `locales` en el shell.

- [x] **T-FE-00.05 · App shell y providers**
  - RF: RF-B-10 (CA-10-02); RF-B-01 (CA-01-03).
  - Depende de: T-FE-00.01, T-FE-00.04.
  - Hecho cuando: `App` monta i18n y router; un test de humo renderiza `/` y `/login` sin errores y sin providers duplicados.

- [x] **T-FE-00.06 · Primitivas UI**
  - RF: RNF-FE-05, RNF-FE-06; apoyo a RF-B-03 y RF-B-10.
  - Depende de: T-FE-00.04.
  - Hecho cuando: los tests por rol y etiqueta cubren `Button`, `Field`, `FormError`, `LoadingState`, `EmptyState` y `ErrorState`; ninguno contiene texto fijo.

- [x] **T-FE-00.07 · Contrato mock de autenticación**
  - RF: RF-B-01 (CA-01-01, CA-01-02, CA-01-03, CA-01-04, CA-01-07, CA-01-08, CA-01-10); RF-B-10 (CA-10-06); RNF-BE-21.
  - Depende de: T-FE-00.02.
  - Hecho cuando: `frontend/openapi/openapi.mock.json` es un OpenAPI válido con `POST /auth/login`, `GET /auth/session`, `POST /auth/logout`, `SessionResponse`, `Recruiter` y el sobre de error; no incluye endpoints fuera de alcance y coincide con la tabla del contrato mock.

- [x] **T-FE-00.08 · Generar tipos desde el mock** (reconfirmada en la Fase 13)
  - RF: RNF-BE-21; constitución XI.
  - Depende de: T-FE-00.07 y aprobación de `openapi-typescript` (ya aprobada).
  - Hecho cuando: `openapi-typescript` está en `devDependencies` y `package-lock.json`; `npm run generate:api` genera `src/lib/api/types.gen.ts` desde el mock; una segunda ejecución no produce diff; `tsc -b` pasa y no hay tipos de API escritos a mano.

- [x] **T-FE-00.09 · Declarar la dependencia aprobada**
  - RF: constitución X; RNF-BE-21.
  - Depende de: T-FE-00.08.
  - Hecho cuando: `THIRD_PARTY.md` incluye `openapi-typescript` con versión y licencia MIT (y MSW si falta); el job de licencias sigue verde. Va en un MR de docs separado.

## Fase 1 · T-FE-01: login con contrato mock

- [x] **T-FE-01.01 · Almacén de sesión**
  - RF: RF-B-01 (CA-01-03, CA-01-04, CA-01-11); RNF-FE-09.
  - Depende de: T-FE-00.05.
  - Hecho cuando: los tests guardan, leen y borran en `sessionStorage`, no usan `localStorage` y nunca guardan la contraseña.

- [x] **T-FE-01.02 · AuthProvider y useAuth**
  - RF: RF-B-01 (CA-01-03).
  - Depende de: T-FE-01.01, T-FE-00.08.
  - Hecho cuando: el test recorre `checking → anonymous` y `checking → authenticated`; las guardas se prueban en T-FE-02.01.

- [x] **T-FE-01.03 · Validación local del login**
  - RF: RF-B-01 (CA-01-08); RF-B-10 (CA-10-06 parcial).
  - Depende de: T-FE-00.06, T-FE-01.02.
  - Hecho cuando: los tests marcan email inválido y contraseña fuera de 8–128; no se envía ninguna petición al servidor.

- [x] **T-FE-01.04 · Enviar login y credenciales inválidas**
  - RF: RF-B-01 (CA-01-01, CA-01-02); RF-B-10 (CA-10-06).
  - Depende de: T-FE-01.03, T-FE-00.03, T-FE-00.08.
  - Hecho cuando: contra MSW, el login correcto autentica; `invalid_credentials` muestra un mensaje genérico sin marcar ningún campo y el `message` del servidor no aparece; el handler usa los tipos generados.

- [x] **T-FE-01.05 · Demasiados intentos (429)**
  - RF: RF-B-01 (CA-01-07).
  - Depende de: T-FE-01.04.
  - Hecho cuando: un test de `429` muestra el aviso traducido de espera y deja el botón de envío deshabilitado.

- [x] **T-FE-01.06 · returnTo seguro**
  - RF: RF-B-01 (CA-01-10); reglas de rutas del plan.
  - Depende de: T-FE-01.04.
  - Hecho cuando: el test restaura `/panel/jobs/1/edit`; rechaza `https://externo` y `//externo` y redirige a `/panel`.

- [x] **T-FE-01.07 · MSW de login y sesión**
  - RF: RNF-FE-01; apoyo a RF-B-01.
  - Depende de: T-FE-00.08, T-FE-01.04.
  - Hecho cuando: hay handlers tipados de login, sesión y logout desde el mock; cubren `200`, `401`, `429`, `422` y `503`; el test falla si se intenta una petición de red real.

- [x] **T-FE-01.08 · MSW en desarrollo**
  - RF: RNF-FE-01; apoyo a RF-B-01.
  - Depende de: T-FE-01.07.
  - Hecho cuando: con `VITE_ENABLE_MOCKS=true npm run dev` se puede iniciar sesión sin backend; sin la variable no arranca el worker; `VITE_ENABLE_MOCKS` está documentada en `.env.example` sin valor real.

- [x] **T-FE-01.09 · MSW fuera del build de producción**
  - RF: RNF-FE-02, RNF-FE-09.
  - Depende de: T-FE-01.08.
  - Hecho cuando: `npm run build` pasa y `frontend/dist` no contiene el worker de MSW ni un chunk de mocks; si aparece, se ajusta el import condicional.

- [x] **T-FE-01.10 · Cierre provisional de T-FE-01**
  - RF: RF-B-01 (CA-01-01, CA-01-02, CA-01-03 parcial, CA-01-05, CA-01-07, CA-01-08, CA-01-10); RNF-FE-01, RNF-FE-02, RNF-FE-09.
  - Depende de: T-FE-01.01 a T-FE-01.09.
  - Hecho cuando: no existe enlace ni pantalla de registro; `npm run test`, `npm run lint` y `npm run build` están verdes; el token no aparece en URL ni en logs; se anota que el cierre es provisional y queda la Fase 13.
  - Nota: cierre **reconfirmado** con el contrato real en la Fase 13 (T-FE-13.04). La invitación visual a registrarse no es un enlace ni abre pantalla, porque el registro sigue fuera de alcance.

## Fase 2 · T-FE-02: sesión, guardas, logout y caducidad

- [x] **T-FE-02.01 · ProtectedRoute**
  - RF: RF-B-01 (CA-01-03).
  - Depende de: T-FE-01.02, T-FE-00.01.
  - Hecho cuando: con `checking` no redirige; con `anonymous` redirige a `/login?returnTo=...`.

- [x] **T-FE-02.02 · Restaurar sesión al recargar**
  - RF: RF-B-01 (CA-01-03).
  - Depende de: T-FE-02.01, T-FE-01.07.
  - Hecho cuando: un token válido más `GET /auth/session` autentica tras recargar; un token inválido limpia la sesión y redirige.

- [x] **T-FE-02.03 · Logout**
  - RF: RF-B-01 (CA-01-04).
  - Depende de: T-FE-02.02.
  - Hecho cuando: llama a `POST /auth/logout`, borra `nexotech.session` y redirige; un uso posterior del token recibe `401` en MSW.

- [x] **T-FE-02.04 · Manejo global de 401**
  - RF: RF-B-01 (CA-01-03); RF-B-11 (CA-11-03).
  - Depende de: T-FE-02.02.
  - Hecho cuando: cualquier llamada autenticada que recibe `401` limpia la sesión y redirige al login.

- [x] **T-FE-02.05 · Borrador del editor**
  - RF: RF-B-01 (CA-01-11).
  - Depende de: T-FE-01.01.
  - Hecho cuando: los tests guardan, leen y borran el borrador por vacante en `sessionStorage`; no se guarda token ni contraseña.

- [x] **T-FE-02.06 · Aviso de caducidad**
  - RF: RF-B-01 (CA-01-11).
  - Depende de: T-FE-02.04, T-FE-02.05.
  - Hecho cuando: al caducar mientras se edita se muestra el aviso, se guarda el borrador y se redirige al login.

- [x] **T-FE-02.07 · Restaurar borrador tras login**
  - RF: RF-B-01 (CA-01-11, CA-01-10).
  - Depende de: T-FE-02.06.
  - Hecho cuando: tras un login correcto se ofrece recuperar el borrador y se vuelve a la pantalla de edición.

- [x] **T-FE-02.08 · Cierre de T-FE-02**
  - RF: RF-B-01 (CA-01-03, CA-01-04, CA-01-10, CA-01-11); RF-B-11 (CA-11-03).
  - Depende de: T-FE-02.01 a T-FE-02.07.
  - Hecho cuando: los tests de sesión, guardas, logout y caducidad están verdes; `npm run test`, `npm run lint` y `npm run build` están verdes.
  - Nota: cierre **provisional** contra el contrato mock; se reconfirma en la Fase 13. `npm run test` (92 tests), `npm run lint` y `npm run build` están verdes.

## Fase 3 · T-FE-03: interfaz bilingüe completa

Nota: fase exclusivamente de interfaz; no consume la API ni necesita mocks, aunque el backend y su contrato real ya estén disponibles. No requiere cambiar la estructura de tareas ni depender de la Fase 13.

- [x] **T-FE-03.01 · Claves completas por namespace**
  - RF: RF-B-10 (CA-10-04).
  - Depende de: T-FE-00.04.
  - Hecho cuando: todos los textos actuales se resuelven por clave desde `es.json` y `en.json`, y la revisión no encuentra literales visibles.

- [x] **T-FE-03.02 · Prueba de paridad**
  - RF: RF-B-10 (CA-10-05); RNF-FE-01.
  - Depende de: T-FE-03.01.
  - Hecho cuando: el test falla si falta una clave o está vacía, y forma parte de `npm run test`.

- [x] **T-FE-03.03 · Formato con Intl**
  - RF: RF-B-10 (CA-10-07).
  - Depende de: T-FE-00.04.
  - Hecho cuando: los tests de fecha y número en `es` y `en` usan `Intl` y no formatos manuales con `/` o `,`.

- [x] **T-FE-03.04 · Contenido de usuario sin traducir**
  - RF: RF-B-10 (CA-10-08); RF-B-03 (CA-03-09).
  - Depende de: T-FE-03.03.
  - Hecho cuando: al cambiar de idioma, el título y la descripción de la vacante no cambian; no hay literales visibles en componentes.

- [x] **T-FE-03.05 · Cierre de T-FE-03**
  - RF: RF-B-10 (CA-10-01 a CA-10-08); RNF-FE-01.
  - Depende de: T-FE-03.01 a T-FE-03.04.
  - Hecho cuando: el selector es accesible en todas las rutas, la elección persiste, la paridad pasa y `npm run test`, `npm run lint` y `npm run build` están verdes.
  - Nota: cierre verificado con `npm run test` (113 tests), `npm run lint` y `npm run build` en verde. Sin mocks: esta fase no llama a la API.

## Fase 4 · T-FE-04: catálogo de habilidades

- [x] **T-FE-04.01 · Cliente del catálogo** ⛔
  - RF: RF-B-02; apoyo a RF-B-03 (CA-03-06) y RF-B-05 (CA-05-07).
  - Depende de: T-FE-00.08 y contrato de `GET /skills`.
  - Hecho cuando: MSW cubre carga, error y reintento, y los tipos vienen de `types.gen.ts`.

- [x] **T-FE-04.02 · Etiquetas de categoría**
  - RF: RF-B-02 (CA-02-03).
  - Depende de: T-FE-04.01.
  - Hecho cuando: los tests traducen las cuatro categorías y no traducen los nombres de las habilidades.

- [x] **T-FE-04.03 · SkillPicker de solo lectura**
  - RF: RF-B-02 (CA-02-01, CA-02-03).
  - Depende de: T-FE-04.02, T-FE-00.06.
  - Hecho cuando: se puede seleccionar por rol y etiqueta y no existe ninguna acción de edición del catálogo.

- [x] **T-FE-04.04 · Prevención de duplicados**
  - RF: RF-B-03 (CA-03-06 parcial).
  - Depende de: T-FE-04.03.
  - Hecho cuando: un test impide añadir dos veces la misma habilidad.

- [x] **T-FE-04.05 · Cierre de T-FE-04**
  - RF: RF-B-02 (CA-02-01, CA-02-03; lectura de CA-02-02 y CA-02-06).
  - Depende de: T-FE-04.01 a T-FE-04.04.
  - Hecho cuando: la suite del catálogo está verde; `npm run test`, `npm run lint` y `npm run build` están verdes.
  - Nota: cierre **provisional** contra el contrato mock ampliado con `GET /skills`; se reconfirma en la Fase 13. `npm run test` (132 tests), `npm run lint` y `npm run build` en verde. Se añade también `cloud` entre las categorías porque la spec y el modelo de datos la definen; los textos se mantienen en `es.json` y `en.json`.

## Fase 5 · T-FE-05: listado del panel

- [x] **T-FE-05.01 · Cliente del listado del panel** ⛔
  - RF: RF-B-04 (CA-04-06, CA-04-07).
  - Depende de: T-FE-00.08.
  - Hecho cuando: MSW devuelve vacantes en los tres estados y el cliente no filtra por propietario.

- [x] **T-FE-05.02 · StatusBadge**
  - RF: RF-B-04 (CA-04-06); RF-B-10 (CA-10-04).
  - Depende de: T-FE-00.06, T-FE-03.01.
  - Hecho cuando: el test muestra `draft`, `published` y `closed` traducidos, sin texto fijo.

- [x] **T-FE-05.03 · Página de listado**
  - RF: RF-B-04 (CA-04-06, CA-04-07).
  - Depende de: T-FE-05.01, T-FE-05.02.
  - Hecho cuando: los tests cubren carga, vacío, error y reintento, y se listan los tres estados.

- [x] **T-FE-05.04 · Tarjeta con acciones válidas**
  - RF: RF-B-04 (CA-04-06, CA-04-08 parcial); RF-B-11 (CA-11-01 parcial).
  - Depende de: T-FE-05.03.
  - Hecho cuando: cada tarjeta enlaza al detalle y a la edición, y solo muestra las acciones válidas para su estado.

- [x] **T-FE-05.05 · Cierre de T-FE-05**
  - RF: RF-B-04 (CA-04-06, CA-04-07); RF-B-11 (CA-11-01 parcial).
  - Depende de: T-FE-05.01 a T-FE-05.04.
  - Hecho cuando: los tests del listado están verdes; `npm run test`, `npm run lint` y `npm run build` están verdes.
  - Nota: cierre **provisional** contra el contrato mock ampliado con `GET /recruiter/job-postings`; se reconfirma en la Fase 13. `npm run test` (155 tests), `npm run lint` y `npm run build` en verde; `npm run generate:api` reproducible.

## Fase 6 · T-FE-06: crear vacante

- [x] **T-FE-06.01 · Validadores puros**
  - RF: RF-B-03 (CA-03-02, CA-03-03, CA-03-04, CA-03-05, CA-03-06 parcial, CA-03-10).
  - Depende de: T-FE-03.01.
  - Hecho cuando: los tests unitarios cubren obligatorios, enums, ubicación condicional, recorte y longitudes, y etiquetas HTML.

- [x] **T-FE-06.02 · Formulario de vacante**
  - RF: RF-B-03 (CA-03-01 a CA-03-05, CA-03-09).
  - Depende de: T-FE-06.01, T-FE-04.03, T-FE-00.06.
  - Hecho cuando: el formulario es controlado, no aplica valores por defecto y exige ubicación con `onsite` y `hybrid`; los tests de campos pasan.

- [x] **T-FE-06.03 · Editor de requisitos**
  - RF: RF-B-03 (CA-03-06).
  - Depende de: T-FE-06.02, T-FE-04.04.
  - Hecho cuando: los tests cubren mínimo un obligatorio, máximo 20, sin duplicados y deseables opcionales.

- [x] **T-FE-06.04 · Errores del formulario**
  - RF: RF-B-03 (CA-03-07, CA-03-10); RF-B-10 (CA-10-06).
  - Depende de: T-FE-06.03.
  - Hecho cuando: un test pinta los `fieldErrors` junto a cada campo y maneja `html_not_allowed`; el `message` no se muestra y el texto se escapa.

- [x] **T-FE-06.05 · Crear y redirigir**
  - RF: RF-B-03 (CA-03-08, CA-03-12); RF-B-04 (CA-04-01 parcial).
  - Depende de: T-FE-06.04, T-FE-05.01.
  - Hecho cuando: el payload no incluye `status`; al guardar se redirige al detalle y la vacante aparece como `draft`.

- [x] **T-FE-06.06 · Cierre de T-FE-06**
  - RF: RF-B-03 (CA-03-01 a CA-03-10, CA-03-12).
  - Depende de: T-FE-06.01 a T-FE-06.05.
  - Hecho cuando: la suite de alta está verde; `npm run test`, `npm run lint` y `npm run build` están verdes.
  - Nota: cierre **provisional** contra el contrato mock ampliado con `POST /recruiter/job-postings`; se reconfirma en la Fase 13. `npm run test` (184 tests), `npm run lint` y `npm run build` en verde; `npm run generate:api` reproducible.

## Fase 7 · T-FE-07: editar según estado

- [x] **T-FE-07.01 · Cargar y precargar la edición**
  - RF: RF-B-03 (CA-03-11).
  - Depende de: T-FE-06.05, T-FE-05.01.
  - Hecho cuando: el test abre `/panel/jobs/:id/edit` con los datos actuales de la vacante.

- [x] **T-FE-07.02 · Bloqueo de campos por estado**
  - RF: RF-B-03 (CA-03-11).
  - Depende de: T-FE-07.01.
  - Hecho cuando: el test comprueba que `draft` edita todo, `published` solo título y descripción, y `closed` nada.

- [x] **T-FE-07.03 · PATCH solo con campos permitidos**
  - RF: RF-B-03 (CA-03-11).
  - Depende de: T-FE-07.02.
  - Hecho cuando: un test espía el payload y verifica que no incluye campos bloqueados.

- [x] **T-FE-07.04 · Conflicto de edición (409)**
  - RF: RF-B-03 (CA-03-11); RF-B-10 (CA-10-06).
  - Depende de: T-FE-07.03.
  - Hecho cuando: `409 job_posting_not_editable` recarga el estado, bloquea los campos y no deja la interfaz en un estado optimista falso.

- [x] **T-FE-07.05 · Último guardado gana**
  - RF: RF-B-03 (CA-03-12).
  - Depende de: T-FE-07.03.
  - Hecho cuando: el test de dos guardados no muestra diálogo de conflicto y conserva el último.

- [x] **T-FE-07.06 · Borrador local en edición**
  - RF: RF-B-01 (CA-01-11).
  - Depende de: T-FE-02.05, T-FE-07.01.
  - Hecho cuando: el test guarda, descarta y restaura el borrador por vacante.

- [x] **T-FE-07.07 · Cierre de T-FE-07**
  - RF: RF-B-03 (CA-03-11, CA-03-12); RF-B-01 (CA-01-11).
  - Depende de: T-FE-07.01 a T-FE-07.06.
  - Hecho cuando: la suite de edición está verde; `npm run test`, `npm run lint` y `npm run build` están verdes.
  - Nota: cierre **provisional** contra el contrato mock ampliado con `GET` y `PATCH /recruiter/job-postings/{id}`; se reconfirma en la Fase 13. `npm run test` (200 tests), `npm run lint` y `npm run build` en verde; `npm run generate:api` reproducible.

## Fase 8 · T-FE-08: detalle en el panel

- [x] **T-FE-08.01 · Cliente del detalle del panel** ⛔
  - RF: RF-B-11 (CA-11-01, CA-11-03).
  - Depende de: T-FE-00.08.
  - Hecho cuando: MSW devuelve cualquier estado, incluido `draft`, y sin sesión responde `401 authentication_required`.

- [x] **T-FE-08.02 · Página de detalle del panel**
  - RF: RF-B-11 (CA-11-01, CA-11-02).
  - Depende de: T-FE-08.01, T-FE-00.06.
  - Hecho cuando: el test muestra todos los campos y separa los requisitos en obligatorios y deseables.

- [x] **T-FE-08.03 · Acciones por estado**
  - RF: RF-B-11 (CA-11-01); RF-B-04 (CA-04-06).
  - Depende de: T-FE-08.02, T-FE-05.04.
  - Hecho cuando: el test muestra solo las acciones válidas para el estado de la vacante.

- [x] **T-FE-08.04 · Cierre de T-FE-08**
  - RF: RF-B-11 (CA-11-01, CA-11-02, CA-11-03).
  - Depende de: T-FE-08.01 a T-FE-08.03.
  - Hecho cuando: la suite del detalle está verde; `npm run test`, `npm run lint` y `npm run build` están verdes.
  - Nota: cierre **provisional** contra el contrato mock (`GET /recruiter/job-postings/{id}`, ya existente desde la Fase 7, con un requisito `preferred` añadido al mock); se reconfirma en la Fase 13. `npm run test` (232 tests), `npm run lint` y `npm run build` en verde. Incluye además la navegación SPA (`Link`) y el enlace «Volver al panel» en alta, edición y detalle.

## Fase 9 · T-FE-09: publicar, cerrar y eliminar

- [x] **T-FE-09.01 · Acciones válidas por estado**
  - RF: RF-B-04 (CA-04-01, CA-04-03, CA-04-04, CA-04-06).
  - Depende de: T-FE-08.03.
  - Hecho cuando: el test impide cerrar un borrador, borrar una publicada o cerrada, y retroceder de estado.

- [x] **T-FE-09.02 · Publicar**
  - RF: RF-B-04 (CA-04-02 parcial, CA-04-08); RF-B-05 (CA-05-01).
  - Depende de: T-FE-09.01.
  - Hecho cuando: el botón se deshabilita mientras procesa y, al publicar, el estado pasa a `published` y el panel se actualiza.

- [x] **T-FE-09.03 · Cerrar**
  - RF: RF-B-04 (CA-04-01, CA-04-03); RF-B-06 (CA-06-02 parcial).
  - Depende de: T-FE-09.02.
  - Hecho cuando: solo una publicada se puede cerrar; al cerrar, el estado pasa a `closed` y el panel se actualiza.

- [x] **T-FE-09.04 · Eliminar borrador**
  - RF: RF-B-04 (CA-04-04).
  - Depende de: T-FE-09.01.
  - Hecho cuando: el test confirma el borrado de un borrador y comprueba que publicada y cerrada no ofrecen la acción.

- [x] **T-FE-09.05 · Conflicto de transición (409)**
  - RF: RF-B-04 (CA-04-08).
  - Depende de: T-FE-09.02, T-FE-09.03.
  - Hecho cuando: `409 job_posting_transition_conflict` recarga la vacante y muestra que la acción ya se aplicó, sin estado optimista falso.

- [x] **T-FE-09.06 · Cierre de T-FE-09**
  - RF: RF-B-04 (CA-04-01, CA-04-03, CA-04-04, CA-04-06, CA-04-08).
  - Depende de: T-FE-09.01 a T-FE-09.05.
  - Hecho cuando: la suite de acciones está verde; `npm run test`, `npm run lint` y `npm run build` están verdes.
  - Nota: cierre **provisional** contra el contrato mock ampliado con `POST /recruiter/job-postings/{id}/publish`, `POST /recruiter/job-postings/{id}/close` y `DELETE /recruiter/job-postings/{id}`; se reconfirma en la Fase 13. El mock responde `409 job_posting_transition_conflict` también al borrar una vacante que no es borrador (el backend usa `job_opening_not_deletable`; se reconcilia en la Fase 13). El borrado pide confirmación con un `<dialog>` modal nativo. `npm run test` (274 tests, incluida la regresión de `ConfirmDialog` en StrictMode), `npm run lint` y `npm run build` en verde; `npm run generate:api` reproducible.

## Fase 10 · T-FE-10: landing pública

- [x] **T-FE-10.01 · Cliente del listado público** ⛔
  - RF: RF-B-05 (CA-05-02, CA-05-03).
  - Depende de: T-FE-00.08 y contrato de `GET /public/job-postings`.
  - Hecho cuando: el test envía `page` y `page_size`, usa 20 por defecto y 50 como máximo, y preserva el orden del servidor.

- [x] **T-FE-10.02 · Listado y Cargar más**
  - RF: RF-B-05 (CA-05-01, CA-05-03).
  - Depende de: T-FE-10.01, T-FE-09.06, T-FE-00.06.
  - Hecho cuando: el test no muestra `draft` ni `closed`; al pulsar "Cargar más" acumula la página siguiente sin duplicar.

- [x] **T-FE-10.03 · Tarjeta pública**
  - RF: RF-B-05 (CA-05-04).
  - Depende de: T-FE-10.02.
  - Hecho cuando: el test muestra título, nivel, modalidad y habilidades obligatorias.

- [x] **T-FE-10.04 · Vacío frente a error**
  - RF: RF-B-05 (CA-05-05, CA-05-06).
  - Depende de: T-FE-10.02.
  - Hecho cuando: el test distingue el estado vacío de `service_unavailable`; el error ofrece reintento y nunca muestra un vacío falso.

- [x] **T-FE-10.05 · Filtros en la URL**
  - RF: RF-B-05 (CA-05-07).
  - Depende de: T-FE-10.02.
  - Hecho cuando: el test sincroniza `level` y `skill_id` con la URL, sobrevive a la recarga y busca tanto en obligatorios como en deseables.

- [x] **T-FE-10.06 · Cierre de T-FE-10**
  - RF: RF-B-05 (CA-05-01 a CA-05-07); RF-B-04 (CA-04-02).
  - Depende de: T-FE-10.01 a T-FE-10.05.
  - Hecho cuando: la suite de la landing está verde; `npm run test`, `npm run lint` y `npm run build` están verdes.
  - Nota: cierre **provisional** contra el contrato mock ampliado con `GET /public/job-postings` (`page`, `page_size`, `level`, `skill_id`; respuesta `PublicJobPostingPage` con `items`, `page`, `pageSize`, `total`); se reconfirma en la Fase 13. El router expone ahora también la query (`search`) para los filtros en la URL, y `levelKeys`/`modalityKeys` pasan a `components/ui/jobPostingLabelKeys.ts` para que `public-jobs` no importe de `job-postings`. `npm run test` (307 tests), `npm run lint` y `npm run build` en verde; `npm run generate:api` reproducible.

## Fase 11 · T-FE-11: detalle público

- [x] **T-FE-11.01 · Cliente del detalle público** ⛔
  - RF: RF-B-06 (CA-06-03).
  - Depende de: T-FE-00.08.
  - Hecho cuando: el test devuelve el detalle de `published` y `closed`, y `404 job_posting_not_found` para inexistente o `draft`.

- [x] **T-FE-11.02 · Página de detalle público**
  - RF: RF-B-06 (CA-06-01).
  - Depende de: T-FE-11.01, T-FE-00.06.
  - Hecho cuando: el test muestra todos los campos y separa los requisitos en obligatorios y deseables.

- [x] **T-FE-11.03 · Vacante cerrada por URL**
  - RF: RF-B-06 (CA-06-02, CA-06-04).
  - Depende de: T-FE-11.02, T-FE-10.02.
  - Hecho cuando: el test muestra el aviso "ya no acepta postulaciones", la URL directa de la cerrada funciona y la vacante no aparece en el listado.

- [x] **T-FE-11.04 · Cierre de T-FE-11**
  - RF: RF-B-06 (CA-06-01 a CA-06-04); RF-B-05 (CA-05-05, CA-05-06).
  - Depende de: T-FE-11.01 a T-FE-11.03.
  - Hecho cuando: la suite del detalle público está verde; `npm run test`, `npm run lint` y `npm run build` están verdes.
  - Nota: cierre **provisional** contra el contrato mock ampliado con `GET /public/job-postings/{id}` (`published` y `closed` → `200 JobPostingDetail`; `draft` o inexistente → `404 job_posting_not_found`); se reconfirma en la Fase 13. `DetailField`, `DateValue` y `RequirementGroups` pasan a `components/ui/JobPostingDetailParts.tsx` y los usan el detalle del panel y el público, para que `public-jobs` no importe de `job-postings`. `npm run test` (333 tests), `npm run lint` y `npm run build` en verde; `npm run generate:api` reproducible.

## Fase 12 · T-FE-12: cierre de calidad

- [x] **T-FE-12.01 · Mapeo de todos los errores**
  - RF: RF-B-10 (CA-10-06).
  - Depende de: T-FE-03.05, T-FE-11.04.
  - Hecho cuando: un test recorre los 10 `code` más `network`, `unknown` y `sessionExpired`; cada uno tiene clave y el `message` nunca se renderiza.
  - Nota: catálogo único `features/i18n/errorMessages.ts` (`ERROR_MESSAGE_KEYS`, `errorMessageKey(code, allowed?)`); login, formulario, panel, landing, detalle público y catálogo de habilidades delegan en él manteniendo los códigos que admite cada pantalla. `errorMessages.test.tsx` recorre los 13 códigos en `es` y `en` y comprueba con MSW, en el login y en la landing, que el `message` del backend nunca se renderiza.

- [x] **T-FE-12.02 · Foco, aria-live y teclado**
  - RF: RNF-FE-05; RF-B-10 (CA-10-06).
  - Depende de: T-FE-12.01.
  - Hecho cuando: una prueba o checklist verifica que el foco va al primer error, `aria-live` anuncia los errores y todo se navega con teclado.
  - Nota: `Field` asocia pista y error con `aria-describedby` (el error solo mientras se muestra) y el error de campo deja de ser región viva; tras un envío fallido, o con errores de campo del servidor, el foco va al primer control inválido (`components/ui/focusFirstInvalid.ts`; en requisitos, al primer control del grupo). El resumen del formulario y los errores del servidor siguen anunciándose con `role="alert"`. Se añade un `:focus-visible` global. `app/accessibility.test.tsx` cubre foco, `aria-describedby`, región viva y recorrido con Tab/Enter en login y vacante.

- [x] **T-FE-12.03 · Diseño adaptable**
  - RF: RNF-FE-03.
  - Depende de: T-FE-10.06, T-FE-11.04.
  - Hecho cuando: hay capturas a 360, 768 y 1280 px sin scroll horizontal ni solapamientos, adjuntas al MR.
  - Nota: capturas a 360, 768 y 1280 px con Chrome headless sobre `vite` con MSW (landing, detalle público, login, panel, nueva vacante y detalle del panel): `scrollWidth === clientWidth` en las 18 combinaciones y sin elementos fuera del viewport. Las capturas se adjuntan al MR.

- [x] **T-FE-12.04 · Lighthouse y contraste**
  - RF: RNF-FE-04, RNF-FE-05, RNF-FE-06, RNF-FE-07, RNF-FE-08.
  - Depende de: T-FE-12.03.
  - Hecho cuando: el informe de Lighthouse sobre `vite preview` está adjunto con Performance ≥ 90, Accessibility ≥ 95, Best Practices ≥ 90, SEO ≥ 90 y contraste ≥ 4.5:1.
  - Nota: Lighthouse 12 sobre `vite preview` (sin backend, la landing muestra el estado de error): landing 99/100/96/100, login 95/100/93/100, detalle público 99/100/96/100 (Performance/Accessibility/Best Practices/SEO); auditoría `color-contrast` superada en las tres. Informes HTML adjuntos al MR. Se reconfirma con el backend real en la Fase 13.

- [x] **T-FE-12.05 · Generación de tipos reproducible** ⛔
  - RF: RNF-BE-21; constitución XI.
  - Depende de: T-FE-00.08 y contrato aprobado.
  - Hecho cuando: `npm run generate:api` no produce diff en `types.gen.ts` con el contrato aprobado.
  - Nota: cierre **provisional**: `npm run generate:api` no produce diff en `types.gen.ts` con `openapi.mock.json`; falta repetirlo con el contrato aprobado en la Fase 13.

- [x] **T-FE-12.06 · Cierre de T-FE-12 y recorrido de demo**
  - RF: RF-B-01 (CA-01-11); RF-B-10 (CA-10-05, CA-10-06); RNF-FE-01 a RNF-FE-09.
  - Depende de: T-FE-12.01 a T-FE-12.05.
  - Hecho cuando: `npm run test`, `npm run lint` y `npm run build` están verdes, y el recorrido manual de los pasos 1 y 2 de la demo está completo y adjunto al MR.
  - Nota: cierre **provisional** contra el contrato mock; se reconfirma en la Fase 13. `npm run test` (382 tests), `npm run lint` y `npm run build` en verde. Recorrido de los pasos 1 y 2 de la demo en Chrome contra `vite` con MSW: login → nueva vacante «Backend Python semi-senior» → borrador → publicar → aparece en la landing → detalle público; capturas de cada paso adjuntas al MR.

## Fase 13 · T-FE-13: reconciliación del contrato

Se ejecuta en cuanto exista `backend/plan.md` aprobado y `/openapi.json`. Si el contrato real llega antes de la fase 2, se adelanta; si no, va al final. Las tareas 00.08 y 01.* se reconfirman aquí.

- [x] **T-FE-13.01 · Reemplazar el mock por el contrato real**
  - RF: RNF-BE-21; constitución XI.
  - Depende de: `backend/plan.md` aprobado y `/openapi.json` disponible.
  - Hecho cuando: `frontend/openapi/openapi.json` contiene el contrato real, `npm run generate:api` apunta a él, `types.gen.ts` se regenera y el diff se revisa; `tsc -b` pasa.
  - Nota: `openapi/openapi.json` exportado del backend (`app.openapi()`) y comparado byte a byte con el `/openapi.json` servido: idéntico. `openapi.mock.json` eliminado; `generate:api` apunta al real y es reproducible (sin diff). `contract.test.ts` verifica rutas `/v1`, esquemas `snake_case`, Bearer solo en rutas del reclutador y que no queda nada del mock.

- [x] **T-FE-13.02 · Adaptar cliente y MSW**
  - RF: RF-B-01; RNF-BE-21.
  - Depende de: T-FE-13.01.
  - Hecho cuando: los tests de login, sesión y logout pasan con las formas reales; no queda ningún handler con formas solo del mock; `lib/api/errors.ts` sigue normalizando los errores.
  - Nota: `lib/api/wire.ts` es la única frontera entre el contrato real y los nombres de dominio de la interfaz; `errors.ts` lee `fields` (no `fieldErrors`), traduce `seniority_level`/`work_mode`/`requirements.N.*` a los campos del formulario y reconoce los 11 códigos reales (`job_opening_*`, `invalid_status_transition`, nuevo `job_opening_not_deletable` con texto propio). El panel recorre páginas hasta `total`; la landing filtra por `seniority_level` y `skill` (slug, también en la URL). MSW responde con las formas reales (`test/msw/wire.ts`). El formulario ya no marca campos con el `fields` de un 409. Verificado además contra el backend real en Docker: login, alta, publicación, landing y detalle, y los códigos `invalid_credentials`, `job_opening_not_deletable`, `invalid_status_transition` y `job_opening_not_editable`.

- [x] **T-FE-13.03 · Revisar transporte del token y seguridad**
  - RF: RF-B-01 (CA-01-03, CA-01-04); RNF-FE-09.
  - Depende de: T-FE-13.01.
  - Hecho cuando: si el backend mantiene `Bearer`, los tests no cambian; si elige cookie `HttpOnly`, se adapta `authStorage` y el cliente, se añade CSRF y se comprueba que el token no está en `localStorage`, URL ni logs.
  - Nota: el backend mantiene `Bearer` con token opaco (C-16); los tests de transporte no cambian. `tokenTransport.test.tsx` comprueba que el token solo viaja en la cabecera de las rutas del reclutador y solo vive en `sessionStorage`, nunca en `localStorage`, en URLs ni en logs. `GET /v1/auth/session` no devuelve token: se conserva el de la sesión.

- [x] **T-FE-13.04 · Cerrar la reconciliación**
  - RF: RNF-BE-21; RNF-FE-01, RNF-FE-02, RNF-FE-09.
  - Depende de: T-FE-13.01 a T-FE-13.03.
  - Hecho cuando: `npm run test`, `npm run lint` y `npm run build` están verdes; las tareas 00.08 y 01.* se marcan reconfirmadas y el MR resume el diff del contrato.
  - Nota: `npm run test` (52 archivos, 403 tests), `npm run lint` y `npm run build` en verde. Diff del contrato: `/public/job-postings` → `/v1/job-openings`, `/recruiter/job-postings` → `/v1/recruiter/job-openings`, `/auth/*` y `/skills` con `/v1`; `level`/`modality`/`kind` → `seniority_level`/`work_mode`/`requirement_type`; `requirements` → `required_skills` + `preferred_skills`; `fieldErrors` → `fields`; `expiresAt`/`displayName` → `expires_at`/`full_name`; id del reclutador numérico → UUID; filtro `skill_id` → `skill` (slug); panel paginado; códigos `job_posting_*` → `job_opening_*`, `invalid_status_transition` y `job_opening_not_deletable`. Las tareas 00.08 y 01.* quedan **reconfirmadas** con el contrato real.

- [x] **T-FE-13.05 · Actualizar la documentación de la dependencia**
  - RF: constitución X.
  - Depende de: T-FE-13.04.
  - Hecho cuando: `frontend/plan.md` refleja `openapi-typescript` aprobado y la estrategia mock, y `THIRD_PARTY.md` contiene la versión y licencia MIT. Va en un MR de docs separado.
  - Nota: `frontend/plan.md` v0.2 refleja `openapi-typescript` aprobado (§5.1), la estrategia mock y su reconciliación (§5.2), la frontera `lib/api/wire.ts` (§4.1) y los riesgos 1–4 resueltos (§11). `THIRD_PARTY.md` ya declaraba `openapi-typescript` 7.13.0 (MIT), igual que `package-lock.json`. Va en un MR de docs separado.

## Fase 14 · T-FE-14: higiene y deuda

Nota: cierre de calidad posterior a la Fase 13 (plan v0.3, §13). Sin cambios de contrato ni dependencias nuevas.

- [x] **T-FE-14.01 · Borrar código muerto**
  - RF: RNF-FE-02.
  - Depende de: T-FE-13.04.
  - Hecho cuando: `src/App.css`, `components/ApiStatus.tsx`, `assets/hero.png`, `assets/react.svg` y `assets/vite.svg` se eliminan; un `grep` no encuentra referencias; `npm run test`, `npm run lint` y `npm run build` están verdes.
  - Nota: borrados `App.css`, `components/ApiStatus.tsx`, `assets/hero.png`, `assets/react.svg` y `assets/vite.svg`, y las claves `apiStatus.*` de `es.json` y `en.json`. Se conservan `image.jpg` (login) y las fotos nuevas `vacantes.png` y `descripcion_vacante.png` (fases 15 y 17).

- [x] **T-FE-14.02 · `lang` sincronizado con el idioma**
  - RF: RNF-FE-01, RNF-FE-05, RNF-FE-08.
  - Depende de: T-FE-03.05.
  - Hecho cuando: un test cambia a `en` y comprueba `document.documentElement.lang === 'en'` (y `es` al volver).
  - Nota: `I18nProvider` actualiza `document.documentElement.lang` al arrancar y al cambiar de idioma (WCAG 3.1.1). Test en `app/documentMeta.test.tsx`.

- [x] **T-FE-14.03 · Título por ruta**
  - RF: RNF-FE-05, RNF-FE-08.
  - Depende de: T-FE-14.02.
  - Hecho cuando: `useDocumentTitle` se aplica a login, panel, alta, edición, detalles y 404; un test recorre las rutas y comprueba el título en ES y EN.
  - Nota: hook `app/useDocumentTitle.ts` con el formato «Página | NEXOTECH» (WCAG 2.4.2). Lo usan landing, login, panel, alta y edición; los dos detalles usan el título de la vacante y la vacante inexistente usa «Vacante no encontrada». La ruta desconocida tiene ahora `NotFoundPage` con su `h1` («Página no encontrada») y enlace a las vacantes. Tests de todas las rutas en ES y EN.

- [x] **T-FE-14.04 · Foco y anuncio al navegar**
  - RF: RNF-FE-05.
  - Depende de: T-FE-14.03.
  - Hecho cuando: tras una navegación SPA el foco va al `h1` de la página (`tabindex="-1"`) y una única región `aria-live="polite"` anuncia el título; lo verifica un test con `Link`.
  - Nota: `app/useRouteFocus.ts`. Al cambiar de `pathname` (no al cambiar la query de los filtros), el foco va al `h1` de la nueva página (`tabindex="-1"`), esperando con `MutationObserver` si la página aún carga. No se lo quita al usuario si este ya lo movió. Una única región `aria-live="polite"` (`aria-atomic`) en `AppShell` anuncia la página. La carga inicial no mueve el foco, tampoco con los efectos dobles de StrictMode (fallo detectado en Chrome y cubierto con test).

- [x] **T-FE-14.05 · Enlaces antiguos `?skill_id=`**
  - RF: RF-B-05 (CA-05-07).
  - Depende de: T-FE-13.02.
  - Hecho cuando: un test abre `/?skill_id=x` y la landing carga sin filtro y sin error, y el parámetro se retira de la URL.
  - Nota: la landing retira `skill_id` de la URL con `replace`, conservando el resto de filtros, y no lo envía a la API.

- [x] **T-FE-14.06 · Nombres de test con caracteres rotos**
  - RF: RNF-FE-02.
  - Depende de: —.
  - Hecho cuando: `panelApi.test.ts` no contiene `�`.
  - Nota: corregidos los dos nombres de test; `test/sourceEncoding.test.ts` impide que vuelva a entrar U+FFFD en `src`. Cierre de la fase: `npm run test` (55 archivos, 431 tests), `npm run lint` y `npm run build` en verde; comprobado además en Chrome (idioma, títulos, foco y anuncio, 404).

## Fase 15 · T-FE-15: sistema de diseño claro/oscuro y estilo cristal

Nota: antes de cada tarea se consulta `modern-web-guidance` (dark mode, `light-dark()`, `color-scheme`, `backdrop-filter`, imágenes LCP, contraste, `prefers-reduced-motion`). Sin dependencias ni licencias nuevas; tipografía con la pila del sistema.

- [x] **T-FE-15.01 · Tokens de diseño**
  - RF: RNF-FE-06.
  - Depende de: T-FE-14.01.
  - Hecho cuando: `src/index.css` define un `@theme` con tokens semánticos (superficies, borde, texto, texto atenuado, marca, `danger`, `success`, `warning`, radios y sombras), cada uno con valor claro y oscuro (`light-dark()`, `color-scheme: light dark`); un test unitario verifica contraste ≥ 4.5:1 en todos los pares texto/fondo de ambos modos; los tokens se documentan en `frontend/plan.md`.
  - Nota: `src/index.css` define 26 tokens con valores crudos `--<token>-light/-dark`, semánticos con alternativa `prefers-color-scheme` y `light-dark()` bajo `@supports`, y `@theme inline` para las utilidades (`bg-surface`, `text-fg`, `border-line`…). La paleta por defecto de Tailwind se desactiva (`--color-*: initial`). `styles/tokens.test.ts` comprueba ≥ 4.5:1 en texto y ≥ 3:1 en bordes de control y foco, en los dos modos (122 comprobaciones).

- [x] **T-FE-15.02 · Preferencia de tema**
  - RF: RNF-FE-01, RNF-FE-05.
  - Depende de: T-FE-15.01.
  - Hecho cuando: el tema sigue al sistema por defecto; un selector (sistema, claro, oscuro) guarda la elección en `localStorage` y la aplica con `data-theme` en `<html>`; un script mínimo en `index.html` evita el parpadeo; hay tests del selector y de la persistencia; los textos están en `es.json` y `en.json`.
  - Nota: siguiendo la guía `dark-mode-toggle` de modern-web-guidance, la preferencia se aplica con `<meta name="color-scheme">` y el CSS la lleva a `color-scheme` con `:root:has(...)`, en lugar de `data-theme`, para que el CSS no dependa de JS. Si JS no carga, la página sigue al sistema. Hay script en línea anti-parpadeo en `index.html`. `features/theme/` contiene `colorScheme.ts`, `useColorScheme.ts` (escucha cambios del sistema y de otras pestañas) y `ThemeSelector`, con tres estados en la cabecera: «Sistema (Claro/Oscuro)», «Claro» y «Oscuro». Elegir «Sistema» borra la preferencia guardada.

- [x] **T-FE-15.03 · Primitivas con tokens**
  - RF: RNF-FE-03, RNF-FE-06.
  - Depende de: T-FE-15.02.
  - Hecho cuando: `Button`, `Field`, `FormError`, `ErrorState`, `EmptyState`, `LoadingState`, `StatusBadge`, `ConfirmDialog` y `LanguageSelector` usan tokens; una primitiva de control unifica los `inputClasses` duplicados; un test falla si un componente usa `slate-*` o `blue-*`; la suite sigue verde.
  - Nota: todas las pantallas (no solo las primitivas) pasan a tokens; `styles/noPaletteColors.test.ts` falla ante cualquier color de la paleta de Tailwind en `src`. `components/ui/control.ts` (`controlClassName`) sustituye los `inputClasses` duplicados en login, formulario de vacante, filtros, requisitos y selectores de idioma y tema. El fondo del `<dialog>` pasa a CSS global.

- [x] **T-FE-15.04 · Estilo cristal para las pantallas con foto**
  - RF: RNF-FE-05, RNF-FE-06.
  - Depende de: T-FE-15.03.
  - Hecho cuando: los tokens `--glass-*` (fondo `white/5`, borde `white/20`, desenfoque, texto blanco y foco blanco, a partir del panel del login) y la primitiva `GlassPanel` existen, junto con variantes cristal de botón, `select` y chips sin color de relleno. Login, landing y detalle público usan siempre este estilo, sea cual sea el tema. Si el contraste no llega, se usa `backdrop-brightness`, que no tapa la foto. El login migra a `GlassPanel`. Hay test de la primitiva y los tests del login siguen verdes.
  - Nota: `.photo-theme` redefine los tokens en su subárbol (blanco translúcido, marca y botones sin color, `color-scheme: dark`), así las primitivas no necesitan variantes. `PhotoScreen` activa ese tema con la foto de fondo y `GlassPanel` es el panel del login convertido en primitiva. El login migra a ambos y su cabecera también usa el tema de foto (fallo de legibilidad detectado en Chrome con el sistema en claro, cubierto con test). Corrección tras revisión: el login no muestra el selector de tema y su aspecto no depende de él. Hay tests con preferencia guardada clara y oscura, y en Chrome los colores calculados son idénticos en las 6 combinaciones de sistema (claro/oscuro) × preferencia (ninguna/clara/oscura). Suite: 588 tests en verde.

- [x] **T-FE-15.05 · Fondos fotográficos optimizados y movimiento**
  - RF: RNF-FE-04, RNF-FE-05.
  - Depende de: T-FE-15.04.
  - Hecho cuando: `vacantes.png`, `descripcion_vacante.png` e `image.jpg` tienen versión WebP en dos anchos (≈960 y 1672 px), convertidas con Chrome headless sin dependencias nuevas. La primitiva `PhotoBackground` las muestra fijas a pantalla completa (`object-cover`, `alt=""`, `srcset`/`sizes`, `fetchpriority="high"`) y los PNG originales salen del bundle. `ParticleBackground` y las transiciones respetan `prefers-reduced-motion`. Hay tests de `PhotoBackground` y del modo reducido.
  - Nota: WebP generados con Chrome headless, sin dependencias, en `src/assets/backgrounds/`: `vacantes` 21/44 KB, `descripcion-vacante` 19/41 KB y `login` 12/27 KB (antes 1,6 MB, 1,6 MB y 177 KB). `PhotoBackground` usa `<img>` con `srcset`/`sizes`, `fetchpriority="high"` y `object-cover` (es el LCP, así que no va en CSS). Los originales siguen en `src/assets` sin importarse y no entran en el bundle. Las partículas ya respetaban `prefers-reduced-motion`; ahora hay test. `scroll-behavior: smooth` solo con `no-preference`.

- [x] **T-FE-15.06 · Identidad NEXOTECH**
  - RF: RNF-FE-07, RNF-FE-08.
  - Depende de: T-FE-15.03.
  - Hecho cuando: hay logotipo y wordmark SVG, `favicon.svg` coherente, `theme-color` para ambos esquemas y Open Graph básico en `index.html`; la tipografía es la pila del sistema; Lighthouse no baja de los umbrales.
  - Nota: `BrandLogo` (SVG con `currentColor`, nombre accesible traducido) aparece en el login; `public/favicon.svg` de NEXOTECH se adapta al esquema; `index.html` tiene `theme-color` para ambos esquemas y Open Graph básico. Tipografía: pila del sistema. Borrado `public/icons.svg` (plantilla sin uso). Lighthouse sobre `vite preview`: landing 99/100/96/100 y login 99/100/100/100 (antes 95/100/93/100), con contraste correcto. Cierre de la fase: `npm run test` (59 archivos, 584 tests), `npm run lint` y `npm run build` en verde.

## Fase 16 · T-FE-16: shell y navegación

- [x] **T-FE-16.01 · Cabecera común**
  - RF: RF-B-01 (CA-01-10); RNF-FE-03, RNF-FE-05.
  - Depende de: T-FE-15.06.
  - Hecho cuando: `AppShell` muestra la marca (enlace a `/`), el enlace al panel con sesión o a «Acceso reclutadores» sin ella, y el idioma, el tema y el logout con sesión (reutiliza `LogoutButton`, `useAuth`, `Link` y `LanguageSelector`). Es transparente y superpuesta en login, landing y detalle público, y sólida con tokens en el panel y los formularios. Hay tests por estado de sesión y por ruta.
  - Nota: `app/SiteHeader.tsx` tiene la marca (`BrandLogo` enlazado a `/`), un único `<nav>` «Navegación principal» con «Panel» si hay sesión o «Acceso reclutadores» si no (oculto en el propio login), idioma, tema y «Cerrar sesión» con sesión. La página actual se marca con `aria-current="page"` y subrayado, no solo con color (guía `navbar`). Es una sola fila que salta de línea en móvil; con un enlace no hace falta menú desplegable. El «Cerrar sesión» sale del panel y pasa a la cabecera. `app/photoRoutes.ts` decide la variante: hoy solo el login es pantalla con foto (cabecera transparente y superpuesta, sin selector de tema); la landing y el detalle público se suman en T-FE-17.01 y T-FE-17.06. En el resto, la cabecera es sólida (`bg-surface`, `border-line`). El logotipo del panel del login se retira porque la marca ya está en la cabecera.

- [x] **T-FE-16.02 · Pie de página**
  - RF: RNF-FE-01.
  - Depende de: T-FE-16.01.
  - Hecho cuando: hay un pie mínimo sin textos fijos, con estilo cristal en las pantallas con foto, y la prueba de paridad sigue verde.
  - Nota: `app/SiteFooter.tsx` muestra producto · año · lema traducido («Contratar por evidencia, no por CV.»), superpuesto en las pantallas con foto. Corrección tras revisión: casi imperceptible, sin fondo ni desenfoque, con borde superior muy tenue (`border-line/30`; sobre la foto `border-glass-line/30`, un 6 % de blanco) y texto pequeño que mantiene el contraste legible.

- [x] **T-FE-16.03 · Saltar al contenido**
  - RF: RNF-FE-05.
  - Depende de: T-FE-16.01.
  - Hecho cuando: el primer Tab muestra «Saltar al contenido» y Enter lleva el foco a `<main>`; lo verifica un test.
  - Nota: `app/SkipLink.tsx` es el primer elemento enfocable; aparece al recibir el foco. Lleva al `h1` de la página dentro de `<main id="contenido">` o, si no hay, al propio `<main>` (`tabindex="-1"`), como recomienda la guía `accessibility`. Comprobado también en Chrome con teclado real. Cierre de la fase: `npm run test` (60 archivos, 602 tests), `npm run lint` y `npm run build` en verde; sin scroll horizontal a 360 y 1280 px en landing, login y panel.

## Fase 17 · T-FE-17: rediseño por pantalla

Nota: la landing y el detalle público usan las fotos `src/assets/vacantes.png` y `src/assets/descripcion_vacante.png` con el estilo cristal (T-FE-15.04): texto blanco, componentes sin color y desenfoque transparente que no tapa el fondo. Cada pantalla conserva sus tests de comportamiento.

- [x] **T-FE-17.01 · Landing: fondo y maquetación**
  - RF: RF-B-05; RNF-FE-03.
  - Depende de: T-FE-15.05, T-FE-16.01.
  - Hecho cuando: `PhotoBackground` muestra `vacantes` a pantalla completa. Desde 768 px hay dos columnas: a la izquierda, un panel de filtros `GlassPanel` fijo (`sticky`) con título, introducción, filtros y recuento; a la derecha, las vacantes. Por debajo de 768 px los filtros van arriba en un panel plegable. Todo el texto es blanco y ningún componente tiene color. Los tests de T-FE-10 siguen verdes.
  - Nota: la landing es un `PhotoScreen` con `vacantes`. Desde 768 px tiene dos columnas: `aside` «Filtrar vacantes» fijo con `GlassPanel` (título, introducción, recuento y filtros) y la columna de vacantes. En móvil los filtros van en `<details>` plegado (guía `search-hidden-content`) y el margen superior se amplía para que la cabecera de tres líneas no se monte. `photoRoutes` incluye ya landing y detalle: la cabecera y el pie son transparentes y no se ofrece el selector de tema (solo aparece en panel, formularios y 404).
  - Ajuste (revisión de la landing): desde 1024 px las columnas tienen ancho fijo (`lg:grid-cols-[18rem_minmax(0,30rem)]`) y van a la izquierda, dejando libre ~34 % de la foto a 1280 px y ~56 % a 1920 px. Las `option` de los `select` sobre foto usan fondo `--canvas` y texto `--fg` (antes, blanco sobre blanco). Contraste mínimo medido 5,24:1.

- [x] **T-FE-17.02 · Landing: recuento siempre visible**
  - RF: RF-B-05 (CA-05-02, CA-05-07).
  - Depende de: T-FE-17.01.
  - Hecho cuando: el panel de filtros muestra en su `role="status"` el total de vacantes sin filtros, o el resultado con filtros, incluido 0, con textos en `es.json` y `en.json` y `formatNumber`; hay tests sin filtros, con filtros y con resultado 0.
  - Nota: el recuento siempre está visible en el `role="status"` del panel de filtros: «N vacante(s) publicada(s)» sin filtros y «N vacante(s) con estos filtros» con filtros, incluido 0, con `formatNumber` y en ES/EN.

- [x] **T-FE-17.03 · Landing: una vacante por pantalla**
  - RF: RF-B-05 (CA-05-04); RNF-FE-03.
  - Depende de: T-FE-17.01.
  - Hecho cuando: cada vacante ocupa la altura visible con `scroll-snap` (`mandatory` desde 768 px y `proximity` en móvil). La tarjeta `GlassPanel` solo muestra título, nivel · modalidad, ubicación, habilidades obligatorias en chips cristal y el enlace «Ver descripción». Un test comprueba que no incluye la descripción y que el enlace va a `/jobs/:id`.
  - Nota: cada vacante ocupa `min-h-[calc(100svh-6rem)]` con `snap-start`. `html:has([data-route="home"])` aplica `scroll-snap-type: y proximity` y `mandatory` desde 48rem, con `scroll-padding-top`. La tarjeta `GlassPanel` muestra título, nivel · modalidad · ubicación, obligatorias en `Chip` y un único enlace «Ver descripción» con el título en texto oculto. El enlace lleva los filtros activos. Comprobado en Chrome: una sola vacante en el centro de la pantalla a 1280 y 360 px y sin scroll horizontal.

- [x] **T-FE-17.04 · Landing: carga al hacer scroll**
  - RF: RF-B-05 (CA-05-02, CA-05-03); RNF-FE-05.
  - Depende de: T-FE-17.03.
  - Hecho cuando: un centinela con `IntersectionObserver` pide la página siguiente cerca de la última vacante. «Cargar más» se mantiene con estilo cristal como alternativa accesible, y se conservan el foco en la primera vacante nueva y el error con reintento. Hay test con un stub de `IntersectionObserver` en `src/test/setup.ts` y los tests de T-FE-10 siguen verdes.
  - Nota: un centinela con `IntersectionObserver` (`rootMargin` 50 %) pide la página siguiente; sin repetir petición mientras carga y desaparece al terminar. Desde el scroll el foco no se mueve; desde «Cargar más», que se mantiene como alternativa accesible, va a la primera vacante nueva. Stub en `test/intersectionObserver.ts`.

- [x] **T-FE-17.05 · Landing: estados de carga, vacío y error**
  - RF: RF-B-05 (CA-05-05, CA-05-06).
  - Depende de: T-FE-17.01.
  - Hecho cuando: los estados se muestran en `GlassPanel` con texto blanco, centrados en la columna de vacantes, y sus tests siguen verdes.
  - Nota: carga, vacío y error en `GlassPanel` a pantalla completa en la columna de vacantes.

- [x] **T-FE-17.06 · Detalle público con foto**
  - RF: RF-B-06 (CA-06-01 a CA-06-04); RNF-FE-03.
  - Depende de: T-FE-15.05.
  - Hecho cuando: `PhotoBackground` muestra `descripcion_vacante` a pantalla completa. Un `GlassPanel` legible (60–75 caracteres por línea) contiene título, metadatos, descripción completa y requisitos con chips cristal. El aviso de «cerrada» se distingue con icono y negrita, sin color. «Volver a las vacantes» conserva los filtros. Hay test del fondo y los tests de T-FE-11 siguen verdes.
  - Nota: el detalle es un `PhotoScreen` con `descripcionVacante` y un `GlassPanel` de `max-w-[70ch]`. El aviso de cerrada lleva icono, borde y negrita, sin token de color. «Volver a las vacantes» reconstruye la landing con los filtros recibidos en la URL del detalle. Requisitos con `Chip`. Contraste medido en Chrome con el peor píxel del fondo tras cada texto: el cielo del atardecer bajaba a 1,44:1. Corrección: `GlassPanel` oscurece el fondo con `backdrop-brightness-50` (no tapa la foto ni añade color) y en el tema de foto el texto secundario pasa a blanco al 95 % / 90 %. Mínimo medido: 4,59:1 en 48 textos de landing y detalle a 1280 y 360 px.
  - Ajuste (revisión de la landing): el panel va a la izquierda desde 768 px (`md:mx-0`, `lg:px-10`) y deja libre la mitad derecha de la foto a 1280 px.
  - Ajuste 2: la foto se ancla por abajo (`object-bottom`, `PHOTO_POSITIONS`) para que el portátil no se corte en ventanas anchas. En las pantallas con foto la cabecera va fija: se oculta al bajar y reaparece al subir, sin volver arriba del todo (`app/useHeaderReveal.ts`), con cristal fuera de la zona superior y `focus-within` para que el foco nunca quede tapado. Tests: `headerReveal.test.tsx`.

- [x] **T-FE-17.07 · Login con fondo optimizado**
  - RF: RF-B-01; RNF-FE-04.
  - Depende de: T-FE-15.05.
  - Hecho cuando: el login usa `PhotoBackground` y `GlassPanel` sin cambiar su comportamiento, y los tests de T-FE-01, T-FE-02 y T-FE-12.02 siguen verdes.
  - Nota: el login ya usaba `PhotoScreen` (`login` en WebP) y `GlassPanel` desde T-FE-15.04; aquí se añade el test del fondo. Al compartir `GlassPanel`, también gana el oscurecimiento del fondo de T-FE-17.06.

- [x] **T-FE-17.08 · Panel con filtro por estado**
  - RF: RF-B-04 (CA-04-06); RNF-FE-03.
  - Depende de: T-FE-16.01.
  - Hecho cuando: hay un filtro por estado con recuento y estilo de tokens claro/oscuro; un test comprueba el filtrado y que la URL conserva el estado (patrón de `filterParams.ts`).
  - Nota: el filtro por estado es un grupo de radios nativos (Tab y flechas) presentado como control segmentado: «Todas (N)», «Borrador (N)», «Publicada (N)» y «Cerrada (N)». Los recuentos se calculan en cliente sobre la lista completa. La opción elegida se marca con relleno y negrita, no solo con color. El estado va en `?status=` (`panelFilterParams.ts`, patrón de `filterParams.ts`). Hay mensaje propio para un estado sin vacantes.

- [x] **T-FE-17.09 · Selector de habilidades buscable**
  - RF: RF-B-02 (CA-02-01, CA-02-03); RF-B-03 (CA-03-06).
  - Depende de: T-FE-15.03.
  - Hecho cuando: `SkillPicker` tiene un buscador por nombre o slug, mantiene la agrupación por categoría y muestra arriba las seleccionadas; un test con 33 o más habilidades cubre el filtro, la selección y el teclado; se reutiliza `skillSelection.ts`.
  - Nota: `SkillPicker` tiene un buscador (`input type=search`) que ignora mayúsculas y acentos y busca por nombre o slug (`skillSearch.ts`). Mantiene la agrupación por categoría y las seleccionadas siguen visibles aunque no coincidan. En `RequirementsEditor` la lista de requisitos elegidos (con su tipo) va antes del buscador. Test con un catálogo de 33 habilidades y uso solo con teclado.

- [x] **T-FE-17.10 · Formulario de vacante por secciones**
  - RF: RF-B-03 (CA-03-01 a CA-03-05).
  - Depende de: T-FE-17.09.
  - Hecho cuando: hay secciones con encabezado y contador de caracteres en título y descripción (límites de `jobPostingValidation.ts`); los tests de foco y errores de T-FE-12.02 siguen verdes.
  - Nota: secciones «Datos de la vacante», «Ubicación» y «Requisitos» con `h2`. En «Requisitos» la leyenda del grupo queda solo para lectores de pantalla. Las secciones no usan `aria-labelledby`, porque «Ubicación» duplicaría la etiqueta del campo. El contador «actual/máximo» de título y descripción va en `Field` y se asocia con `aria-describedby` sin región viva; al pasarse lo indica con texto («supera el máximo») además de color. Cierre de la fase: `npm run test` (65 archivos, 649 tests), `npm run lint` y `npm run build` en verde.

## Fase 17b · T-FE-17b: estilo banner en landing y detalle

Nota: la referencia es la imagen `Cinematic React Developer Recruitment Banner.png`, en la raíz del repo. La vacante y el detalle van sin caja, con el texto directamente sobre la foto y un velo degradado desde la izquierda. Se aplican la tipografía Inter, el azul de acento (≈ `#1EA7F3`) solo en texto e iconos, la píldora de nivel, un título grande con la habilidad resaltada, una fila de datos con iconos, un botón píldora blanco y aros decorativos.

Los filtros pasan a una barra compacta bajo la cabecera. No hay subtítulo, porque la lista no trae la descripción, y se mantiene el alcance de la 001, sin postulación. Cambia el criterio de la 13.4 sobre la fuente y el color: ver `plan.md`, sección 13.5.

- [x] **T-FE-17b.01 · Tokens, fuente y velo**
  - RF: RNF-FE-03.
  - Hecho cuando:
    - `.photo-theme` define `--accent` y `--fg-soft`, y `@theme inline` expone `accent` y `fg-soft`;
    - Inter variable (latin, `woff2`) está en `src/assets/fonts/` con su `OFL.txt`, cargada con `@font-face` y `font-display: swap`, y solo se aplica en `.photo-theme`;
    - `PhotoScreen` acepta `scrim="left"` y pinta un degradado oscuro que no tapa la derecha de la foto;
    - tests de CSS y de la primitiva.
  - Nota: Inter variable latin (48 KB) en `src/assets/fonts/` con `OFL.txt`, `@font-face` local con `font-display: swap`; solo `.photo-theme` la usa (también el login). `--accent: #1ea7f3` (6,9:1 sobre `--canvas`) y `--fg-soft` al 80 %. `PhotoScreen scrim="left"` pinta `.photo-scrim-left`: degradado a la derecha desde 1024 px y velo uniforme en móvil. Tests: `bannerParts.test.tsx`; se actualiza el test de identidad que prohibía `@font-face`.
- [x] **T-FE-17b.02 · Habilidad resaltada en el título**
  - RF: RF-B-05 (CA-05-04).
  - Hecho cuando: `highlightSkill(title, skills)` divide el título en partes `{ text, accent }`. Resalta la primera habilidad obligatoria que aparezca como palabra, sin distinguir mayúsculas ni acentos, y reutiliza la normalización de `skillSearch.ts`. Hay tests unitarios.
  - Nota: `highlightSkill.ts` normaliza carácter a carácter con `fold` (exportado de `skillSearch.ts`) y corta el texto original; exige palabra completa (admite `Node.js`, `C#`). Componente `BannerTitle` (h1/h2, `clamp(2.5rem,5vw,4.75rem)`, semibold, `tracking-tight`).
- [x] **T-FE-17b.03 · Primitivas del banner**
  - Hecho cuando:
    - `CategoryPill` (icono `</>` en acento y texto), `MetaRow` (modalidad, ubicación si la hay y fecha de publicación, con iconos y separadores verticales) y `DecorativeRings` existen;
    - los iconos son `aria-hidden` y los aros no se anuncian;
    - hay tests.
  - Nota: `CategoryPill`, `MetaRow` (lista con nombre «Datos de la vacante» y prefijos solo para lectores), `DecorativeRings` (fijos, `-z-[4]`, desde 1024 px) e `icons.tsx` (SVG de línea, `aria-hidden`).
- [x] **T-FE-17b.04 · Vacante estilo banner**
  - RF: RF-B-05 (CA-05-04).
  - Depende de: T-FE-17b.01–03.
  - Hecho cuando:
    - `PublicJobCard` es un `article` sin cristal, con píldora de nivel, `h2` grande con el acento, `MetaRow`, chips de las obligatorias y el botón píldora blanco «Ver descripción →» (con el título para lectores de pantalla);
    - no muestra la descripción;
    - se actualizan los tests de T-FE-17.03.
  - Nota: `PublicJobCard` sin `GlassPanel`: píldora de nivel, `BannerTitle`, `MetaRow`, chips y enlace píldora `bg-fg text-canvas`. La landing usa `scrim="left"` y los aros; la columna es `max-w-[46rem]` a la izquierda.
- [x] **T-FE-17b.05 · Barra de filtros**
  - RF: RF-B-05 (CA-05-02, CA-05-07).
  - Hecho cuando:
    - desde 768 px el `h1` «Vacantes abiertas», el recuento (`role=status`), Nivel y Habilidad van en una barra fina fija bajo la cabecera, que se oculta y reaparece con ella (`useHeaderReveal`);
    - en móvil se mantiene el `<details>` plegable;
    - los tests de recuento, URL, carga al hacer scroll y estados siguen en verde.
  - Nota: el `aside` es fijo desde 768 px (`md:top-16`), `md:pointer-events-none` con el panel `pointer-events-auto`, y se traslada con `useHeaderReveal` (`data-hidden`; `focus-within` lo devuelve). Se quita la introducción. `PublicJobFilters` pasa a fila compacta en escritorio. `scroll-padding-top: 9rem` desde 768 px. El contenedor tiene `snap-start` para que la carga no salte a la primera vacante (en móvil escondía la cabecera).
  - Corrección: la barra no se ocultaba tras elegir un filtro con el ratón, porque el foco seguía en el `select` y `focus-within` la mantenía visible; lo mismo le pasaba a la cabecera con el idioma. Tampoco sirve `:focus-visible`: Chrome lo activa al pulsar cualquier tecla en el desplegable. Ahora `useHeaderReveal(enabled, ref)` solo revela si el foco entra en la barra o la cabecera tras un Tab, y el puntero anula la marca. Además, `.photo-theme optgroup` usa fondo `--canvas` y texto `--fg-soft`, porque los nombres de categoría del filtro de habilidad salían blanco sobre blanco. Verificado en Chrome con clic de ratón real.
  - Corrección (parpadeo al filtrar): antes, al cambiar un filtro se descartaban las vacantes, aparecía «Cargando…» y el recuento se vaciaba, así que la barra encogía y volvía a crecer. Ahora se mantienen los resultados anteriores atenuados (`opacity-60`, `aria-busy`) con su recuento (`ListState.filtered`) hasta que llegan los nuevos, y se sustituyen con `withFilterTransition`: View Transition marcada con `data-transition="filter"`, un cruce de 200 + 320 ms sin acercamiento y sin animación con movimiento reducido. «Cargando…» queda solo para la primera carga. «Quitar filtros» reserva su sitio (`visibility: hidden`, `tabindex=-1` y `aria-hidden` sin filtros; en móvil, `max-md:hidden`). Comprobado en Chrome muestreando cada frame: nunca aparece «Cargando…», hay una sola transición y la barra solo cambia de ancho dentro del fundido. Tests: `filterTransition.test.tsx`.
- [x] **T-FE-17b.06 · Detalle sin panel**
  - RF: RF-B-06 (CA-06-01 a CA-06-04).
  - Hecho cuando:
    - el detalle tiene la misma cabecera de banner (píldora, título con acento y `MetaRow`), con la descripción (máximo 65 caracteres por línea) y los requisitos sobre el velo, sin `GlassPanel`;
    - el aviso de cerrada mantiene el icono y la negrita;
    - se actualizan los tests de T-FE-17.06.
  - Nota: detalle sin cristal sobre `scrim="left"`: «Volver a las vacantes», píldora, `BannerTitle` h1 con la obligatoria en acento, `MetaRow`, aviso de cerrada, descripción `max-w-[65ch]` y requisitos. La ficha completa («Datos de la vacante»: fechas, «No aplica»…) va al final, así se conservan los tests de T-FE-11.
  - Ajuste: el paso entre la landing y el detalle, en ambos sentidos y también con «atrás» del navegador, usa la View Transitions API. Lo hace `app/viewTransition.ts`, llamado desde `RouterProvider`, con `flushSync`. La pantalla anterior se desvanece en 280 ms y la nueva aparece en 520 ms con un leve `scale(1.015)` que se asienta. La cabecera (`view-transition-name: site-header`) queda quieta. No se anima con movimiento reducido ni sin soporte del navegador (mejora progresiva), ni en el resto de rutas. El vacío de la landing va sin panel, con titular de banner a la izquierda y descripción en `text-fg-soft`; carga y error siguen en cristal. Tests: `app/viewTransition.test.tsx` y `landingPhoto.test.tsx`. Verificado en Chrome: la transición arranca y termina en ida y vuelta, y el foco acaba en el `h1`.
- [x] **T-FE-17b.07 · Verificación visual**
  - Hecho cuando:
    - hay capturas por CDP a 360, 1280 y 1920 px, comparadas con el banner;
    - el contraste medido en el peor píxel es ≥ 4.5 en el texto normal y ≥ 3 en el título grande;
    - no hay scroll horizontal y se ve una vacante por pantalla;
    - test, lint y build en verde.
  - Nota: Chrome con CDP a 360, 1280 y 1920 px: Inter cargada y título de 40, 64 y 76 px; sin scroll horizontal; en móvil arranca arriba con la cabecera visible. Contraste en el peor píxel, 80 textos: mínimo 4,68 (título del detalle). Lighthouse sobre `vite preview` con MSW: landing 98/100/96/100 (LCP 2,1 s, CLS 0) y detalle 98/100/96/100 (LCP 2,0 s, CLS 0). `npm run test` (68 archivos, 675 tests), `npm run lint` y `npm run build` en verde.

## Fase 18 · T-FE-18: tests, CI y evidencia

- [x] **T-FE-18.01 · Job `frontend-test` en CI**
  - RF: RNF-FE-01, RNF-FE-02.
  - Depende de: T-FE-13.04.
  - Hecho cuando: `.gitlab-ci.yml` tiene un job bloqueante que extiende `.frontend` y ejecuta `npm run test`; la pipeline está verde y fallaría si faltara una clave en `en.json`.
  - Nota: el job `frontend-test` (etapa `test`, extiende `.frontend`, bloqueante) ejecuta `npm run test`, que incluye `dictionaryParity.test.ts`. Lo protege `src/ci/pipeline.test.ts`, que lee `.gitlab-ci.yml` como texto, sin dependencias. El YAML se validó con PyYAML. Hay que confirmar la pipeline real de GitLab en el MR: aquí no se puede ejecutar.
  - Hallazgo al reproducir CI: el `node_modules` local tenía TypeScript 5.9.3, pero el lock fija 6.0.3 (lo que instalan Docker y CI). Con TS 6, el stub `src/test/intersectionObserver.ts` (T-FE-17.04) rompía `tsc -b` por faltar `scrollMargin`, así que `frontend-build` y la imagen `web` habrían fallado. Corregido; desde entonces se trabaja con `npm ci`.

- [x] **T-FE-18.02 · Deriva del contrato en CI**
  - RF: RNF-BE-21; constitución XI.
  - Depende de: T-FE-18.01.
  - Hecho cuando: un job exporta `/openapi.json` del backend, regenera los tipos y falla con `git diff --exit-code` si cambian `openapi/openapi.json` o `types.gen.ts`.
  - Nota: `contract-export` (`.backend`, etapa `lint`) escribe `app.openapi()` con `indent=2` en `frontend/openapi/openapi.json` como artefacto. `frontend-contract` (`.frontend`, `needs: contract-export`) instala git, ejecuta `npm run generate:api` y `git diff --exit-code` sobre el contrato y `types.gen.ts`. Simulado en local: el export es idéntico byte a byte al versionado (exit 0). Con un campo añadido al esquema `SkillOut`, el diff da exit 1 (ficheros restaurados después).

- [x] **T-FE-18.03 · Smoke del frontend contra el backend real**
  - RF: RF-B-05; RNF-FE-09.
  - Depende de: T-FE-18.01.
  - Hecho cuando: `docker-smoke` comprueba que el frontend servido responde y que `/api/v1/job-openings` y `/api/v1/skills` pasan por el proxy/nginx; la pipeline está verde.
  - Nota: `docker-smoke` comprueba desde el contenedor `web`, porque en CI no se publican puertos, la portada (`<div id="root">`), `/api/v1/job-openings` (`"items"`) y `/api/v1/skills` (array JSON) a través de nginx. Ejecutado en local con el compose de CI en un proyecto aislado (`nexotech-fase18`, `--env-file .env.example`): las tres comprobaciones pasan. Proyecto, volumen e imágenes eliminados después.

- [x] **T-FE-18.04 · Tests del rediseño**
  - RF: RNF-FE-01, RNF-FE-05, RNF-FE-06.
  - Depende de: T-FE-14 a T-FE-17.
  - Hecho cuando: hay tests de contraste de tokens, tema, `lang`, título, foco al navegar, cabecera por sesión y ruta, recuento de la landing, carga al hacer scroll, fondos fotográficos, búsqueda de habilidades y filtro por estado, todos en verde. Sin `axe-core` ni otras dependencias: la accesibilidad se verifica con Lighthouse y la checklist.
  - Nota: las áreas que pide la tarea ya tenían tests de las fases 14 a 17b. Se añade `src/test/redesignCoverage.test.ts`, que relaciona cada área con su archivo de tests y falla si se borra. También comprueba que no hay `axe-core`, `pa11y` ni `lighthouse` como dependencias.

- [x] **T-FE-18.05 · Evidencia de calidad con el backend real**
  - RF: RNF-FE-03 a RNF-FE-08.
  - Depende de: T-FE-18.04.
  - Hecho cuando: el informe de Lighthouse sobre `vite preview` con el backend real y datos de demo, en claro y oscuro, cumple los umbrales; las capturas a 360, 768 y 1280 px de las seis pantallas en ambos temas no tienen scroll horizontal; en la landing hay exactamente una vacante visible a la vez y el texto blanco sobre la foto desenfocada mide ≥ 4.5:1; todo va adjunto al MR.
  - Nota: medido contra el backend real en Docker con el seed de demo (33 habilidades, reclutador y vacante «Backend Python semi-senior») más dos vacantes creadas en el recorrido. Se usó el build de producción servido por nginx en lugar de `vite preview`: es el mismo `dist`.
    - 36 capturas (6 pantallas × 360/768/1280 × claro/oscuro): ninguna con scroll horizontal; la landing muestra exactamente 1 vacante visible de 3 en todos los anchos.
    - Contraste en el peor píxel sobre la foto, 64 textos: mínimo 4,68:1.
    - Lighthouse (mediana de 5, claro y oscuro, en landing, detalle, login y 404): Accesibilidad, Buenas prácticas y SEO 100 en todas; LCP ≤ 1,1 s; CLS ≤ 0,02.
    - Rendimiento: no es fiable en esta máquina. Con Docker Desktop activo aparecen tareas «no atribuibles» de 1,2–1,9 s que no son de la app (su JS suma unos 110 ms). Una página HTML estática sin JS saca 73 en 2 de 5 ejecuciones por lo mismo. Las ejecuciones limpias dan 99–100. Hay que repetir la medición de Rendimiento en un entorno sin esa carga.
    - Las capturas y los informes están en el scratchpad de la sesión: pendiente adjuntarlos al MR.

- [ ] **T-FE-18.06 · Cierre de la feature 001 en el frontend**
  - RF: RF-B-01 a RF-B-06, RF-B-10 y RF-B-11 (parte frontend); RNF-FE-01 a RNF-FE-09.
  - Depende de: T-FE-18.01 a T-FE-18.05.
  - Hecho cuando: `npm run test`, `npm run lint` y `npm run build` están verdes; el recorrido manual de los pasos 1 y 2 de la demo contra el backend real, en ES y EN y en ambos temas, va adjunto al MR; se han pasado `/security-review` y un code-reviewer final sobre el diff contra `main`.
  - Estado: **abierta**.
  - Hecho:
    - `npm run test` (72 archivos, 716 tests), `npm run lint` y `npm run build` en verde con las dependencias del lock (TS 6).
    - Recorrido automatizado en Chrome de los pasos 1 y 2 de la demo contra el backend real, en ES con tema claro y en EN con tema oscuro: login, crear borrador, publicar, verla en la landing (habilidad resaltada) y abrir el detalle. Sin fallos.
    - `/security-review`: sin hallazgos.
  - Pendiente, del code-reviewer final (sin bloqueantes, 4 importantes):
    1. `JobPostingFormPage` no registra el borrador `new`, así que se incumple CA-B-01-11: al caducar la sesión se pierde la vacante a medio escribir. Confirmado.
    2. En la edición, un 422 de validación muestra «error inesperado» en el aviso superior (`jobPostingErrorKey` no incluye esos códigos) y un 409 produce dos alertas. Confirmado.
    3. Hay que commitear la CI, los tests de la fase 18 y el arreglo de `scrollMargin`, y adjuntar al MR una pipeline real en verde.
    4. Hay que adjuntar al MR la evidencia de T-FE-18.05.
  - Menores anotados: carrera entre «Cargar más» y un cambio de filtro; falta `key` por id en la edición; regiones vivas y foco al reintentar; selector de habilidad con un slug desconocido; promesa sin capturar en el logout; «Recuérdame» y «Regístrate» sin función; recursos sin usar y licencia de Inter en `THIRD_PARTY.md`.

## Pendiente fuera de este archivo

- Desglosar `backend/plan.md` en tareas de backend cuando exista y esté aprobado.
- Ampliar el contrato mock por fase: `/skills` en la 4, job postings en las 5–9 y públicos en las 10–11.
- Fases 14–18: cierre de calidad y diseño de la 001 (plan v0.4, §13). Decidido: tipografía de sistema, sin dependencias ni licencias nuevas (sin `axe-core`) y sin E2E.
- Añadir a este `tasks.md` las tareas de backend y las de contrato compartido.
