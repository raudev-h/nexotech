# Plan frontend · 001 Vacantes

Versión 0.5 · 19 de noviembre de 2026 · Raúl y Aniel (0.4: fases 14–18; 0.3: próximos pasos; 0.2: contrato real; 0.1: 14 de noviembre de 2026)
Ruta en el repo: `specs/001-vacantes/frontend/plan.md`

Estado: **en revisión**. No se escribe código hasta que este plan y el `backend/plan.md` estén aprobados (constitución I).

## 1. Alcance de este documento

El plan de la feature 001 se divide en dos archivos:

- `specs/001-vacantes/frontend/plan.md` (este documento): módulos, modelo de datos del cliente, decisiones, estrategia de tests, orden de implementación y cobertura de RF.
- `specs/001-vacantes/backend/plan.md` (pendiente): contrato definitivo, endpoints, modelos Pydantic, persistencia, autenticación, migraciones y tests del servidor.

Juntos equivalen al `plan.md` que pide `docs/AGENTS.md`. El `backend/plan.md` fija el contrato; este documento consume ese contrato y no lo sustituye.

Precedencia aplicada: constitución → `docs/producto.md` y RNF → `specs/001-vacantes/spec.md` → este plan. Si algo del plan contradice la spec, manda la spec y se corrige el plan.

### 1.1. Punto de partida del frontend

- React 19 + Vite 8 + TypeScript 6 + Tailwind CSS 4.
- Vitest, Testing Library, `user-event`, MSW y jsdom ya están declarados.
- Solo existen `App.tsx` y `ApiStatus.tsx`; no hay router, i18n, tipos generados ni cliente HTTP.
- `src/lib/api.ts` ya centraliza la URL base (`VITE_API_URL`, por defecto `/api`).
- `nginx.conf` ya sirve `index.html` para rutas profundas (`try_files`), y `vite.config.ts` ya reenvía `/api` al backend.
- `THIRD_PARTY.md` aún no incluye las dependencias de test del frontend; se actualizará cuando se cierre el plan de dependencias.

### 1.2. Fuera del alcance del frontend en esta feature

- Flujo de postulaciones, F1, F3, F6 y mini-reto.
- Registro público de reclutadores y recuperación de contraseña.
- Edición del catálogo de habilidades.
- Traducción del título, la descripción o cualquier contenido escrito por personas.
- Detección de conflictos de edición concurrente (gana el último guardado).
- Reproducción de la lógica de autorización o de validación del backend como fuente de verdad.
- Cualquier extensión "preparada" para features futuras.

## 2. Módulos

Organización **por feature**, con una carpeta compartida pequeña. Cada módulo tiene una responsabilidad y un dueño claro; las features no se importan entre sí salvo por `lib/` y `components/ui/`.

```text
src/
  app/
    App.tsx
    router.tsx
    routes.ts
    ProtectedRoute.tsx
  components/
    ui/
      Button.tsx
      Dialog.tsx
      Field.tsx
      FormError.tsx
      LoadingState.tsx
      EmptyState.tsx
      ErrorState.tsx
      LanguageSelector.tsx
      StatusBadge.tsx
  features/
    auth/
      AuthProvider.tsx
      authStorage.ts
      LoginPage.tsx
      LoginForm.tsx
      sessionExpiry.ts
      useAuth.ts
    i18n/
      I18nProvider.tsx
      useTranslation.ts
      format.ts
      parity.test.ts
    skills/
      skillApi.ts
      SkillPicker.tsx
      skillCategoryLabels.ts
    job-postings/
      panelApi.ts
      JobPostingListPage.tsx
      JobPostingDetailPage.tsx
      JobPostingFormPage.tsx
      JobPostingForm.tsx
      JobPostingCard.tsx
      RequirementsEditor.tsx
      JobPostingActions.tsx
      jobPostingValidation.ts
      editorDraftStorage.ts
    public-jobs/
      publicApi.ts
      PublicJobListPage.tsx
      PublicJobDetailPage.tsx
      PublicJobCard.tsx
      PublicJobFilters.tsx
  lib/
    api/
      client.ts
      errors.ts
      types.gen.ts
    loadMore.ts
  locales/
    es.json
    en.json
```

| Módulo | Responsabilidad | RF que cubre | Depende de |
|---|---|---|---|
| `app` | Arranque, rutas, layout, guardas de sesión y redirecciones seguras | RF-B-01 (CA-01-03, CA-01-10), RF-B-10 (CA-10-02) | `auth`, `i18n`, `components/ui` |
| `features/auth` | Estado de sesión, login, logout, caducidad, conservación del formulario y redirección de retorno | RF-B-01 completo, RF-B-11 (CA-11-03) | `lib/api`, `i18n`, `editorDraftStorage` |
| `features/i18n` | Idiomas es/en, claves, paridad, formato de fechas y números | RF-B-10 completo | `locales` |
| `features/skills` | Lectura del catálogo, traducción de categorías, selector de habilidades de solo lectura | RF-B-02 (CA-02-01, CA-02-03), apoyo a RF-B-03 y RF-B-05 | `lib/api`, `i18n` |
| `features/job-postings` | Panel: listado, detalle, alta, edición, publicación, cierre, borrado, validación de formulario y borradores locales | RF-B-03, RF-B-04, RF-B-11 | `auth`, `skills`, `i18n`, `lib/api` |
| `features/public-jobs` | Landing, filtros, paginación, detalle público y aviso de cerrada | RF-B-05, RF-B-06 | `skills`, `i18n`, `lib/api` |
| `lib/api` | URL base, cabeceras, token, normalización de errores y tipos generados desde OpenAPI | Transversal (RF-B-01, RF-B-03 a RF-B-06, RF-B-11), RNF-BE-21, RNF-BE-22 | contrato `/openapi.json` |
| `components/ui` | Piezas visuales reutilizables y accesibles, sin lógica de negocio | Transversal, RNF-FE-03 a RNF-FE-06 | Tailwind |
| `locales` | Todos los textos visibles, en español e inglés | RF-B-10 (CA-10-01, CA-10-04) | — |

