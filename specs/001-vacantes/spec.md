# Spec 001 · Vacantes

Versión 0.6 · 19 de noviembre de 2026 · Raúl y Aniel
Ruta en el repo: `specs/001-vacantes/spec.md` (plan y tareas en `specs/001-vacantes/backend/` y `specs/001-vacantes/frontend/`)

Estado: **en revisión** (pasa a *aprobada* cuando los dos la aprueben en el MR)

La v0.4 fusionó los borradores de backend y de frontend y dejó sus diferencias abiertas. Esta versión aplica las decisiones que Raúl tomó el 16 y 17 de noviembre al planificar e implementar el backend (`specs/001-vacantes/backend/plan.md`, v0.3), y las de las revisiones del código. La sección 15 registra cómo se resolvió cada contradicción. La v0.6 resuelve la última, la numeración de los RF (C-17): la interfaz bilingüe pasa a RF-B-10 y el detalle del panel a RF-B-11, para no chocar con `specs/000-mvp/rf.md`.

Cubre: los **pasos 1 y 2 de la demo** (`docs/producto.md`): publicar la vacante y verla en la landing.
Depende de: `specs/000-mvp/data-model.md` (tablas `recruiters`, `recruiter_sessions`, `skills`, `job_openings`, `job_opening_requirements`).

## 1. Objetivo

Una reclutadora autenticada crea la vacante «Backend Python semi-senior» con requisitos del catálogo de habilidades, la publica y cualquier visitante la ve en la landing pública. Sin LLM y sin red externa.

La interfaz está en español y en inglés; el contenido que escribe la reclutadora (título y descripción) se muestra en el idioma en que se escribió, sin traducir.

Esta feature deja montadas tres piezas que usan todas las demás: la autenticación del reclutador, el catálogo de habilidades y la interfaz bilingüe.

## 2. Alcance

- Inicio y cierre de sesión del reclutador, con cuentas creadas por el equipo (sin registro público).
- Catálogo cerrado de habilidades, cargado con datos semilla idempotentes.
- Crear, editar, publicar y cerrar vacantes, y eliminar borradores.
- Listado y detalle público de vacantes publicadas; detalle público de cerradas.
- Listado y detalle de vacantes en el panel del reclutador, en cualquier estado.
- Interfaz bilingüe español/inglés y contrato de errores traducibles.

## 3. Fuera del alcance

- Flujo de postulaciones (spec 002), perfil verificado (F1), matching (F3), retroalimentación (F6) y mini-reto (F2). La vista pública puede mostrar el botón de postular, pero el endpoint es de la spec 002. Las postulaciones se declaran como dependencia futura.
- Recalcular F3 al cambiar requisitos: se deja el punto de extensión `on_requirements_changed(job_opening_id)`, que hoy no hace nada. F3 no llega a necesitarlo (spec 004, Q-04): los requisitos solo se editan en `draft`, y una vacante en `draft` no tiene postulaciones.
- Registro público de reclutadores y recuperación de contraseña.
- Desactivación de cuentas desde la interfaz; se gestiona con el script de cuentas.
- Edición del catálogo de habilidades desde la interfaz o la API.
- Traducción del título y la descripción de las vacantes.
- Detección de conflictos de edición concurrente: gana el último guardado.
- Eliminación de vacantes publicadas o cerradas.
- Registro de auditoría y limitación de tasa global (solo se limita el login).

## 4. Convenciones

- Prioridad: **I** = imprescindible · **D** = deseable.
- Cada criterio tiene al menos un test (constitución VII y RNF-BE-19). Los criterios EARS se identifican como `CA-B-XX-NN`; los criterios de API, como `CA-API-NN`.
- Identificadores y códigos de error en inglés `snake_case` (constitución VIII). La entidad vacante es **`job_opening`** en tablas, rutas y códigos (`JobOpening` en el código), igual que en el glosario de la constitución.
- Valores de enum: estado `draft` / `published` / `closed`; modalidad `remote` / `onsite` / `hybrid`; nivel `junior` / `semi_senior` / `senior`. La interfaz muestra «semi-senior» para `semi_senior`.
- Todo identificador es interno; ningún texto visible se escribe en el código (constitución IX).
- Formato EARS de los criterios `CA-B-*`: sujeto explícito (`El sistema`, `La API`, `La interfaz`, `La landing`, `El panel`, `La vista de detalle`) y verbo normativo `debe`. Patrones: ubicuo («El sistema debe …»), evento («Cuando …»), estado («Mientras …»), no deseado («Si …, entonces …») y opcional («Donde …»).

## 5. Datos semilla (RF-B-02, RNF-BE-27)