Regla de importación: `public-jobs` y `job-postings` no se importan entre sí. Lo que comparten (tarjeta, badges, requisitos, estados de carga) vive en `components/ui` o en un helper sin estado. No se crea un `shared/` genérico para evitar abstracciones prematuras.

## 3. Contrato que consume el frontend

El contrato definitivo lo publica el backend en `/openapi.json` y lo fija `backend/plan.md`. Nombres y formas siguientes son la propuesta que el frontend necesita para poder planificar; cualquier cambio se acuerda antes de implementar.

### 3.1. Endpoints

| Método y ruta | Uso | Autenticación | RF |
|---|---|---|---|
| `POST /auth/login` | Validar email y contraseña, crear sesión | Pública | RF-B-01 |
| `POST /auth/logout` | Borrar el token en el servidor | Token | RF-B-01 (CA-01-04) |
| `GET /auth/session` | Recuperar la sesión al recargar la SPA | Token | RF-B-01 (CA-01-03) |
| `GET /skills` | Catálogo cerrado para el selector y los filtros | Pública, solo lectura | RF-B-02 |
| `GET /public/job-postings` | Landing paginada, solo `published`; filtros `level` y `skill_id` | Pública | RF-B-05 |
| `GET /public/job-postings/{id}` | Detalle público de `published` o `closed` | Pública | RF-B-06 |
| `GET /recruiter/job-postings` | Listado del panel con todos los estados | Token | RF-B-04 (CA-04-06, CA-04-07) |
| `POST /recruiter/job-postings` | Crear borrador | Token | RF-B-03 |
| `GET /recruiter/job-postings/{id}` | Detalle en el panel, incluido borrador | Token | RF-B-11 |
| `PATCH /recruiter/job-postings/{id}` | Editar según el estado | Token | RF-B-03 (CA-03-11) |
| `DELETE /recruiter/job-postings/{id}` | Eliminar solo borradores | Token | RF-B-04 (CA-04-04) |
| `POST /recruiter/job-postings/{id}/publish` | Transición `draft` → `published` | Token | RF-B-04 |
| `POST /recruiter/job-postings/{id}/close` | Transición `published` → `closed` | Token | RF-B-04 |

Detalles abiertos que debe cerrar `backend/plan.md`: paginación del listado del panel, código de error al borrar una vacante no borrable, forma exacta de la envoltura de error y transporte del token. El frontend no inventa esos puntos: los consume del contrato final.

### 3.2. Forma del error

El frontend espera un cuerpo con:

- `code`: código estable en inglés (`invalid_credentials`, `too_many_attempts`, `validation_error`, `html_not_allowed`, `job_posting_not_found`, `job_posting_not_editable`, `job_posting_transition_conflict`, `invalid_job_requirements`, `service_unavailable`, `authentication_required`).
- `message`: ayuda para desarrollo; **nunca se muestra**.
- `fieldErrors`: opcional, mapa campo → códigos o mensajes de validación, para pintar errores junto a cada campo.

Si el contrato final usa otra envoltura, solo cambia `lib/api/errors.ts`; las features siguen trabajando con un `ApiFailure` normalizado. Esto evita acoplar pantallas a la forma cruda de FastAPI.

## 4. Modelo de datos del cliente

### 4.1. Tipos generados desde OpenAPI

`src/lib/api/types.gen.ts` se genera con `openapi-typescript` a partir de `frontend/openapi/openapi.json`, copia del `/openapi.json` real del backend (`npm run generate:api`). No se escriben a mano (constitución XI).

Desde la Fase 13 el contrato real usa `snake_case` y los nombres de `backend/plan.md` §6 (`JobOpening*`, `seniority_level`, `work_mode`, `requirement_type`, `required_skills`/`preferred_skills`, `fields`, prefijo `/v1`). `src/lib/api/wire.ts` es la única frontera: traduce el formato real a los nombres de dominio de la tabla siguiente, que son los que usan las pantallas. Los tipos de dominio que el frontend consume son:

| Tipo | Campos usados por el frontend | Origen |
|---|---|---|
| `SessionResponse` | `token`, `expiresAt`, `recruiter` | Login y `GET /auth/session` |
| `Recruiter` | `id`, `email`, `displayName` opcional; nunca contraseña | Sesión |
| `Skill` | `id`, `name`, `category`; `learningResources` queda en el tipo pero no se muestra en esta feature | Catálogo |
| `SkillCategory` | `language`, `framework`, `database`, `tool` | Catálogo |
| `JobPostingSummary` | `id`, `title`, `level`, `modality`, `status`, `requiredSkills`, `publishedAt` | Listados |
| `JobPostingDetail` | `id`, `title`, `description`, `level`, `modality`, `location`, `status`, `requirements`, `createdAt`, `updatedAt`, `publishedAt`, `closedAt` | Detalles público y de panel |
| `JobRequirement` | `skill.id`, `skill.name`, `kind` (`required` / `preferred`) | Detalle y formulario |
| `Page<T>` | `items`, `page`, `pageSize`, `total` | Listado público |
| `JobPostingCreateRequest` | `title`, `description`, `level`, `modality`, `location`, `requirements`; sin `status` | Alta |
| `JobPostingUpdateRequest` | Los mismos campos, limitados por estado; sin `status` | Edición |

Ningún texto de usuario se traduce: `title` y `description` se renderizan tal cual, con saltos de línea, y React escapa el contenido.

### 4.2. Modelos locales (no generados)

| Modelo | Forma conceptual | Dónde vive | Por qué |
|---|---|---|---|
| `AuthState` | `checking` / `anonymous` / `authenticated` | `AuthProvider` | Distinguir "aún comprobando" de "sin sesión" evita redirecciones prematuras al login |
| `Session` | token, `expiresAt`, reclutador | `authStorage` | Persistencia de sesión entre recargas de la pestaña |
| `LoginFormState` | email, password, submitting | `LoginForm` | Formulario controlado y testeable |
| `JobPostingFormState` | título, descripción, nivel, modalidad, ubicación, requisitos | `JobPostingForm` | No incluye estado: el estado lo decide el servidor |
| `JobRequirementDraft` | `skillId`, `kind` | `RequirementsEditor` | Permite editar requisitos antes de guardar |
| `EditorDraft` | formulario, `jobPostingId` o `new`, `returnTo`, `savedAt` | `sessionStorage` | Conservar el formulario si caduca la sesión |
| `PublicJobFilters` | `level?`, `skillId?` | URL y estado de la landing | Filtros compartibles y reiniciables |
| `ApiFailure` | `code` o `network`, `status`, `fieldErrors` | `lib/api/errors.ts` | Un único contrato interno para pintar errores |
| `Locale` | `es` / `en` | `I18nProvider` | Idioma activo |

### 4.3. Persistencia en el navegador

| Clave | Almacén | Contenido | Ciclo de vida |
|---|---|---|---|
| `nexotech.locale` | `localStorage` | `es` o `en` | Persiste entre visitas; por defecto `es` |
| `nexotech.session` | `sessionStorage` | token, caducidad y datos mínimos del reclutador | Se borra al cerrar sesión, al recibir `401` o al caducar |
| `nexotech.editorDraft` | `sessionStorage` | formulario en curso y ruta de retorno; nunca contraseñas ni token | Se borra al guardar, al descartar o tras restaurarlo con un login correcto |
| `returnTo` | estado del router o query de `/login` | ruta interna solicitada | Se valida antes de usarla y se descarta si no es interna |

No se guarda ningún secreto en `localStorage`. El token de sesión nunca se escribe en la URL, en logs ni en el borrador del formulario.

### 4.4. Validación en el cliente

El cliente replica las reglas de la spec para dar respuesta inmediata, pero **la API es la autoridad**. Si el `422` contradice la validación local, gana el `422` y se pintan sus `fieldErrors`.

| Regla | Referencia |
|---|---|
| Email con formato RFC 5322 simplificado y normalizado a minúsculas | CA-B-01-08 |
| Contraseña de 8 a 128 caracteres | CA-B-01-08 |
| Título recortado de 3 a 120 caracteres; solo espacios cuenta como vacío | CA-B-03-05 |
| Descripción recortada de 20 a 5000 caracteres; se permiten saltos de línea | CA-B-03-05, CA-B-03-10 |
| Nivel `junior` / `mid` / `senior`; modalidad `remote` / `onsite` / `hybrid` | CA-B-03-03 |
| Ubicación obligatoria con `onsite` o `hybrid`; opcional con `remote` | CA-B-03-04 |
| Al menos un requisito `required`; máximo 20; sin habilidades repetidas | CA-B-03-06 |
| Etiquetas HTML rechazadas en título y descripción | CA-B-03-10 |
| No se envían valores por defecto para campos obligatorios | CA-B-03-02 |

## 5. Decisiones y alternativas descartadas

| ID | Decisión | Motivo | Alternativa descartada y por qué |
|---|---|---|---|
| D-FE-01 | Organización por feature con `components/ui` y `lib/` compartidos | Cada RF tiene un dueño visible y los cambios quedan contenidos; facilita revisar una tarea cada vez | Organización por capas (`pages/`, `hooks/`, `services/`) descartada: dispersa cada feature y mezcla responsabilidades |
| D-FE-02 | Router propio mínimo sobre History API, con rutas declarativas y guardas | La feature necesita 7 rutas; el router cabe en poco código, se prueba sin navegador real y no añade una dependencia que bloquee la primera tarea | `react-router-dom` descartado por ahora: es maduro, pero añade dependencia y aprobación (constitución X) para un caso pequeño; si la navegación crece, se propone su sustitución en un MR aparte |
| D-FE-03 | i18n propio: JSON por idioma, claves tipadas, contexto y prueba de paridad | Dos idiomas, textos estáticos y una prueba de paridad obligatoria; no hace falta un motor de traducción | `i18next` / `react-i18next` descartado: más dependencias, configuración y superficie de error para un requisito que se cubre con poco código propio |
| D-FE-04 | Tipos generados con `openapi-typescript` (dependencia de desarrollo, MIT) | La constitución XI prohíbe escribir los tipos a mano; la generación detecta cambios de contrato en el build | `openapi-fetch` descartado: resuelve también el cliente, pero añade una dependencia de ejecución que no se necesita; tipos manuales descartados por incumplir la constitución |
| D-FE-05 | Cliente HTTP propio sobre `fetch`, centralizado en `lib/api` | Ya existe una URL base; `fetch` cubre timeout, cabeceras, `401`, `429` y errores normalizados sin dependencias | `axios` descartado: dependencia de ejecución, bundle mayor y ninguna ventaja para este contrato |
| D-FE-06 | Estado de servidor con hooks y contexto de React; estado local por pantalla | El volumen de datos es pequeño y no hay caché compartida entre pantallas; menos piezas que mantener | TanStack Query descartado: resuelve caché e invalidación que esta feature no necesita; Redux/Zustand descartados: estado global innecesario |
| D-FE-07 | Formularios controlados con validadores puros y componentes propios | Se pueden probar las reglas sin renderizar y se mapean directamente los `fieldErrors` del `422` | `react-hook-form` + `zod` descartado: dos dependencias y duplicación de reglas que el backend ya valida; validación nativa del navegador descartada: no cubre reglas cruzadas ni errores del servidor |
| D-FE-08 | Tailwind y primitivas propias (`Button`, `Field`, `Dialog`…) | Tailwind ya está aprobado y el diseño es acotado; las primitivas permiten cuidar foco, etiquetas y contraste | Biblioteca de componentes (MUI, shadcn/ui) descartada: dependencia, tema y estilos ajenos para pocas piezas |
| D-FE-09 | Token de sesión en `sessionStorage` y cabecera `Authorization: Bearer` | Sobrevive a la recarga de la pestaña, se borra al cerrar la pestaña o la sesión y no queda en la URL; encaja con una API sin cookies | `localStorage` descartado: persiste más de lo necesario y amplía la ventana de exposición; cookie `HttpOnly` descartada: exigiría definir CSRF y transporte en el backend, que aún no está en el contrato |
| D-FE-10 | Errores por `code`, con `message` solo para desarrollo | Cumple RF-B-10 (CA-10-06) y RNF-BE-22; permite traducir y mantener estables los tests | Mostrar `message` descartado: rompe la constitución IX y filtra textos internos; usar el `detail` por defecto de FastAPI descartado: no es estable ni traducible |
| D-FE-11 | Paginación pública con botón "Cargar más" y acumulación de páginas | Es la opción más simple y accesible para móvil; la spec la permite expresamente | Paginación numerada descartada: más estado y controles para un listado corto; scroll infinito descartado: peor accesibilidad, SEO y testabilidad |
| D-FE-12 | Filtros de la landing en la URL (`level`, `skill_id`) | Permite compartir y recargar la búsqueda sin perder el filtro; facilita las pruebas | Filtros solo en memoria descartados: se pierden al recargar o volver atrás |
| D-FE-13 | Borrador del formulario en `sessionStorage`, con clave por vacante | Cumple CA-B-01-11 sin conservar datos para siempre ni mezclar ediciones de vacantes distintas | `localStorage` descartado: sobrevive a la sesión del navegador; memoria descartada: se pierde al redirigir al login |
| D-FE-14 | Español por defecto; solo se usa el idioma guardado si existe | Cumple CA-B-10-01 al arrancar en español | Detección por `navigator.language` descartada: podría arrancar en inglés y contradecir la spec |
| D-FE-15 | SPA cliente, sin SSR | Es el stack fijado y el despliegue ya existe; el SEO se cubre con metadatos, `robots.txt` y contenido renderizado rápido | Migrar a Next.js/SSR descartado: cambia el stack y el despliegue por un requisito que la línea base ya aprueba |
| D-FE-16 | Caducidad de sesión: aviso, redirección al login y restauración del borrador | Cumple CA-B-01-11 y evita pérdida de trabajo | Renovación silenciosa del token descartada: la spec fija caducidad máxima de 8 h y no define endpoint de refresco; ampliaría el alcance |
| D-FE-17 | Tests con Vitest + Testing Library + MSW, sin E2E automatizado | Las herramientas ya están instaladas; MSW prueba la integración con el contrato sin red real | Playwright/Cypress descartado: dependencia nueva, navegador y tiempo de CI para un MVP; el recorrido crítico se cubre con integración y una lista manual de demo |