- Comando único e idempotente: `uv run python -m app.seed [--with-demo-job-openings]`. Ejecutarlo dos veces deja la base igual: hace *upsert* y nunca borra.
- Catálogo en `backend/app/seed/skills.json`, con *upsert* por `slug`: actualiza nombre, categoría, alias y recursos. El archivo entero se valida antes de escribir; si algo falla, no se escribe nada.
- El catálogo tiene **al menos 30 habilidades** (hoy 33) en las cinco categorías y cubre las de las vacantes de demo: `python`, `fastapi`, `postgresql`, `docker`, `sqlalchemy`, `git`, `gitlab-ci`, `github-actions`, `javascript`, `typescript`, `react`, `nodejs`, `redis`, `linux`.
- Alias de detección: en minúsculas, sin espacios y únicos en todo el catálogo.
- Cada habilidad tiene de 1 a 3 recursos de aprendizaje `{title, url, language}`, con `language` `es` o `en` y `url` obligatoriamente `https`. Hay al menos uno en español cuando la documentación oficial está traducida.
- Reclutador de demo: email y contraseña salen de `SEED_RECRUITER_EMAIL` y `SEED_RECRUITER_PASSWORD`, nunca del repo ni de los logs (RNF-BE-01). Si faltan o no cumplen las reglas del login, el seed carga el catálogo y avisa de que no creó el reclutador. Están en `.env.example` sin valores.
- Vacante de demo, con `--with-demo-job-openings`: «Backend Python semi-senior» (obligatorias: `fastapi`, `postgresql`; deseable: `docker`), publicada y creada una sola vez.
- Las cuentas que no son de demo se crean con `uv run python -m app.scripts.create_recruiter --email … --full-name …`, que lee la contraseña de `RECRUITER_PASSWORD` o de un prompt oculto.
- El seed no se ejecuta en las migraciones ni en el CI de producción. En Supabase se ejecuta a mano una vez desde la laptop, con `DATABASE_URL` de producción.

## 6. Estados de la vacante

- Una vacante nace en `draft`. Transiciones permitidas: `draft` → `published` (fija `published_at`) y `published` → `closed` (fija `closed_at`). No hay vuelta atrás.
- Cualquier otra transición, incluida repetir una ya aplicada, responde `409 invalid_status_transition`. Publicar y cerrar bloquean la fila (`SELECT … FOR UPDATE`), así que un doble clic recibe el `409`.
- Edición por estado:
  - `draft`: todos los campos, incluidos los requisitos.
  - `published`: solo `title` y `description`. Enviar cualquier otro campo responde `409 job_opening_not_editable`.
  - `closed`: ningún campo (`409 job_opening_not_editable`).
- Eliminación: solo los borradores (`204`); una vacante `published` o `closed` responde `409 job_opening_not_deletable`.
- Cerrar una vacante conserva sus postulaciones y no borra datos (la FK de `applications` es `RESTRICT`).
- Visibilidad pública: solo `published` aparece en el listado; `published` y `closed` tienen detalle público; `draft`, inexistente o un id que no es UUID responden `404 job_opening_not_found`.
- Autorización: todos los reclutadores autenticados ven y gestionan todas las vacantes (decisión Q1). No hay propiedad individual.
- Concurrencia de edición: gana el último guardado; no se detectan conflictos.

## 7. API

Prefijo **`/v1`**: el frontend llama a `/api/v1/…` y el proxy de Vite (que quita `/api`) deja `/v1/…`. `/health` y `/health/db` siguen sin prefijo porque los usan `smoke` y `smoke-prod`. Todo esquema de entrada y salida es Pydantic y aparece en `/openapi.json` (RNF-BE-21). Todos los errores tienen la forma `{"code": "<codigo_estable>", "message": "...", "fields": {...}?}` (RNF-BE-22): `fields` asocia cada campo a **códigos**, nunca a textos. El frontend muestra el texto por `code` y nunca enseña `message`.

### 7.0 Autenticación del reclutador (RF-B-01)

| Método y ruta | Cuerpo | Respuesta | Errores |
|---|---|---|---|
| `POST /v1/auth/login` | `{email, password}` | `200 {token, expires_at, recruiter: {id, email, full_name}}` | `401 invalid_credentials`, `422`, `429 too_many_attempts` |
| `GET /v1/auth/session` | — | `200 {expires_at, recruiter}` (sin token) | `401 authentication_required` |
| `POST /v1/auth/logout` | — | `204` | `401 authentication_required` |

- **Token de sesión opaco:** 256 bits de `secrets`. En la base (`recruiter_sessions`) solo se guarda su SHA-256; el token se devuelve una sola vez, en el login. Viaja en `Authorization: Bearer <token>`, nunca en la URL ni en los logs (RNF-BE-29).
- Caducidad de 8 horas (RNF-BE-04). El logout borra la fila: el token deja de servir.
- Contraseñas con Argon2id (RNF-BE-03).
- Email validado con `EmailStr` (`email-validator`) y comparado en minúsculas; contraseña de 8 a 128 caracteres.
- Email inexistente, contraseña incorrecta y reclutador inactivo dan **la misma** respuesta, `401 invalid_credentials`. Si el email no existe se verifica igualmente un hash ficticio para igualar el tiempo de respuesta.
- Límite de intentos: cinco intentos fallidos por email e IP en 15 minutos bloquean 15 minutos más (`429 too_many_attempts`). El contador vive en memoria, por proceso. Cada intento cuenta desde que empieza, así que las peticiones simultáneas no se saltan el límite; un intento que no llegó a comprobar la contraseña (base caída) no cuenta.
- Todas las rutas `/v1/recruiter/*`, `/v1/auth/session` y `/v1/auth/logout` exigen sesión: sin ella, `401 authentication_required`.

### 7.1 Públicos (sin autenticación)