### 5.1. Solicitud de dependencia

La única dependencia nueva que el plan necesita es `openapi-typescript` como dependencia de desarrollo:

- **Problema:** generar tipos TypeScript desde `/openapi.json` sin escribirlos a mano.
- **Por qué no basta lo instalado:** TypeScript no genera tipos desde OpenAPI; hacerlo a mano incumple la constitución XI y se desincroniza.
- **Alternativas descartadas:** `openapi-fetch` (añade cliente de ejecución innecesario) y tipos manuales (prohibidos por la constitución).
- **Licencia:** MIT.
- **Estado:** **aprobada**. Fijada en `package-lock.json` (7.13.0), con el script `generate:api` y declarada en `THIRD_PARTY.md` (MIT).

### 5.2. Estrategia mock y reconciliación

- Fases 0–12: el frontend se construyó contra un contrato mock (`openapi.mock.json`) servido por MSW, para no bloquearse con el backend.
- Fase 13: el mock se sustituye por el contrato real (`openapi/openapi.json`, idéntico al `/openapi.json` servido). MSW sigue en tests y en desarrollo (`VITE_ENABLE_MOCKS=true`), pero responde con las formas reales; ningún handler conserva formas solo del mock.
- El token sigue en `Authorization: Bearer` (token opaco, C-16 del backend) y en `sessionStorage`; no hace falta cookie ni CSRF.

## 6. Rutas y control de acceso

| Ruta | Pantalla | Acceso | RF |
|---|---|---|---|
| `/` | Landing pública | Pública | RF-B-05 |
| `/jobs/:id` | Detalle público; incluye cerradas por URL | Pública | RF-B-06 |
| `/login` | Inicio de sesión | Pública; si ya hay sesión, redirige al panel o a `returnTo` | RF-B-01 |
| `/panel` | Listado de vacantes del equipo | Token | RF-B-04 |
| `/panel/jobs/new` | Alta de vacante | Token | RF-B-03 |
| `/panel/jobs/:id` | Detalle de cualquier vacante, incluido borrador | Token | RF-B-11 |
| `/panel/jobs/:id/edit` | Edición condicionada por estado | Token | RF-B-03 |
| `*` | No encontrada | Pública | — |

Reglas:

- `ProtectedRoute` espera a que `AuthState` salga de `checking`; si es `anonymous`, redirige a `/login?returnTo=<ruta interna>`.
- `returnTo` solo se acepta si empieza por `/panel` y es una ruta relativa del mismo origen. Cualquier URL externa o valor raro se ignora y se va a `/panel`. Esto evita un open redirect.
- Un `401` de cualquier llamada autenticada limpia la sesión, muestra el aviso de caducidad si había un formulario en curso, guarda el borrador y redirige al login.
- Tras el login correcto, se restaura `returnTo` y, si existe un borrador de esa pantalla, se ofrece recuperarlo antes de seguir editando.

## 7. Idioma y errores

### 7.1. Claves y paridad

Los archivos `locales/es.json` y `locales/en.json` se organizan por espacios de nombres: `common`, `auth`, `jobPosting`, `publicJobs`, `skills`, `errors`, `validation`. No se usan textos visibles en componentes.

La prueba de paridad recorre ambos objetos, compara el conjunto completo de claves y falla si una existe en un idioma y no en el otro (CA-B-10-05 y RNF-FE-01). También comprueba que no haya claves vacías.

Las categorías del catálogo se traducen con claves (`skills.category.language`, etc.). Los nombres de habilidades, los títulos y las descripciones se muestran sin pasar por traducción (CA-B-02-03, CA-B-03-09, CA-B-10-08).

### 7.2. Errores de la API

| `code` | Clave de traducción | Comportamiento en la interfaz | RF |
|---|---|---|---|
| `invalid_credentials` | `errors.invalidCredentials` | Mensaje genérico de credenciales; no se marca ningún campo | RF-B-01 (CA-01-02) |
| `too_many_attempts` | `errors.tooManyAttempts` | Aviso de espera de 15 minutos; se deshabilita el envío | RF-B-01 (CA-01-07) |
| `authentication_required` | `errors.authenticationRequired` | Limpia la sesión y redirige al login | RF-B-01 (CA-01-03) |
| `validation_error` | `errors.validation` | Errores junto a cada campo con `fieldErrors` | RF-B-03 (CA-03-07) |
| `html_not_allowed` | `errors.htmlNotAllowed` | Error en título o descripción; el texto se sigue mostrando escapado | RF-B-03 (CA-03-10) |
| `invalid_job_requirements` | `errors.invalidRequirements` | Error en la zona de requisitos | RF-B-03 (CA-03-06) |
| `job_posting_not_found` | `errors.jobPostingNotFound` | Estado de no encontrada; nunca un estado vacío | RF-B-06 (CA-06-03) |
| `job_posting_not_editable` | `errors.jobPostingNotEditable` | Recarga el estado y bloquea los campos | RF-B-03 (CA-03-11) |
| `job_posting_transition_conflict` | `errors.transitionConflict` | Recarga la vacante y muestra que la acción ya se aplicó | RF-B-04 (CA-04-08) |
| `service_unavailable` | `errors.serviceUnavailable` | Error con reintento; nunca estado vacío | RF-B-05 (CA-05-06) |

Errores locales no emitidos por la API: `network` (fallo de red), `unknown` (respuesta no esperada) y `sessionExpired` (aviso de caducidad). También viven en `locales` y nunca muestran el `message` del servidor.

### 7.3. Fechas y números

Se usa `Intl.DateTimeFormat` e `Intl.NumberFormat` con el locale activo (`es` o `en`) para fechas de publicación, contadores de resultados y cualquier número visible (CA-B-10-07). No se usan formatos manuales con `/` o `,`.

## 8. Estrategia de tests

### 8.1. Capas

| Capa | Herramientas | Qué cubre |
|---|---|---|
| Unidad pura | Vitest | Validadores, normalización de errores, paridad de claves, formateadores `Intl`, router y guardas, almacenamiento de borradores |
| Componente e integración | Vitest + Testing Library + `user-event` + MSW | Pantallas, formularios, estados de carga/vacío/error, transiciones, redirecciones, sesión y permisos |
| Contrato y tipos | `tsc -b`, `openapi-typescript`, MSW tipado | Que los handlers y las pantallas usen los tipos generados y que un cambio de contrato rompa el build |
| Calidad estática | `npm run lint`, `npm run build` | RNF-FE-02 y convenciones |
| Manual y visual | DevTools, Lighthouse sobre `vite preview` | RNF-FE-03 a RNF-FE-08 |

No se hace ninguna llamada de red real en tests. MSW simula el backend con datos sintéticos y respuestas de error por código. Los fixtures viven junto a cada feature y usan habilidades y vacantes de la demo.

### 8.2. Reglas

- Cada criterio de aceptación con parte frontend tiene al menos un test (constitución VII y RNF-FE-01).
- Se consulta por rol, etiqueta y texto visible; `getByTestId` es el último recurso.
- Los tests de formularios comprueban el mensaje traducido y que el `message` del servidor no aparece.
- Los tests de la landing comprueban que una vacante cerrada no aparece en el listado pero su URL de detalle sí funciona.
- Los tests de edición comprueban los campos bloqueados por estado y que no se envía un `PATCH` con campos prohibidos.
- Los tests de transición comprueban que el botón se deshabilita y que un `409` no deja la interfaz en un estado optimista falso.
- Los tests de sesión comprueban que el token no se guarda en `localStorage`, no se muestra y no viaja en la URL.
- La prueba de paridad de claves forma parte de `npm run test` y hace fallar el pipeline.

### 8.3. Pruebas previstas por tarea

| Tarea | Tests principales |
|---|---|
| T-FE-01 Login | Login correcto redirige a `returnTo` o `/panel`; credenciales inválidas muestran solo `invalid_credentials`; email/contraseña inválidos se marcan en el campo; `429` muestra espera; no existe enlace de registro; el texto no aparece fuera de i18n |
| T-FE-02 Sesión y logout | Guarda redirige sin sesión; `401` limpia sesión; logout llama al servidor, borra el almacén y redirige; caducidad avisa y conserva el borrador; `returnTo` externo se rechaza |
| T-FE-03 i18n | Paridad de claves; arranque en español; cambio a inglés persiste; selector accesible en todas las pantallas; fechas/números con `Intl`; título y descripción no cambian de idioma |
| T-FE-04 Catálogo | Carga, error y reintento; categorías traducidas; nombres de habilidades sin traducir; selector sin acciones de edición; no permite duplicar una habilidad |
| T-FE-05 Listado del panel | Muestra todos los estados y sus acciones válidas; vacío, error y reintento; no filtra por propietario; cada tarjeta enlaza al detalle |
| T-FE-06 Alta de vacante | Obligatorios sin valores por defecto; longitudes y recorte; ubicación condicional; requisitos mínimo/máximo/duplicados; errores de `422` por campo; creación muestra `draft` |
| T-FE-07 Edición | Borrador edita todo; publicada solo título y descripción; cerrada no edita; `409 job_posting_not_editable` recarga; último guardado gana sin aviso de conflicto |
| T-FE-08 Detalle del panel | Muestra cualquier estado, todos los campos y requisitos separados; `401` redirige al login |
| T-FE-09 Publicar, cerrar y eliminar | Solo acciones válidas por estado; botón deshabilitado mientras procesa; `409` recarga; borrar solo borradores y con confirmación; publicar/cerrar actualizan estado |
| T-FE-10 Landing | Solo publicadas; orden preservado; tarjeta con título, nivel, modalidad y obligatorias; "Cargar más"; vacío distinto de error; `503` con reintento; filtros por nivel y habilidad, incluidos deseables |
| T-FE-11 Detalle público | Todos los campos y requisitos separados; aviso de cerrada; `404` para inexistente o borrador; URL directa de cerrada funciona |
| T-FE-12 Cierre de calidad | Mapeo de todos los códigos; foco y `aria-live` en errores; navegación por teclado; contraste; 360/768/1280 sin scroll horizontal; Lighthouse y build |