| Método y ruta | Qué hace | Requisito |
|---|---|---|
| `GET /v1/skills` | Catálogo completo, ordenado por categoría y nombre: `id`, `slug`, `name`, `category`. Sin alias ni recursos | RF-B-02 |
| `GET /v1/job-openings` | Vacantes `published`, por `published_at DESC` y, en empate, `id DESC`. Cada elemento: `id`, `title`, `seniority_level`, `work_mode`, `location`, `status`, `published_at`, `updated_at` y las habilidades **obligatorias** (`id`, `slug`, `name`). Paginado | RF-B-05 |
| `GET /v1/job-openings/{id}` | Detalle: todo lo anterior más `description`, `preferred_skills`, `created_at` y `closed_at`. `published` y `closed` responden `200`; `draft`, inexistente o un id que no es UUID responden `404 job_opening_not_found` | RF-B-06 |

- Paginación en todos los listados: `page` (1 a 100 000, por defecto 1) y `page_size` (1 a 50, por defecto 20). Respuesta: `{items, total, page, page_size}` (RNF-BE-13). Fuera de rango: `422 validation_error`.
- Filtros deseables de `GET /v1/job-openings`: `seniority_level` y `skill`. `skill` es un slug (formato `^[a-z0-9][a-z0-9-]*$`, máximo 60) y encuentra la vacante tanto si la habilidad es obligatoria como si es deseable. Un slug mal formado responde `422`; uno bien formado que no existe, una lista vacía.
- Sin vacantes publicadas: `200` con `items: []`; el estado vacío lo pinta el frontend.

### 7.2 Reclutador (requieren sesión)

| Método y ruta | Qué hace | Requisito |
|---|---|---|
| `GET /v1/recruiter/job-openings` | Todas las vacantes de la empresa, en cualquier estado, por `updated_at DESC, id DESC`. Filtro opcional `status`. Paginado | RF-B-04 |
| `POST /v1/recruiter/job-openings` | Crea la vacante en `draft`. `created_by_recruiter_id` = reclutador de la sesión. `201` con el detalle | RF-B-03 |
| `GET /v1/recruiter/job-openings/{id}` | Detalle en cualquier estado | RF-B-11 |
| `PATCH /v1/recruiter/job-openings/{id}` | Edición parcial: aplica solo los campos presentes, según el estado (sección 6). Si llegan `requirements`, reemplazan el conjunto completo y se llama a `on_requirements_changed`, que no hace nada: solo ocurre en `draft`, sin postulaciones que recalcular (spec 004, Q-04). Un cuerpo vacío responde `422` | RF-B-03 |
| `DELETE /v1/recruiter/job-openings/{id}` | Elimina un borrador (`204`) | RF-B-04 |
| `POST /v1/recruiter/job-openings/{id}/publish` | `draft` → `published`; fija `published_at` | RF-B-04 |
| `POST /v1/recruiter/job-openings/{id}/close` | `published` → `closed`; fija `closed_at`. Las postulaciones se conservan | RF-B-04 |

Cuerpo de crear (en `PATCH`, todos los campos son opcionales):

```json
{
  "title": "Backend Python semi-senior",
  "description": "…",
  "seniority_level": "semi_senior",
  "work_mode": "remote",
  "location": null,
  "requirements": [
    {"skill_id": "<uuid>", "requirement_type": "required"},
    {"skill_id": "<uuid>", "requirement_type": "preferred"}
  ]
}
```

## 8. Reglas de validación

| Regla | Error |
|---|---|
| `title` de 3 a 120 caracteres y `description` de 20 a 5000, tras recortar espacios; un valor de solo espacios cuenta como vacío | `422 validation_error`, campo en `fields` |
| `location` de hasta 120 caracteres o `null`; obligatoria con `onsite` y `hybrid`, opcional con `remote` | `422 validation_error`, `fields.location: ["missing"]` |
| `seniority_level`, `work_mode` y `requirement_type` dentro de sus valores; campos desconocidos rechazados | `422 validation_error` |
| Título, descripción y ubicación sin el carácter nulo (U+0000), que PostgreSQL no admite en texto | `422 validation_error`, código `null_character` |
| Título y descripción sin etiquetas HTML: `<` seguido del nombre de un elemento HTML conocido (sin distinguir mayúsculas) y de espacio, `/` o `>`; cualquier cierre `</x`; y `<!` | `422 html_not_allowed` |
| Requisitos: de 1 a 20, al menos uno `required`, sin habilidades repetidas y todas del catálogo | `422 invalid_job_requirements`; los motivos van en `fields.requirements` (`missing_required_skill`, `duplicate_skill`, `unknown_skill`, `too_many_requirements`) y los ids desconocidos en `fields.unknown_skill_ids` |
| Editar un campo bloqueado por el estado | `409 job_opening_not_editable`, con los campos en `fields` |
| Eliminar una vacante que no es borrador | `409 job_opening_not_deletable` |
| Transición distinta de `draft → published` o `published → closed` | `409 invalid_status_transition` |
| Vacante inexistente o id que no es UUID | `404 job_opening_not_found` |

- Los genéricos de las ofertas técnicas (`List<String>`, `Promise<void>`, `Vec<T>`) y las comparaciones (`a < b`, `1<2`) son texto. Falso positivo conocido: un genérico cuyo argumento es el nombre de un elemento HTML, como `List<Object>`. La interfaz escapa siempre el contenido; el rechazo en la API es una defensa adicional.
- Crear y editar son **una sola transacción**: vacante y requisitos se guardan juntos o no se guarda nada. Todo se valida antes de modificar nada.
- Las reglas de negocio viven en `app/services/job_openings.py`, no en los routers, para poder probarlas sin HTTP.

## 9. Códigos de error

| Código | HTTP | Cuándo |
|---|---|---|
| `bad_request` | 400 | La API no puede leer el cuerpo (por ejemplo, bytes que no son UTF-8) |
| `invalid_credentials` | 401 | Credenciales incorrectas, email inexistente o reclutador inactivo |
| `authentication_required` | 401 | Sin token, o con un token desconocido, caducado o cerrado |
| `not_found` | 404 | Ruta inexistente |
| `job_opening_not_found` | 404 | Vacante inexistente, `draft` en la ruta pública o id que no es UUID |
| `method_not_allowed` | 405 | Método no admitido por la ruta (por ejemplo, escribir en `/v1/skills`) |
| `job_opening_not_editable` | 409 | Edición de un campo bloqueado por el estado |
| `job_opening_not_deletable` | 409 | Eliminación de una vacante que no es borrador |
| `invalid_status_transition` | 409 | Transición de estado no permitida o ya aplicada |
| `validation_error` | 422 | Entrada inválida, con códigos por campo en `fields` |
| `html_not_allowed` | 422 | Título o descripción con etiquetas HTML |
| `invalid_job_requirements` | 422 | Requisitos que incumplen las reglas (motivos en `fields.requirements`) |
| `too_many_attempts` | 429 | Demasiados intentos de login fallidos |
| `internal_error` | 500 | Error no previsto; la traza va solo al log |
| `service_unavailable` | 503 | La base de datos no responde |
| `http_error` | (su estado) | Cualquier otro error HTTP de FastAPI o Starlette; conserva su código |

## 10. Interfaz

Pantallas, estados y flujo del reclutador. Toda la lógica de autorización y validación la decide el backend; la interfaz la refleja, no la sustituye.

### 10.1 Flujo del reclutador

1. **Login.** Formulario de email y contraseña. Si las credenciales son inválidas se muestra un mensaje genérico (código `invalid_credentials`) que no indica qué campo falló. Sin sesión válida, cualquier pantalla del panel redirige al login. Tras entrar, se vuelve a la pantalla interna que se había pedido; si no había ninguna, al panel.
2. **Panel.** Lista todas las vacantes del equipo con su estado (`draft`, `published`, `closed`).
3. **Crear vacante.** Formulario con título, descripción, nivel, modalidad, ubicación y requisitos elegidos del catálogo (`GET /v1/skills`), cada uno marcado como obligatorio o deseable. La vacante se crea en `draft`.
4. **Detalle en el panel.** Vista de cualquier vacante, incluido un borrador, con todos los campos y los requisitos separados en obligatorios y deseables.
5. **Editar.** Mismo formulario. En `published` solo son editables el título y la descripción; el resto de campos y los requisitos se muestran deshabilitados. En `closed` no se puede editar.
6. **Publicar / cerrar.** Botones en el detalle del panel. Mientras la transición está en curso, el botón se deshabilita para evitar el doble envío. Si el servidor responde `409`, se informa y se recarga el estado.
7. **Eliminar borrador.** Acción disponible solo en `draft`.
8. **Cerrar sesión.** Acción accesible desde el panel; después, ninguna ruta de reclutador es accesible.
9. **Sesión caducada mientras edita.** La interfaz avisa, redirige al login y conserva el formulario en el navegador hasta un nuevo login.

### 10.2 Formulario de vacante

- Los errores de validación de la API (`422` con códigos por campo) se muestran junto a cada campo.
- Título y descripción se tratan como texto plano: la interfaz escapa todo el contenido al mostrarlo. La descripción admite saltos de línea.
- Nivel y modalidad se eligen de listas cerradas; `semi_senior` se muestra como «semi-senior».
- Las categorías del catálogo se traducen; los nombres de las habilidades no.

### 10.3 Landing pública

- Muestra solo vacantes `published`, de la más reciente a la más antigua.
- Cada tarjeta muestra título, nivel, modalidad y las habilidades obligatorias.
- Paginación con «Cargar más» o paginación por páginas, con los parámetros `page` y `page_size`.
- **Estado vacío:** si no hay vacantes publicadas, muestra un estado vacío, nunca un error.
- **Error:** si la API falla (por ejemplo `503`), muestra un error con botón de reintento, nunca un estado vacío.
- **Filtros** por nivel y por habilidad (deseables).

### 10.4 Detalle público

- Muestra todos los campos y los requisitos separados en obligatorios y deseables.
- Una vacante `closed` no aparece en el listado, pero su detalle sigue accesible por URL y muestra el aviso «ya no acepta postulaciones».
- Una vacante `draft` o inexistente responde `404` en la API.

### 10.5 Interfaz bilingüe

- La interfaz arranca en español y ofrece un selector de idioma accesible en cualquier pantalla. La elección se conserva en el navegador entre visitas.
- Ningún texto visible vive en los componentes: cada texto se resuelve por una clave de `locales/es.json` y `locales/en.json`. La suite de tests comprueba la paridad de claves y hace fallar el pipeline si falta una.
- Los errores de la API se muestran por su `code`; el campo `message` nunca se enseña al usuario.
- Fechas y números se formatean con `Intl` según el idioma activo.
- El título y la descripción de las vacantes no se traducen.

### 10.6 Estados de cada pantalla

Cada pantalla que consulta la API define sus estados de carga, vacío y error con reintento.

## 11. Criterios de aceptación

Cada criterio tiene al menos un test. Los tests de API usan una base de datos de test con las migraciones aplicadas.

### RF-B-01 · Inicio y cierre de sesión del reclutador · I