### 8.4. Puertas de calidad

- `npm run lint` y `npm run build` sin errores ni avisos (RNF-FE-02).
- `npm run test` con toda la suite en verde (RNF-FE-01 y criterios de la spec).
- Generación de tipos reproducible: `generate:api` y comprobación de que `types.gen.ts` no cambia sin un cambio de contrato (RNF-BE-21). Requiere la dependencia de la sección 5.1.
- Revisión manual de que no hay secretos en `VITE_*` y de que ninguna llamada sensible se hace desde el navegador (RNF-FE-09).

### 8.5. Comprobaciones manuales de RNF

| RNF | Comprobación |
|---|---|
| RNF-FE-03 | DevTools a 360, 768 y 1280 px: sin scroll horizontal ni solapamientos |
| RNF-FE-04 | Lighthouse Performance ≥ 90 sobre `vite preview` |
| RNF-FE-05 | Lighthouse Accessibility ≥ 95 |
| RNF-FE-06 | Contraste ≥ 4.5:1 en texto normal y ≥ 3:1 en grande |
| RNF-FE-07 | Lighthouse Best Practices ≥ 90 |
| RNF-FE-08 | Lighthouse SEO ≥ 90; `robots.txt` y metadatos correctos |

No se automatizan con Playwright ni con un auditor nuevo para no añadir dependencias; el resultado de Lighthouse se adjunta en el MR de la tarea de cierre.

## 9. Orden de implementación

El orden respeta la dependencia real: sin login no hay panel; sin panel no hay vacantes; sin catálogo no hay requisitos. Cada tarea se marca en `tasks.md` cuando se cree, y no se empieza la siguiente hasta que sus tests pasen.

### T-FE-01 · Creación del login (primera tarea)

**Objetivo:** dejar la puerta de entrada funcionando y la base mínima que usarán las demás tareas.

**Incluye:**

- Arranque de la app con providers mínimos: i18n básico para login, cliente HTTP, estado de autenticación y router mínimo con `/login` y un `/panel` protegido de marcador.
- Formulario de login con email y contraseña, validación local, estado de envío, error genérico de credenciales, `429` y error de red.
- Almacenamiento de sesión y redirección a `returnTo` o al panel.
- Sin enlace ni pantalla de registro.
- Estructura de claves `auth.*`, `validation.*` y `errors.*` en ambos idiomas para todo lo visible en esta tarea.
- MSW con el contrato de login acordado para probar sin backend.

**RF y criterios:** RF-B-01 (CA-01-01, CA-01-02, CA-01-03 parcial, CA-01-05, CA-01-07, CA-01-08, CA-01-10); RF-B-10 (CA-10-01, CA-10-04, CA-10-06 parcial); RNF-FE-01, RNF-FE-02, RNF-FE-09.

**Criterio de terminado:** los tests de login pasan; `lint` y `build` en verde; ningún texto visible fuera de `locales`; no se guarda la contraseña; el token no aparece en la URL ni en logs.

**Dependencia:** `backend/plan.md` debe confirmar el contrato de login (ruta, cuerpo, respuesta, transporte del token y forma del error). Si no está confirmado, la tarea puede avanzar contra MSW, pero no se cierra.

### T-FE-02 · Sesión persistente, guardas, logout y caducidad

**Objetivo:** que la sesión se comporte como manda RF-B-01 fuera del formulario de login.

**Incluye:** recuperación de sesión al recargar, guardas de rutas, logout con borrado en servidor, redirección segura, aviso de caducidad, conservación del borrador del formulario y restauración tras un login correcto.

**RF y criterios:** RF-B-01 (CA-01-03, CA-01-04, CA-01-10, CA-01-11); RF-B-11 (CA-11-03); RNF-FE-09.

**Dependencia:** T-FE-01.

### T-FE-03 · Interfaz bilingüe completa

**Objetivo:** cerrar la base de RF-B-10 que usan todas las pantallas.

**Incluye:** selector de idioma global, persistencia, `Intl`, prueba de paridad completa, revisión de que no hay textos fijos y que el contenido de usuario no se traduce.

**RF y criterios:** RF-B-10 (todos); RNF-FE-01.

**Dependencia:** T-FE-01.

### T-FE-04 · Catálogo de habilidades de solo lectura

**Objetivo:** ofrecer el catálogo que usan el formulario de vacante y los filtros.

**Incluye:** carga desde la API, estados de carga/error/reintento, selector accesible, categorías traducidas, nombres sin traducir y prohibición de duplicados.

**RF y criterios:** RF-B-02 (CA-02-01, CA-02-02 leído, CA-02-03, CA-02-06 leído); apoyo a RF-B-03 (CA-03-06) y RF-B-05 (CA-05-07).

**Dependencia:** T-FE-03 y contrato de `GET /skills`.

### T-FE-05 · Panel: listado de vacantes

**Objetivo:** que la reclutadora vea todas las vacantes del equipo y su estado.

**Incluye:** listado, estados vacío/error/reintento, acciones válidas por estado y enlaces a detalle, alta y edición.

**RF y criterios:** RF-B-04 (CA-04-06, CA-04-07); RF-B-11 (CA-11-01 parcial).

**Dependencia:** T-FE-02, T-FE-04.