**Por qué:** es la puerta de todas las pantallas de reclutador y debe ser segura sin registro público.

- CA-B-01-01 · Cuando el reclutador envía un email y una contraseña válidos, el sistema debe permitirle entrar en el panel.
- CA-B-01-02 · Si las credenciales son inválidas, entonces la interfaz debe mostrar un mensaje genérico con código `invalid_credentials` y no debe indicar qué campo falló.
- CA-B-01-03 · Si no hay una sesión válida, entonces el panel debe redirigir al login y la API de reclutador debe responder `401` con código `authentication_required`.
- CA-B-01-04 · Cuando el reclutador cierra sesión, el sistema debe borrar el registro del token en el servidor y la API debe responder `401` a cualquier uso posterior de ese token.
- CA-B-01-05 · El sistema no debe ofrecer registro público; las cuentas de reclutador se crean con el script o con los datos semilla, y el script debe leer las contraseñas iniciales de una variable de entorno o de un prompt, sin escribirlas en el repositorio ni en los logs.
- CA-B-01-06 · El sistema debe usar un token de sesión opaco de al menos 256 bits, generado con `secrets`, y debe almacenarlo solo como hash SHA-256, con una caducidad máxima de 8 horas y sin guardarlo nunca en claro.
- CA-B-01-07 · Cuando un email y una IP acumulan cinco intentos fallidos en 15 minutos, la API debe responder `429` con código `too_many_attempts` y no debe aceptar nuevos intentos hasta pasados 15 minutos, aunque los intentos lleguen a la vez.
- CA-B-01-08 · Cuando el reclutador inicia sesión, el sistema debe validar el email con `email-validator`, normalizarlo a minúsculas y exigir una contraseña de entre 8 y 128 caracteres.
- CA-B-01-09 · Cuando el email no existe, el sistema debe ejecutar igualmente una verificación de hash ficticia para no revelar cuentas por el tiempo de respuesta.
- CA-B-01-10 · Cuando el reclutador inicia sesión y había pedido una pantalla interna del panel, el sistema debe devolverlo a esa pantalla; en caso contrario, debe llevarlo al panel.
- CA-B-01-11 · Si la sesión caduca mientras el reclutador edita, entonces la interfaz debe avisar, redirigir al login y conservar el formulario en el navegador hasta un nuevo login.

### RF-B-02 · Catálogo de habilidades · I

**Por qué:** es la fuente común de requisitos de vacante y de detección de F1; sin un catálogo cerrado no hay matching comparable.

- CA-B-02-01 · El sistema debe mantener un catálogo cerrado de habilidades técnicas y no debe permitir editarlo desde la interfaz ni desde la API.
- CA-B-02-02 · El sistema debe almacenar para cada habilidad un nombre, una categoría y los alias que usará la detección de F1.
- CA-B-02-03 · El sistema debe usar cinco categorías cerradas (`language`, `framework`, `database`, `tool`, `cloud`), debe traducirlas en la interfaz y no debe traducir los nombres de las habilidades.
- CA-B-02-04 · Cuando se cargan las semillas del catálogo, el sistema debe rechazar alias repetidos, en mayúsculas o con espacios, y debe garantizar que cada alias pertenezca a una sola habilidad.
- CA-B-02-05 · El sistema debe asociar a cada habilidad de 1 a 3 recursos de aprendizaje con título, URL e idioma (`es` o `en`), y debe validar que la URL use `https`.
- CA-B-02-06 · El sistema debe cargar con las semillas al menos 30 habilidades y todas las habilidades de las vacantes de la demo.
- CA-B-02-07 · Cuando el script de semillas se ejecuta dos veces, el sistema debe evitar duplicados y no debe borrar datos existentes.

### RF-B-03 · Crear y editar vacantes · I

**Por qué:** es el paso 1 de la demo y el origen de todo el contenido que ve el visitante.

- CA-B-03-01 · El sistema debe modelar una vacante con título, descripción, nivel, modalidad, ubicación y requisitos.
- CA-B-03-02 · Si falta título, descripción, nivel, modalidad o al menos un requisito obligatorio, entonces el sistema debe rechazar el guardado y no debe aplicar valores por defecto.
- CA-B-03-03 · El sistema debe aceptar solo los niveles `junior`, `semi_senior` y `senior`, y las modalidades `remote`, `onsite` y `hybrid`.
- CA-B-03-04 · Mientras la modalidad sea `onsite` o `hybrid`, el sistema debe exigir la ubicación; mientras sea `remote`, debe aceptarla como opcional.
- CA-B-03-05 · Cuando el sistema guarda una vacante, debe recortar los espacios, exigir un título de 3 a 120 caracteres y una descripción de 20 a 5000, y tratar un valor de solo espacios como vacío.
- CA-B-03-06 · El sistema debe exigir que cada requisito sea una habilidad del catálogo marcada como obligatoria o deseable, debe impedir que una habilidad se repita en la vacante y debe limitar la vacante a 20 requisitos; los deseables son opcionales. Si se incumple, la API debe responder `422` con código `invalid_job_requirements` y los motivos en `fields.requirements`.
- CA-B-03-07 · Si la validación falla, entonces la interfaz debe mostrar el error junto a cada campo y la API debe responder `422` con código `validation_error` y detalle por campo.
- CA-B-03-08 · Cuando se crea una vacante, el sistema debe asignarle el estado `draft`.
- CA-B-03-09 · El sistema debe mostrar el título y la descripción tal como los escribió la reclutadora, en cualquier idioma de la interfaz, y no debe traducirlos.
- CA-B-03-10 · Si el título o la descripción contienen etiquetas HTML (sección 8), entonces la API debe responder `422` con código `html_not_allowed` y la interfaz debe escapar el contenido; la descripción puede contener saltos de línea, comparaciones y tipos genéricos.
- CA-B-03-11 · Mientras la vacante esté en `draft`, el sistema debe permitir editar todos los campos; mientras esté en `published`, solo el título y la descripción, con los requisitos bloqueados; mientras esté en `closed`, no debe permitir editar ningún campo. Si se intenta editar un campo bloqueado, la API debe responder `409` con código `job_opening_not_editable`.
- CA-B-03-12 · Cuando dos reclutadores editan la misma vacante, el sistema debe conservar el último guardado y no debe detectar conflictos de edición.

### RF-B-04 · Publicar, cerrar y eliminar vacantes · I

**Por qué:** el visitante solo debe ver vacantes vigentes, y el ciclo de vida debe ser predecible y sin retrocesos.

- CA-B-04-01 · El sistema debe permitir solo las transiciones `draft` → `published` → `closed` y no debe permitir volver atrás.
- CA-B-04-02 · Mientras una vacante esté en `published`, el sistema debe mostrarla en la landing y aceptar postulaciones.
- CA-B-04-03 · Si un borrador no se ha publicado, entonces el sistema no debe permitir cerrarlo y la API debe responder `409 invalid_status_transition`.
- CA-B-04-04 · El sistema debe permitir eliminar un borrador y no debe permitir eliminar una vacante publicada o cerrada; en ese caso la API debe responder `409 job_opening_not_deletable`.
- CA-B-04-05 · Cuando se cierra una vacante, el sistema debe conservar sus postulaciones y no debe borrar datos.
- CA-B-04-06 · El panel debe listar todas las vacantes con su estado.
- CA-B-04-07 · Mientras el reclutador tenga una sesión válida, el sistema debe permitirle ver y gestionar todas las vacantes del equipo.
- CA-B-04-08 · Mientras una transición de publicar o cerrar esté en curso, la interfaz debe deshabilitar el botón. Si la transición ya se había aplicado, la API debe responder `409` con código `invalid_status_transition`.

### RF-B-05 · Listado público de vacantes · I

**Por qué:** es el paso 2 de la demo: la vacante publicada debe aparecer en la landing.

- CA-B-05-01 · La landing debe mostrar solo vacantes en estado `published`.
- CA-B-05-02 · El sistema debe ordenar el listado por fecha de publicación descendente y, en empate, por `id` descendente.
- CA-B-05-03 · Cuando la landing solicita vacantes, la API debe paginar con `page` (máximo 100 000) y `page_size`, usar 20 por defecto y 50 como máximo, y la landing debe permitir avanzar con «Cargar más» o paginación.
- CA-B-05-04 · La landing debe mostrar por cada vacante el título, el nivel, la modalidad y las habilidades obligatorias.
- CA-B-05-05 · Si no hay vacantes publicadas, entonces la landing debe mostrar un estado vacío en lugar de un error.
- CA-B-05-06 · Si falla la base de datos, entonces la API debe responder `503` con código `service_unavailable` y la landing debe mostrar un error con reintento, nunca un estado vacío.
- CA-B-05-07 · Donde el visitante active el filtro por nivel o por habilidad, la landing debe filtrar las vacantes y el filtro por habilidad debe buscar tanto en requisitos obligatorios como en deseables. **(D)**

### RF-B-06 · Detalle público de vacante · I

**Por qué:** el visitante necesita ver todos los requisitos antes de decidir postularse, y una vacante cerrada debe comunicar que ya no acepta postulaciones.

- CA-B-06-01 · La vista de detalle debe mostrar todos los campos y debe separar los requisitos en obligatorios y deseables.
- CA-B-06-02 · Mientras una vacante esté en `closed`, la vista de detalle debe mostrar el aviso «ya no acepta postulaciones».
- CA-B-06-03 · Si la vacante no existe o está en `draft`, entonces la API pública debe responder `404` con código `job_opening_not_found`.
- CA-B-06-04 · El sistema no debe mostrar una vacante cerrada en el listado, pero debe mantener su detalle accesible por URL con el aviso.

### RF-B-10 · Interfaz bilingüe · I

**Por qué:** la constitución IX exige español e inglés desde la primera feature, y esta monta la base que usan las demás. (Antes RF-B-07; ver C-17.)

- CA-B-10-01 · El sistema debe arrancar la interfaz en español.
- CA-B-10-02 · El sistema debe ofrecer un selector de idioma accesible en cualquier pantalla.
- CA-B-10-03 · Cuando el usuario cambia de idioma, el sistema debe conservar la elección en el navegador entre visitas.
- CA-B-10-04 · El sistema no debe escribir ningún texto visible en los componentes; cada texto debe resolverse por una clave de los archivos `locales/es.json` y `locales/en.json`.
- CA-B-10-05 · Cuando se ejecuta la suite de tests, el sistema debe comprobar que cada clave existe en los dos idiomas y debe hacer fallar el pipeline si falta una.
- CA-B-10-06 · La interfaz debe mostrar los errores de la API por su `code` y no debe mostrar el campo `message` al usuario.
- CA-B-10-07 · El sistema debe formatear fechas y números con `Intl` según el idioma activo.
- CA-B-10-08 · El sistema no debe traducir el título ni la descripción de las vacantes.