### T-FE-06 · Panel: crear vacante

**Objetivo:** implementar el paso 1 de la demo en su forma de borrador.

**Incluye:** formulario completo, validación local espejo, requisitos, ubicación condicional, errores por campo, guardado y redirección al detalle; no se envía estado.

**RF y criterios:** RF-B-03 (CA-03-01 a CA-03-10, CA-03-12); RF-B-04 (CA-04-01 parcial).

**Dependencia:** T-FE-04, T-FE-05.

### T-FE-07 · Panel: editar vacante según estado

**Objetivo:** aplicar las reglas de edición sin permitir envíos prohibidos.

**Incluye:** bloqueo de campos y requisitos por estado, mensajes de `409`, manejo de "gana el último guardado", conservación del borrador local y descarte controlado.

**RF y criterios:** RF-B-03 (CA-03-11, CA-03-12); RF-B-01 (CA-01-11 si la caducidad ocurre editando).

**Dependencia:** T-FE-06.

### T-FE-08 · Panel: detalle de vacante

**Objetivo:** ver cualquier vacante, incluido un borrador, antes de actuar.

**Incluye:** todos los campos, requisitos separados, acciones según estado, estados de carga/error y `401`.

**RF y criterios:** RF-B-11 (todos); RF-B-04 (CA-04-06).

**Dependencia:** T-FE-05.

### T-FE-09 · Panel: publicar, cerrar y eliminar

**Objetivo:** completar el ciclo de vida de la vacante desde la interfaz.

**Incluye:** solo acciones válidas, confirmación de borrado, botones deshabilitados mientras se procesa, refresco tras `409` y actualización del listado/detalle.

**RF y criterios:** RF-B-04 (CA-04-01, CA-04-03, CA-04-04, CA-04-06, CA-04-08); apoyo a RF-B-05 (CA-05-01) y RF-B-06 (CA-06-02).

**Dependencia:** T-FE-07, T-FE-08.

### T-FE-10 · Landing pública con filtros y paginación

**Objetivo:** implementar el paso 2 de la demo.

**Incluye:** listado de publicadas, tarjetas, "Cargar más", filtros por nivel y habilidad en URL, estados vacío/error/reintento y `503`.

**RF y criterios:** RF-B-05 (todos); RF-B-04 (CA-04-02); RF-B-10 (CA-10-07, CA-10-08).

**Dependencia:** T-FE-03, T-FE-04, T-FE-09 para tener datos publicados.

### T-FE-11 · Detalle público de vacante

**Objetivo:** mostrar todos los requisitos y el estado de una vacante cerrada.

**Incluye:** detalle por URL, separación obligatorios/deseables, aviso de cerrada, `404` amable y acceso directo a cerradas.

**RF y criterios:** RF-B-06 (todos); RF-B-05 (CA-05-05, CA-05-06).

**Dependencia:** T-FE-10.

### T-FE-12 · Cierre de calidad y recorrido completo

**Objetivo:** dejar el frontend listo para revisión y demo.

**Incluye:** repaso de todos los códigos de error, foco y `aria-live`, navegación por teclado, responsive, contraste, Lighthouse, revisión de textos en ambos idiomas, build y documentación de la tarea.

**RF y criterios:** RF-B-01 (CA-01-11), RF-B-10 (CA-10-05, CA-10-06), RNF-FE-01 a RNF-FE-09.

**Dependencia:** todas las anteriores.

## 10. Trazabilidad RF → frontend

| RF | Módulos frontend | Criterios con trabajo en frontend | Criterios solo de backend | Tareas |
|---|---|---|---|---|
| RF-B-01 | `auth`, `app`, `lib/api` | CA-01-01, 02, 03, 04, 05, 07, 08, 10, 11 | CA-01-06, 09 | T-FE-01, 02, 12 |
| RF-B-02 | `skills`, `job-postings`, `public-jobs` | CA-02-01, 03; lectura de 02-02 y 02-06 | CA-02-04, 05, 07; validación de 02-02 | T-FE-04 |
| RF-B-03 | `job-postings` | CA-03-01 a 03-12 | Cumplimiento autoritativo de todas las reglas | T-FE-06, 07 |
| RF-B-04 | `job-postings`, `public-jobs` | CA-04-01, 02, 03, 04, 06, 07, 08 | CA-04-05; transiciones y borrado | T-FE-05, 09, 10 |
| RF-B-05 | `public-jobs` | CA-05-01, 03, 04, 05, 06, 07 | CA-05-02; filtrado y paginación | T-FE-10 |
| RF-B-06 | `public-jobs` | CA-06-01, 02, 03, 04 | Visibilidad pública y `404` | T-FE-11 |
| RF-B-10 | `i18n`, todas | CA-10-01 a 10-08 | Textos de error traducibles y códigos estables | T-FE-01, 03, 12 |
| RF-B-11 | `job-postings`, `app` | CA-11-01, 02, 03 | Autorización del endpoint | T-FE-02, 05, 08 |

### 10.1. Cobertura RNF frontend

| RNF | Dónde se cubre | Comprobación |
|---|---|---|
| RNF-FE-01 | `features/i18n`, `locales` | Test de paridad y tests de pantalla |
| RNF-FE-02 | Todo el frontend | `npm run lint` y `npm run build` |
| RNF-FE-03 | Layout, tarjetas, formularios, tablas/listas | Manual a 360/768/1280 |
| RNF-FE-04 | Landing y detalle público | Lighthouse sobre `vite preview` |
| RNF-FE-05 | Componentes y formularios | Lighthouse + pruebas por rol/etiqueta |
| RNF-FE-06 | Paleta Tailwind | Lighthouse + inspector de contraste |
| RNF-FE-07 | Todo el frontend | Lighthouse |
| RNF-FE-08 | Landing pública, metadatos | Lighthouse |
| RNF-FE-09 | `lib/api`, variables `VITE_*` | Revisión de MR y tests sin secretos |

## 11. Riesgos y decisiones abiertas