### RF-B-11 · Detalle de vacante en el panel · I

**Por qué:** la reclutadora necesita ver cualquier vacante, incluidos los borradores, antes de editarla o publicarla. (Antes RF-B-08; ver C-17.)

- CA-B-11-01 · El panel debe ofrecer una vista de detalle de cualquier vacante, incluido un borrador.
- CA-B-11-02 · La vista de detalle del panel debe mostrar todos los campos y los requisitos separados en obligatorios y deseables.
- CA-B-11-03 · Si no hay una sesión válida, entonces la API del panel debe responder `401` con código `authentication_required` al solicitar el detalle.

### Criterios de API

- CA-API-01 · El seed carga el catálogo; ejecutarlo dos veces no duplica filas.
- CA-API-02 · El seed sin `SEED_RECRUITER_*` carga el catálogo y no crea reclutador.
- CA-API-03 · `GET /v1/skills` devuelve el catálogo sin alias ni recursos.
- CA-API-04 · Crear con datos válidos → `201`, estado `draft`, requisitos guardados.
- CA-API-05 · Crear sin requisito obligatorio → `422 invalid_job_requirements` con `missing_required_skill`, y no se guarda nada.
- CA-API-06 · Crear con `skill_id` repetido o inexistente → `422 invalid_job_requirements` con `duplicate_skill` o `unknown_skill`.
- CA-API-07 · Título o descripción vacíos o demasiado largos → `422` con el campo en `fields`.
- CA-API-08 · Una vacante `draft` no sale en `GET /v1/job-openings` y su detalle público da `404`.
- CA-API-09 · Publicar → sale en la landing con sus habilidades obligatorias; el orden es por `published_at DESC`.
- CA-API-10 · Cerrar → desaparece del listado público; su detalle público da `200` con `status: closed`.
- CA-API-11 · Publicar una vacante cerrada o cerrar un borrador → `409 invalid_status_transition`.
- CA-API-12 · Editar una vacante cerrada → `409 job_opening_not_editable`.
- CA-API-13 · Todas las rutas `/v1/recruiter/*` sin token → `401` (test parametrizado; RNF-BE-04).
- CA-API-14 · `page_size=51` → `422`; sin vacantes publicadas → `200` con `items: []`.
- CA-API-15 · Detalle público con un id que no es UUID → `404 job_opening_not_found`.
- CA-API-16 · Login con las credenciales de `SEED_RECRUITER_*` → token válido, que sirve para `GET /v1/recruiter/job-openings`.
- CA-API-17 · Email inexistente y contraseña incorrecta → la misma respuesta `401 invalid_credentials`.
- CA-API-18 · Reclutador inactivo → `401 invalid_credentials`.
- CA-API-19 · Token caducado, desconocido o mal formado → `401`.
- CA-API-20 · Tras cerrar sesión, el token ya no sirve para las rutas de reclutador.

## 12. Rendimiento

- `GET /v1/job-openings` y `GET /v1/job-openings/{id}` ≤ 300 ms en el servidor (RNF-BE-09). Los requisitos se cargan con `selectinload`, nunca uno por vacante (N+1). Cada respuesta lleva la cabecera `Server-Timing`.
- Medición local con 50 vacantes publicadas: listado p95 29 ms, detalle p95 8 ms.
- **Medición en producción (19 de noviembre de 2026, 30 peticiones seguidas por endpoint, instancia despierta):** listado p95 358 ms (mediana 357); detalle p95 298 ms (mediana 297). Solo había 1 vacante publicada, no los datos de demo. Con más vacantes el listado sigue haciendo las mismas cuatro consultas, porque los requisitos se cargan con `selectinload`, así que no se espera un cambio grande, pero no está medido.
- **El listado no cumple RNF-BE-09 y se acepta así para el MVP.** Desglose de `Server-Timing` (entradas `db-*`): el pool reutiliza la conexión, el ping del pool cuesta una ida y vuelta (~60 ms) y las cuatro consultas (COUNT, vacantes, requisitos y habilidades) cuestan unos 295 ms. Python apenas suma unos milisegundos. El tiempo lo marca la distancia hasta Supabase (us-west-2), no el código.
- Ya aplicado: el ping del pool pasó de tres idas y vueltas a una (MR !23). El listado bajó de 479 a 357 ms.
- **Pendiente, por orden de impacto estimado:**
  1. Acercar las regiones de FastAPI Cloud y Supabase. Es lo único que baja todas las idas y vueltas a la vez.
  2. Cargar requisitos y habilidades en una sola consulta (~60 ms).
  3. Calcular el total con `count(*) OVER ()` junto al listado, con un COUNT de respaldo cuando la página sale vacía para no devolver un total falso (~60 ms).
- La primera petición tras arrancar una instancia tarda unos 1,9 s: abre la conexión (~1 s) y prepara las consultas por primera vez. Queda fuera de RNF-BE-09, que mide con la instancia despierta.

## 13. Dependencias

- **`specs/000-mvp/data-model.md`:** tablas, `CHECK` y enums que esta spec usa, incluida `recruiter_sessions`.
- **Postulaciones (spec 002):** dependencia futura. Esta feature solo cambia el estado de la vacante y no implementa el flujo de postulación.
- **F1, F3 y F6:** usan el catálogo de habilidades y los estados de esta feature, pero no forman parte de esta spec.

## 14. Decisiones de producto

| # | Pregunta | Decisión |
|---|---|---|
| Q1 | ¿Un reclutador ve y edita las vacantes de los demás? | Sí: hay una sola empresa y el equipo es pequeño |
| Q2 | ¿Editar una vacante publicada debe avisar si ya tiene postulaciones? | Sin objeto: en `published` los requisitos no se pueden editar (C-07) |
| Q3 | ¿Se permite volver de `closed` a `published`? | No en el MVP |

## 15. Contradicciones entre los borradores: resolución

La v0.4 recogía las diferencias entre el borrador de backend y el de frontend. Todas están resueltas; C-17, en la v0.6.

### 15.1 Los dos borradores decían cosas distintas

| ID | Tema | Decisión | Origen |
|---|---|---|---|
| C-01 | Nombre de la entidad | `job_opening` (`JobOpening`), como las tablas y modelos ya en `main`. El glosario de la constitución se corrige | Backend |
| C-02 | Valor del nivel semi-senior | `semi_senior`, como el enum y el `CHECK` ya en `main`. El glosario se corrige | Backend |
| C-03 | Longitud del título | 3 a 120 caracteres | Frontend |
| C-04 | Longitud de la descripción | 20 a 5000 caracteres | Frontend |
| C-05 | Máximo de requisitos | 20, con `invalid_job_requirements` | Frontend |
| C-06 | Ubicación según modalidad | Obligatoria con `onsite` y `hybrid` | Frontend |
| C-07 | Edición en `published` | Solo título y descripción; la edición es un `PATCH` parcial | Frontend |
| C-08 | Eliminar borradores | Sí, solo `draft` (`DELETE`) | Frontend |
| C-09 | Códigos de error de requisitos | Un solo código, `invalid_job_requirements`, con los motivos en `fields.requirements` | Frontend |
| C-10 | `409` de transición | Un solo código, `invalid_status_transition`, también para una transición ya aplicada | Backend |
| C-11 | Desempate del listado público | `published_at DESC, id DESC` | Frontend |
| C-12 | Filtros públicos | `seniority_level` y `skill` (slug, en obligatorios y deseables), deseables | Los dos |
| C-13 | Recursos de aprendizaje | `{title, url, language}` con `es`/`en` y `https` | Backend, más el `https` del frontend |
| C-14 | Categorías | Cinco, incluida `cloud`, como el modelo de datos | Backend |
| C-16 | Forma del token | Token opaco de 256 bits, guardado como SHA-256 (se descartó JWT: el logout en el servidor obliga a consultar la base igualmente) | Frontend |
| C-17 | Numeración de la interfaz bilingüe y del detalle del panel | **Resuelta (19 nov).** `specs/000-mvp/rf.md` ya está en el repo y manda: RF-B-07 a RF-B-09 son postulaciones. La interfaz bilingüe pasa de RF-B-07 a **RF-B-10** y el detalle del panel de RF-B-08 a **RF-B-11**, con sus criterios (hallazgo H-30 de la spec 002) | — |

### 15.2 Solo un borrador lo contemplaba

Todas se adoptaron como reglas de la spec:

| ID | Tema | Dónde está ahora |
|---|---|---|
| G-01 | Límite de intentos de login | Sección 7.0 y CA-B-01-07 |
| G-02 | HTML en título y descripción | Sección 8 y CA-B-03-10 (regla de elementos HTML conocidos) |
| G-03 | `503` si cae la base | Secciones 9 y CA-B-05-06 |
| G-04 | Validación del login | Sección 7.0 y CA-B-01-08 (`email-validator`) |
| G-05 | Hash ficticio en el login | Sección 7.0 y CA-B-01-09 |
| G-06 | Reclutador inactivo | Sección 7.0 y CA-API-18 |
| G-07 | Id que no es UUID → `404` | Secciones 6 y 7, CA-API-15 |
| G-08 | Forma de la paginación | Sección 7.1 |
| G-09 | Listado del panel | Sección 7.2 |
| G-10 | Punto de extensión para F3 | Sección 7.2 (solo en `draft`) |
| G-11 | Transacción única y capa de servicio | Sección 8 |
| G-12 | Tamaño mínimo del catálogo | Sección 5 y CA-B-02-06 (30) |
| G-13 | Validación de alias | Sección 5 y CA-B-02-04 |
| G-14 | Rendimiento | Sección 12 |
| G-15 | Código del `401` sin sesión | `authentication_required` |

### 15.3 Notas de la fusión

- **N-01.** Resuelta: el login del backend se implementó en esta feature (antes solo existía el del frontend, contra un mock).
- **N-02.** Resuelta: `specs/000-mvp/rf.md` está en el repo desde el MR !25 (19 de noviembre).
- **N-03.** El contrato real difiere del mock del frontend (rutas, `fields` en lugar de `fieldErrors`, `snake_case`, códigos `job_opening_*`). La lista completa está en la sección 6.4 de `specs/001-vacantes/backend/plan.md`; el frontend la absorbe en su Fase 13.

## 16. Trazabilidad

Cada criterio `CA-B-XX-NN` y `CA-API-NN` se implementa con al menos un test, que lleva el id en su nombre o en su docstring. Los tests de esta feature cubren autenticación, catálogo y seed, vacantes y su ciclo de vida, listado y detalle públicos, panel, bilingüismo y códigos de error. Los tests de F1, F3 y F6 no se incluyen aquí.