1. **Contrato pendiente.** *Resuelto en la Fase 13*: login en `/v1/auth/login`, error `{code, message, fields?}`, borrado no permitido `409 job_opening_not_deletable`; ver §5.2.
2. **Dependencia `openapi-typescript`.** *Resuelto*: aprobada (§5.1).
3. **Token en `sessionStorage`.** *Resuelto*: el backend mantiene `Bearer` con token opaco; no cambia el transporte ni hace falta CSRF.
4. **Paginación del panel.** *Resuelto*: el panel está paginado (máx. 50); el frontend pide páginas hasta completar `total` y muestra la lista entera.
5. **SEO de la SPA.** La línea base ya cumple; se mantiene con metadatos y sin SSR. Si Lighthouse SEO baja de 90, se corrige el HTML público, no se migra de stack.
6. **E2E no automatizado.** Se acepta para el MVP por la restricción de dependencias. El recorrido de la demo se valida con la suite de integración y una lista manual antes de la entrega.

## 12. Siguiente paso

1. Revisar y aprobar este `frontend/plan.md`.
2. Escribir `backend/plan.md` con el contrato definitivo y las decisiones de servidor.
3. Generar `tasks.md` a partir de ambos planes, con T-FE-01 (login) como primera tarea.
4. Detenerse antes de tocar código (constitución I y `docs/AGENTS.md`).

## 13. Próximos pasos tras la Fase 13

Las fases 0–13 están cerradas contra el contrato real. Queda llevar la feature 001 a calidad de producto. El alcance es solo la 001: la postulación y F1, F3 y F6 tendrán su propia spec.

### 13.1. Hallazgos

| Área | Hallazgo |
|---|---|
| CI | No hay job que ejecute `npm run test`: la paridad ES/EN (RNF-FE-01) no se valida en CI. Tampoco se detecta la deriva del contrato. |
| i18n / a11y / SEO | `<html lang>` es fijo; `document.title` solo cambia en las páginas públicas; la navegación SPA no mueve el foco ni anuncia la página. |
| Diseño | No hay tokens ni modo claro; los colores `slate`/`blue` están repetidos en cada componente; no hay cabecera con marca, navegación global ni pie. |
| UX | Con el catálogo real (33 habilidades) el `SkillPicker` es muy largo y no tiene búsqueda; el panel no filtra por estado aunque el contrato lo admite. |
| Rendimiento | El login carga una imagen de 177 KB y un canvas de partículas; falta respetar `prefers-reduced-motion`. |
| Deuda | `App.css`, `ApiStatus.tsx` y varios assets están sin uso; los enlaces antiguos `?skill_id=` no filtran. |
| Evidencia | Lighthouse se midió sin backend; las capturas son del diseño actual. |

### 13.2. Dirección de diseño

Sistema propio con tokens semánticos en `@theme` (Tailwind v4), valores claro y oscuro con `light-dark()` y `color-scheme: light dark`, preferencia del sistema por defecto y selector opcional. Identidad NEXOTECH (logotipo, favicon, `theme-color`), tipografía de sistema. Contraste ≥ 4.5:1 en ambos modos, verificado con un test.

Pantallas con foto (login, landing y detalle público): siempre usan el estilo cristal del panel del login, sea cual sea el tema. Fondo `white/5`, borde `white/20`, desenfoque, texto blanco y componentes sin color de relleno, sin tapar la foto.

- **Landing:** `vacantes` a pantalla completa. Desde 768 px, el panel de filtros va a la izquierda con el recuento: el total sin filtros o el resultado de los filtros, incluido 0. Se muestra una sola vacante por pantalla, solo con lo principal, con `scroll-snap`, y la página siguiente se carga al hacer scroll. «Cargar más» se mantiene como alternativa accesible.
- **Detalle público:** `descripcion_vacante` como fondo y la descripción completa en un panel cristal.

Las fotos se sirven en WebP con `srcset`, convertidas sin dependencias nuevas.

### 13.3. Fases

| Fase | Objetivo |
|---|---|
| T-FE-14 | Higiene: código muerto, `lang`, título por ruta, foco al navegar, `?skill_id=` |
| T-FE-15 | Sistema de diseño: tokens, tema claro/oscuro, primitivas, estilo cristal, fondos fotográficos optimizados, identidad |
| T-FE-16 | Shell: cabecera común, pie, saltar al contenido |
| T-FE-17 | Landing con foto (filtros a la izquierda con recuento, una vacante por pantalla, carga al hacer scroll), detalle público con foto, login, panel con filtro por estado, selector buscable y formulario |
| T-FE-18 | CI (`frontend-test`, deriva del contrato, smoke), tests del rediseño, evidencia y cierre |

El desglose con «Hecho cuando» está en `tasks.md`.

### 13.4. Decisiones tomadas

1. Tipografía: pila de sistema.
2. Sin dependencias ni licencias nuevas: no se añade `axe-core`; la accesibilidad se verifica con Lighthouse y la checklist.
3. E2E: se mantiene el descarte de D-FE-17; el recorrido de la demo sigue siendo manual.

### 13.5. Cambio de criterio: estilo banner (Fase 17b)

La referencia visual es `Cinematic React Developer Recruitment Banner.png`. Sustituye a los puntos 1 y 2 de la 13.4 en lo que se refiere a la fuente y el color:

1. **Tipografía:** Inter variable (subconjunto latin, `woff2`) incluida en el repo con su licencia OFL, sin paquete npm. Solo se aplica en las pantallas con foto; el panel mantiene la pila del sistema.
2. **Color:** un único acento, `--accent ≈ #1EA7F3`, solo en texto e iconos de las pantallas con foto. Paneles y fondos siguen sin color.
3. **Composición:** la vacante y el detalle van sin caja, directamente sobre la foto, con un velo degradado desde la izquierda para el contraste. Los filtros pasan a una barra compacta bajo la cabecera. La carga, el vacío y el error siguen en cristal.
4. **Sin dependencias npm nuevas:** `axe-core` sigue descartado.
