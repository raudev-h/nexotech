# Spec 001 · Vacantes

Versión 0.4 · 16 de noviembre de 2026 · Raúl y Aniel
Ruta en el repo: `specs/001-vacantes/spec.md` (plan y tareas en `specs/001-vacantes/backend/` y `specs/001-vacantes/frontend/`)

Estado: **en revisión** (pasa a *aprobada* cuando los dos la aprueben en el MR)

Esta versión fusiona los dos borradores que existían:

- **Borrador de backend** (v0.2 · 16 nov · Raúl): datos semilla, contrato de la API, reglas de validación, estados, códigos de error y tests. De él salen las secciones 5 a 9, 12 y 14.
- **Borrador de frontend** (v0.3 · 14 nov · Raúl y Aniel): criterios EARS `CA-B-XX-NN`, pantallas, estados vacíos, mensajes y flujo del reclutador. Resolvía los hallazgos de `specs/001-vacantes/archive/findings-r1.md`. De él salen la sección 10 y los criterios `CA-B-*`.

Las diferencias entre los dos **no se han resuelto**: están en la sección 15, «Contradicciones», con la propuesta de cada borrador, y se cierran en la revisión de este MR. Los criterios afectados llevan la marca `(ver C-nn)` o `(ver G-nn)`.

Cubre: los **pasos 1 y 2 de la demo** (`docs/producto.md`): publicar la vacante y verla en la landing.
Depende de: `specs/000-mvp/data-model.md` (tablas `recruiters`, `skills`, `job_openings`, `job_opening_requirements`).

## 1. Objetivo

Una reclutadora autenticada crea la vacante «Backend Python semi-senior» con requisitos del catálogo de habilidades, la publica y cualquier visitante la ve en la landing pública. Sin LLM y sin red externa.

La interfaz está en español y en inglés; el contenido que escribe la reclutadora (título y descripción) se muestra en el idioma en que se escribió, sin traducir.

Esta feature deja montadas tres piezas que usan todas las demás: la autenticación del reclutador, el catálogo de habilidades y la interfaz bilingüe.

## 2. Alcance

- Inicio y cierre de sesión del reclutador, con cuentas creadas por el equipo (sin registro público).
- Catálogo cerrado de habilidades, cargado con datos semilla idempotentes.
- Crear, editar, publicar y cerrar vacantes. Eliminar borradores: **ver C-08**.
- Listado y detalle público de vacantes publicadas; detalle público de cerradas.
- Listado y detalle de vacantes en el panel del reclutador, en cualquier estado.
- Interfaz bilingüe español/inglés y contrato de errores traducibles.

## 3. Fuera del alcance

- Flujo de postulaciones (spec 002), perfil verificado (F1), matching (F3), retroalimentación (F6) y mini-reto (F2). La vista pública puede mostrar el botón de postular, pero el endpoint es de la spec 002. Las postulaciones se declaran como dependencia futura.
- Recalcular F3 al cambiar requisitos: se deja el punto de extensión `on_requirements_changed(job_opening_id)`, que hoy no hace nada.
- Registro público de reclutadores y recuperación de contraseña.
- Desactivación de cuentas desde la interfaz; se gestiona con el script de cuentas.
- Edición del catálogo de habilidades desde la interfaz o la API.
- Traducción del título y la descripción de las vacantes.
- Detección de conflictos de edición concurrente: gana el último guardado.
- Eliminación de vacantes publicadas o cerradas.
- Registro de auditoría y limitación de tasa global.

## 4. Convenciones

- Prioridad: **I** = imprescindible · **D** = deseable.
- Cada criterio tiene al menos un test (constitución VII y RNF-BE-19). Los criterios EARS se identifican como `CA-B-XX-NN`; los criterios de API del borrador de backend, como `CA-API-NN`.
- Identificadores y códigos de error en inglés `snake_case` (constitución VIII). El nombre de la entidad en código (`job_opening` o `job_posting`) está en **C-01**.
- Valores de enum: estado `draft` / `published` / `closed`; modalidad `remote` / `onsite` / `hybrid`; nivel `junior` / `senior` y un tercer valor para semi-senior en **C-02**. La interfaz muestra «semi-senior» para ese valor.
- Todo identificador es interno; ningún texto visible se escribe en el código (constitución IX).
- Formato EARS de los criterios `CA-B-*`: sujeto explícito (`El sistema`, `La API`, `La interfaz`, `La landing`, `El panel`, `La vista de detalle`) y verbo normativo `debe`. Patrones: ubicuo («El sistema debe …»), evento («Cuando …»), estado («Mientras …»), no deseado («Si …, entonces …») y opcional («Donde …»).

## 5. Datos semilla (RF-B-02, RNF-BE-27)

- Comando único e idempotente: `uv run python -m app.seed`. Ejecutarlo dos veces deja la base igual: hace *upsert* y nunca borra.
- Catálogo en `backend/app/seed/skills.json`, con *upsert* por `slug`: actualiza nombre, categoría, alias y recursos.
- El catálogo cubre como mínimo las habilidades de las vacantes de demo: `python`, `fastapi`, `postgresql`, `docker`, `sqlalchemy`, `git`, `gitlab-ci`, `github-actions`, `javascript`, `typescript`, `react`, `nodejs`, `redis`, `linux`. Tamaño mínimo total: **ver G-12**.
- Cada habilidad tiene de 1 a 3 recursos de aprendizaje. Forma e idioma de los recursos: **ver C-13**.
- Reclutador de demo: email y contraseña salen de `SEED_RECRUITER_EMAIL` y `SEED_RECRUITER_PASSWORD`, nunca del repo ni de los logs (RNF-BE-01). Si faltan, el seed carga el catálogo y avisa de que no creó el reclutador. Se añaden a `.env.example` sin valores.
- Vacantes de demo: opcionales, con `--with-demo-job-openings`. Crean «Backend Python semi-senior» (obligatorias: `fastapi`, `postgresql`; deseable: `docker`) ya publicada.
- El seed no se ejecuta en las migraciones ni en el CI de producción. En Supabase se ejecuta a mano una vez desde la laptop, con `DATABASE_URL` de producción.

## 6. Estados de la vacante

- Una vacante nace en `draft`. Transiciones permitidas: `draft` → `published` (fija `published_at`) y `published` → `closed` (fija `closed_at`). No hay vuelta atrás (decisión Q3).
- Cualquier otra transición responde `409`; el código y su semántica están en **C-10**.
- Cerrar una vacante conserva sus postulaciones y no borra datos (la FK de `applications` es `RESTRICT`).
- Edición por estado: en `draft` todo es editable; en `closed` nada (`409 job_opening_not_editable`). Qué se puede editar en `published`: **ver C-07**.
- Eliminación de borradores: **ver C-08**.
- Visibilidad pública: solo `published` aparece en el listado; `published` y `closed` tienen detalle público; `draft` e inexistente responden `404`.
- Autorización: todos los reclutadores autenticados ven y gestionan todas las vacantes (decisión Q1). No hay propiedad individual.
- Concurrencia: gana el último guardado; no se detectan conflictos de edición.

## 7. API

Prefijo `/api/v1`. Todo esquema de entrada y salida es Pydantic y aparece en `/openapi.json` (RNF-BE-21). Todos los errores tienen la forma `{"code": "<codigo_estable>", "message": "...", "fields": {...}?}` (RNF-BE-22); el frontend muestra el texto por `code` y nunca enseña `message`.

### 7.0 Autenticación del reclutador (RF-B-01)

El borrador de backend asume que el login ya está implementado en `main` y que el agente **lee primero la implementación existente**, la contrasta con esta lista y solo crea tareas para lo que falte. A fecha de esta fusión, en `main` solo existe el login del **frontend** (`frontend/src/features/auth`, contra un mock MSW); el backend no tiene rutas de autenticación. Ver la nota N-01 de la sección 15.

| Regla | Requisito |
|---|---|
| Con email y contraseña válidos se obtiene un token de sesión | RF-B-01 |
| Email inexistente y contraseña incorrecta dan **la misma** respuesta: `401 invalid_credentials`, sin indicar qué campo falló | RF-B-01 |
| El email se compara en minúsculas (la tabla lo exige, `ck_recruiters_email_is_lowercase`) | data-model |
| Un reclutador con `is_active = false` no puede iniciar sesión (misma respuesta `401 invalid_credentials`) | RF-B-01 |
| El token caduca en 8 horas como máximo; uno caducado o mal formado da `401` | RNF-BE-04 |
| Se puede cerrar sesión | RF-B-01 |
| Contraseñas con Argon2id o bcrypt (la tabla rechaza otra cosa: `ck_recruiters_password_hash_is_slow_hash`) | RNF-BE-03 |
| No hay endpoint de registro: las cuentas salen del seed o de un script | RF-B-01 |
| Ni la contraseña ni el token aparecen en los logs | RNF-BE-29 |
| Todas las rutas `/recruiter/*` usan la dependencia de sesión (`get_current_recruiter` o equivalente) | RNF-BE-04 |

Forma del token, límite de intentos, validación de email y contraseña y hash ficticio: **ver C-16, G-01, G-04 y G-05**.

### 7.1 Públicos (sin autenticación)

| Método y ruta | Qué hace | Requisito |
|---|---|---|
| `GET /skills` | Catálogo completo, ordenado por categoría y nombre: `id`, `slug`, `name`, `category`. Sin alias ni recursos | RF-B-02 (lo usa el formulario de vacantes y el de postulación) |
| `GET /job-openings` | Vacantes `published`, de la más reciente a la más antigua (`published_at DESC`; desempate en **C-11**). Cada elemento: `id`, `title`, `seniority_level`, `work_mode`, `location`, `published_at` y las habilidades **obligatorias** (`slug`, `name`). Paginado | RF-B-05 |
| `GET /job-openings/{id}` | Detalle: todos los campos, `status` y los requisitos separados en `required_skills` y `preferred_skills`. `published` y `closed` responden `200`; `draft` o inexistente responde `404 job_opening_not_found` | RF-B-06 |

- Paginación en todos los listados: `page` (≥ 1, por defecto 1) y `page_size` (1–50, por defecto 20). Respuesta: `{items, total, page, page_size}` (RNF-BE-13). Fuera de rango: `422`.
- Filtros de `GET /job-openings`: `seniority_level` y `skill` (slug). Prioridad y alcance del filtro por habilidad: **ver C-12**.
- Sin vacantes publicadas: `200` con `items: []`; el estado vacío lo pinta el frontend.
- Un `id` que no es un UUID responde `404 job_opening_not_found`, no `422`, para no revelar el formato.

### 7.2 Reclutador (requieren sesión; sin token, `401`)

| Método y ruta | Qué hace | Requisito |
|---|---|---|
| `GET /recruiter/job-openings` | Todas las vacantes de la empresa, en cualquier estado, por `updated_at DESC`. Filtro opcional `status`. Paginado | RF-B-03 |
| `POST /recruiter/job-openings` | Crea la vacante en `draft`. `created_by_recruiter_id` = reclutador de la sesión. `201` con el detalle | RF-B-03 |
| `GET /recruiter/job-openings/{id}` | Detalle en cualquier estado | RF-B-03 |
| `PUT /recruiter/job-openings/{id}` | Reemplaza campos y requisitos. Permitido en `draft` y `published` (**ver C-07**); en `closed`, `409 job_opening_not_editable` | RF-B-03 |
| `POST /recruiter/job-openings/{id}/publish` | `draft` → `published`; fija `published_at` | RF-B-04 |
| `POST /recruiter/job-openings/{id}/close` | `published` → `closed`; fija `closed_at`. Las postulaciones se conservan | RF-B-04 |

Borrado de borradores (`DELETE`): no está en el contrato del borrador de backend; **ver C-08**.

Cuerpo de crear y editar:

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

(El valor `semi_senior` del ejemplo está en **C-02**.)

## 8. Reglas de validación

| Regla | Error |
|---|---|
| `title` 1–150 caracteres tras quitar espacios (**C-03**); `description` 1–5000 (**C-04**); `location` ≤ 120 o `null` (**C-06**) | `422 validation_error` con el detalle en `fields` |
| `seniority_level`, `work_mode` y `requirement_type` dentro de sus valores | `422 validation_error` |
| `requirements`: entre 1 y 30 elementos (**C-05**) | `422 validation_error` |
| Al menos un requisito `required` | `422 job_opening_requires_required_skill` (**C-09**) |
| Sin `skill_id` repetidos | `422 duplicate_requirement_skill` (**C-09**) |
| Todos los `skill_id` existen en el catálogo | `422 unknown_skill`, con los ids en `fields` (**C-09**) |
| Editar una vacante `closed` | `409 job_opening_not_editable` |
| Transición distinta de `draft → published` o `published → closed` | `409 invalid_status_transition` (**C-10**) |
| Vacante inexistente en rutas de reclutador | `404 job_opening_not_found` |

- Crear y editar son **una sola transacción**: vacante y requisitos se guardan juntos o no se guarda nada.
- Editar requisitos reemplaza el conjunto completo y luego llama a `on_requirements_changed(job_opening_id)`.
- Las reglas de negocio viven en un servicio (`app/services/job_openings.py`), no en los routers, para poder probarlas sin HTTP.
- Rechazo de HTML en título y descripción: **ver G-02**.

## 9. Códigos de error

Códigos del borrador de backend. El nombre de entidad (`job_opening_*`) está en **C-01**; los códigos que solo aparecen en el borrador de frontend están en la sección 15 (G-01, G-02, G-03, C-09, C-10).

| Código | HTTP | Cuándo |
|---|---|---|
| `invalid_credentials` | 401 | Credenciales incorrectas, email inexistente o reclutador inactivo |
| *(código de sesión ausente o inválida)* | 401 | Sin token, token caducado o mal formado. El borrador de backend no fija el nombre; el de frontend usa `authentication_required` |
| `validation_error` | 422 | Entrada inválida, con detalle por campo en `fields` |
| `job_opening_requires_required_skill` | 422 | Ningún requisito `required` |
| `duplicate_requirement_skill` | 422 | `skill_id` repetido en la misma vacante |
| `unknown_skill` | 422 | `skill_id` que no existe en el catálogo |
| `job_opening_not_found` | 404 | Vacante inexistente, `draft` en ruta pública o `id` que no es UUID |
| `job_opening_not_editable` | 409 | Edición de una vacante `closed` |
| `invalid_status_transition` | 409 | Transición de estado no permitida |

## 10. Interfaz

Pantallas, estados y flujo del reclutador, según el borrador de frontend. Toda la lógica de autorización y validación la decide el backend; la interfaz la refleja, no la sustituye.

### 10.1 Flujo del reclutador

1. **Login.** Formulario de email y contraseña. Si las credenciales son inválidas se muestra un mensaje genérico (código `invalid_credentials`) que no indica qué campo falló. Sin sesión válida, cualquier pantalla del panel redirige al login. Tras entrar, se vuelve a la pantalla interna que se había pedido; si no había ninguna, al panel.
2. **Panel.** Lista todas las vacantes del equipo con su estado (`draft`, `published`, `closed`).
3. **Crear vacante.** Formulario con título, descripción, nivel, modalidad, ubicación y requisitos elegidos del catálogo (`GET /skills`), cada uno marcado como obligatorio o deseable. La vacante se crea en `draft`.
4. **Detalle en el panel.** Vista de cualquier vacante, incluido un borrador, con todos los campos y los requisitos separados en obligatorios y deseables.
5. **Editar.** Mismo formulario. Los campos editables dependen del estado (sección 6 y **C-07**); los bloqueados se muestran deshabilitados.
6. **Publicar / cerrar.** Botones en el detalle del panel. Mientras la transición está en curso, el botón se deshabilita para evitar el doble envío. Si el servidor responde `409`, se informa y se recarga el estado.
7. **Eliminar borrador.** Acción disponible solo en `draft` (**C-08**).
8. **Cerrar sesión.** Acción accesible desde el panel; después, ninguna ruta de reclutador es accesible.
9. **Sesión caducada mientras edita.** La interfaz avisa, redirige al login y conserva el formulario en el navegador hasta un nuevo login.

### 10.2 Formulario de vacante

- Los errores de validación de la API (`422` con detalle por campo) se muestran junto a cada campo.
- Título y descripción se tratan como texto plano: la interfaz escapa todo el contenido al mostrarlo. La descripción admite saltos de línea.
- Nivel y modalidad se eligen de listas cerradas; el nivel intermedio se muestra como «semi-senior».
- Las categorías del catálogo se traducen; los nombres de las habilidades no.

### 10.3 Landing pública

- Muestra solo vacantes `published`, de la más reciente a la más antigua.
- Cada tarjeta muestra título, nivel, modalidad y las habilidades obligatorias.
- Paginación con «Cargar más» o paginación por páginas, con los parámetros `page` y `page_size`.
- **Estado vacío:** si no hay vacantes publicadas, muestra un estado vacío, nunca un error.
- **Error:** si la API falla (por ejemplo `503`), muestra un error con botón de reintento, nunca un estado vacío.
- **Filtros** por nivel y por habilidad (**C-12**).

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

Cada criterio tiene al menos un test. Los `CA-B-XX-NN` vienen del borrador de frontend (formato EARS); los `CA-API-NN`, del borrador de backend (§6 «Criterios de aceptación → tests»). Los tests de API usan una base de datos de test con las migraciones aplicadas. Los tests de login que ya existan cuentan: no se duplican.

### RF-B-01 · Inicio y cierre de sesión del reclutador · I

**Por qué:** es la puerta de todas las pantallas de reclutador y debe ser segura sin registro público.

- CA-B-01-01 · Cuando el reclutador envía un email y una contraseña válidos, el sistema debe permitirle entrar en el panel.
- CA-B-01-02 · Si las credenciales son inválidas, entonces la interfaz debe mostrar un mensaje genérico con código `invalid_credentials` y no debe indicar qué campo falló.
- CA-B-01-03 · Si no hay una sesión válida, entonces el panel debe redirigir al login y la API de reclutador debe responder `401` con código `authentication_required`.
- CA-B-01-04 · Cuando el reclutador cierra sesión, el sistema debe borrar el registro del token en el servidor y la API debe responder `401` a cualquier uso posterior de ese token. (ver C-16)
- CA-B-01-05 · El sistema no debe ofrecer registro público; las cuentas de reclutador se crean con el script o con los datos semilla, y el script debe leer las contraseñas iniciales de una variable de entorno o de un prompt, sin escribirlas en el repositorio ni en los logs.
- CA-B-01-06 · El sistema debe usar un token de sesión opaco de al menos 256 bits, generado con `secrets`, y debe almacenarlo solo como hash SHA-256, con una caducidad máxima de 8 horas y sin guardarlo nunca en claro. (ver C-16)
- CA-B-01-07 · Cuando un email y una IP acumulan cinco intentos fallidos en 15 minutos, la API debe responder `429` con código `too_many_attempts` y no debe aceptar nuevos intentos hasta pasados 15 minutos. (ver G-01)
- CA-B-01-08 · Cuando el reclutador inicia sesión, el sistema debe validar el email con un formato RFC 5322 simplificado, normalizarlo a minúsculas y exigir una contraseña de entre 8 y 128 caracteres. (ver G-04)
- CA-B-01-09 · Cuando el email no existe, el sistema debe ejecutar igualmente una verificación de hash ficticia para no revelar cuentas por el tiempo de respuesta. (ver G-05)
- CA-B-01-10 · Cuando el reclutador inicia sesión y había pedido una pantalla interna del panel, el sistema debe devolverlo a esa pantalla; en caso contrario, debe llevarlo al panel.
- CA-B-01-11 · Si la sesión caduca mientras el reclutador edita, entonces la interfaz debe avisar, redirigir al login y conservar el formulario en el navegador hasta un nuevo login.

### RF-B-02 · Catálogo de habilidades · I

**Por qué:** es la fuente común de requisitos de vacante y de detección de F1; sin un catálogo cerrado no hay matching comparable.

- CA-B-02-01 · El sistema debe mantener un catálogo cerrado de habilidades técnicas y no debe permitir editarlo desde la interfaz.
- CA-B-02-02 · El sistema debe almacenar para cada habilidad un nombre, una categoría y los alias que usará la detección de F1.
- CA-B-02-03 · El sistema debe usar cuatro categorías cerradas (`language`, `framework`, `database`, `tool`), debe traducirlas en la interfaz y no debe traducir los nombres de las habilidades. (ver C-14)
- CA-B-02-04 · Cuando se cargan las semillas del catálogo, el sistema debe rechazar alias repetidos, en mayúsculas o con espacios, y debe garantizar que cada alias pertenezca a una sola habilidad. (ver G-13)
- CA-B-02-05 · El sistema debe asociar a cada habilidad de 1 a 3 recursos de aprendizaje con título y URL, escritos solo en inglés, y debe validar que la URL use `https`. (ver C-13)
- CA-B-02-06 · El sistema debe cargar con las semillas al menos 30 habilidades y todas las habilidades de las vacantes de la demo. (ver G-12)
- CA-B-02-07 · Cuando el script de semillas se ejecuta dos veces, el sistema debe evitar duplicados y no debe borrar datos existentes.

### RF-B-03 · Crear y editar vacantes · I

**Por qué:** es el paso 1 de la demo y el origen de todo el contenido que ve el visitante.

- CA-B-03-01 · El sistema debe modelar una vacante con título, descripción, nivel, modalidad, ubicación y requisitos.
- CA-B-03-02 · Si falta título, descripción, nivel, modalidad o al menos un requisito obligatorio, entonces el sistema debe rechazar el guardado y no debe aplicar valores por defecto.
- CA-B-03-03 · El sistema debe aceptar solo los niveles `junior`, `mid` y `senior`, y las modalidades `remote`, `onsite` y `hybrid`. (ver C-02)
- CA-B-03-04 · Mientras la modalidad sea `onsite` o `hybrid`, el sistema debe exigir la ubicación; mientras sea `remote`, debe aceptarla como opcional. (ver C-06)
- CA-B-03-05 · Cuando el sistema guarda una vacante, debe recortar los espacios, exigir un título de 3 a 120 caracteres y una descripción de 20 a 5000, y tratar un valor de solo espacios como vacío. (ver C-03, C-04)
- CA-B-03-06 · El sistema debe exigir que cada requisito sea una habilidad del catálogo marcada como obligatoria o deseable, debe impedir que una habilidad se repita en la vacante y debe limitar la vacante a 20 requisitos; los deseables son opcionales. (ver C-05, C-09)
- CA-B-03-07 · Si la validación falla, entonces la interfaz debe mostrar el error junto a cada campo y la API debe responder `422` con código `validation_error` y detalle por campo.
- CA-B-03-08 · Cuando se crea una vacante, el sistema debe asignarle el estado `draft`.
- CA-B-03-09 · El sistema debe mostrar el título y la descripción tal como los escribió la reclutadora, en cualquier idioma de la interfaz, y no debe traducirlos.
- CA-B-03-10 · Si el título o la descripción contienen etiquetas HTML, entonces la API debe responder `422` con código `html_not_allowed` y la interfaz debe escapar el contenido; la descripción puede contener saltos de línea. (ver G-02)
- CA-B-03-11 · Mientras la vacante esté en `draft`, el sistema debe permitir editar todos los campos; mientras esté en `published`, solo el título y la descripción, con los requisitos bloqueados; mientras esté en `closed`, no debe permitir editar ningún campo. Si se intenta editar un campo bloqueado, la API debe responder `409` con código `job_posting_not_editable`. (ver C-01, C-07)
- CA-B-03-12 · Cuando dos reclutadores editan la misma vacante, el sistema debe conservar el último guardado y no debe detectar conflictos de edición.

### RF-B-04 · Publicar, cerrar y eliminar vacantes · I

**Por qué:** el visitante solo debe ver vacantes vigentes, y el ciclo de vida debe ser predecible y sin retrocesos.

- CA-B-04-01 · El sistema debe permitir solo las transiciones `draft` → `published` → `closed` y no debe permitir volver atrás.
- CA-B-04-02 · Mientras una vacante esté en `published`, el sistema debe mostrarla en la landing y aceptar postulaciones.
- CA-B-04-03 · Si un borrador no se ha publicado, entonces el sistema no debe permitir cerrarlo. (ver C-10)
- CA-B-04-04 · El sistema debe permitir eliminar un borrador y no debe permitir eliminar una vacante publicada o cerrada. (ver C-08)
- CA-B-04-05 · Cuando se cierra una vacante, el sistema debe conservar sus postulaciones y no debe borrar datos.
- CA-B-04-06 · El panel debe listar todas las vacantes con su estado.
- CA-B-04-07 · Mientras el reclutador tenga una sesión válida, el sistema debe permitirle ver y gestionar todas las vacantes del equipo.
- CA-B-04-08 · Mientras una transición de publicar o cerrar esté en curso, la interfaz debe deshabilitar el botón. Si la transición ya se había aplicado, la API debe responder `409` con código `job_posting_transition_conflict`. (ver C-01, C-10)

### RF-B-05 · Listado público de vacantes · I

**Por qué:** es el paso 2 de la demo: la vacante publicada debe aparecer en la landing.

- CA-B-05-01 · La landing debe mostrar solo vacantes en estado `published`.
- CA-B-05-02 · El sistema debe ordenar el listado por fecha de publicación descendente y, en empate, por `id` descendente. (ver C-11)
- CA-B-05-03 · Cuando la landing solicita vacantes, la API debe paginar con `page` y `page_size`, usar 20 por defecto y 50 como máximo, y la landing debe permitir avanzar con «Cargar más» o paginación.
- CA-B-05-04 · La landing debe mostrar por cada vacante el título, el nivel, la modalidad y las habilidades obligatorias.
- CA-B-05-05 · Si no hay vacantes publicadas, entonces la landing debe mostrar un estado vacío en lugar de un error.
- CA-B-05-06 · Si falla la base de datos, entonces la API debe responder `503` con código `service_unavailable` y la landing debe mostrar un error con reintento, nunca un estado vacío. (ver G-03)
- CA-B-05-07 · Donde el visitante active el filtro por nivel o por habilidad, la landing debe filtrar las vacantes y el filtro por habilidad debe buscar tanto en requisitos obligatorios como en deseables. (ver C-12)

### RF-B-06 · Detalle público de vacante · I

**Por qué:** el visitante necesita ver todos los requisitos antes de decidir postularse, y una vacante cerrada debe comunicar que ya no acepta postulaciones.

- CA-B-06-01 · La vista de detalle debe mostrar todos los campos y debe separar los requisitos en obligatorios y deseables.
- CA-B-06-02 · Mientras una vacante esté en `closed`, la vista de detalle debe mostrar el aviso «ya no acepta postulaciones».
- CA-B-06-03 · Si la vacante no existe o está en `draft`, entonces la API pública debe responder `404` con código `job_posting_not_found`. (ver C-01)
- CA-B-06-04 · El sistema no debe mostrar una vacante cerrada en el listado, pero debe mantener su detalle accesible por URL con el aviso.

### RF-B-07 · Interfaz bilingüe · I

**Por qué:** la constitución IX exige español e inglés desde la primera feature, y esta monta la base que usan las demás. (Numeración: ver C-17.)

- CA-B-07-01 · El sistema debe arrancar la interfaz en español.
- CA-B-07-02 · El sistema debe ofrecer un selector de idioma accesible en cualquier pantalla.
- CA-B-07-03 · Cuando el usuario cambia de idioma, el sistema debe conservar la elección en el navegador entre visitas.
- CA-B-07-04 · El sistema no debe escribir ningún texto visible en los componentes; cada texto debe resolverse por una clave de los archivos `locales/es.json` y `locales/en.json`.
- CA-B-07-05 · Cuando se ejecuta la suite de tests, el sistema debe comprobar que cada clave existe en los dos idiomas y debe hacer fallar el pipeline si falta una.
- CA-B-07-06 · La interfaz debe mostrar los errores de la API por su `code` y no debe mostrar el campo `message` al usuario.
- CA-B-07-07 · El sistema debe formatear fechas y números con `Intl` según el idioma activo.
- CA-B-07-08 · El sistema no debe traducir el título ni la descripción de las vacantes.

### RF-B-08 · Detalle de vacante en el panel · I

**Por qué:** la reclutadora necesita ver cualquier vacante, incluidos los borradores, antes de editarla o publicarla. (Numeración: ver C-17.)

- CA-B-08-01 · El panel debe ofrecer una vista de detalle de cualquier vacante, incluido un borrador.
- CA-B-08-02 · La vista de detalle del panel debe mostrar todos los campos y los requisitos separados en obligatorios y deseables.
- CA-B-08-03 · Si no hay una sesión válida, entonces la API del panel debe responder `401` con código `authentication_required` al solicitar el detalle.

### Criterios de API → tests (borrador de backend)

- CA-API-01 · El seed carga el catálogo; ejecutarlo dos veces no duplica filas.
- CA-API-02 · El seed sin `SEED_RECRUITER_*` carga el catálogo y no crea reclutador.
- CA-API-03 · `GET /skills` devuelve el catálogo sin alias ni recursos.
- CA-API-04 · Crear con datos válidos → `201`, estado `draft`, requisitos guardados.
- CA-API-05 · Crear sin requisito obligatorio → `422 job_opening_requires_required_skill`, y no se guarda nada. (ver C-09)
- CA-API-06 · Crear con `skill_id` repetido o inexistente → `422` con su código. (ver C-09)
- CA-API-07 · Título o descripción vacíos o demasiado largos → `422` con el campo en `fields`. (ver C-03, C-04)
- CA-API-08 · Una vacante `draft` no sale en `GET /job-openings` y su detalle público da `404`.
- CA-API-09 · Publicar → sale en la landing con sus habilidades obligatorias; el orden es por `published_at DESC`.
- CA-API-10 · Cerrar → desaparece del listado público; su detalle público da `200` con `status: closed`.
- CA-API-11 · Publicar una vacante cerrada o cerrar un borrador → `409 invalid_status_transition`. (ver C-10)
- CA-API-12 · Editar una vacante cerrada → `409 job_opening_not_editable`. (ver C-07)
- CA-API-13 · Todas las rutas `/recruiter/*` sin token → `401` (test parametrizado; RNF-BE-04).
- CA-API-14 · `page_size=51` → `422`; sin vacantes publicadas → `200` con `items: []`. (ver G-08)
- CA-API-15 · Detalle público con un id que no es UUID → `404 job_opening_not_found`. (ver G-07)
- CA-API-16 · Login con las credenciales de `SEED_RECRUITER_*` → token válido, que sirve para `GET /recruiter/job-openings`.
- CA-API-17 · Email inexistente y contraseña incorrecta → la misma respuesta `401 invalid_credentials`.
- CA-API-18 · Reclutador inactivo → `401 invalid_credentials`. (ver G-06)
- CA-API-19 · Token caducado o mal formado → `401`.
- CA-API-20 · Tras cerrar sesión, el flujo del frontend ya no puede llamar a rutas de reclutador.

## 12. Rendimiento

- `GET /job-openings` y `GET /job-openings/{id}` ≤ 300 ms en el servidor (RNF-BE-09). Los requisitos se cargan con `selectinload`, nunca uno por vacante (N+1).

## 13. Dependencias

- **`specs/000-mvp/data-model.md`:** tablas, `CHECK` y enums que esta spec usa. Donde la spec y el modelo de datos difieren, está anotado en la sección 15.
- **Postulaciones (spec 002):** dependencia futura. Esta feature solo cambia el estado de la vacante y no implementa el flujo de postulación.
- **F1, F3 y F6:** usan el catálogo de habilidades y los estados de esta feature, pero no forman parte de esta spec.

## 14. Decisiones (16 nov 2026)

| # | Pregunta | Decisión |
|---|---|---|
| Q1 | ¿Un reclutador ve y edita las vacantes de los demás? | Sí: hay una sola empresa y el equipo es pequeño |
| Q2 | ¿Editar una vacante publicada debe avisar si ya tiene postulaciones? | No en el MVP; recalcular F3 basta (**depende de C-07**) |
| Q3 | ¿Se permite volver de `closed` a `published`? | No en el MVP |

## 15. Contradicciones

Sin resolver. Cada fila recoge lo que propone cada borrador; la decisión se toma en la revisión del MR y se aplica después en esta spec, en `data-model.md` o en la constitución, según toque.

### 15.1 Los dos borradores dicen cosas distintas

| ID | Tema | Borrador de backend | Borrador de frontend | Afecta a |
|---|---|---|---|---|
| C-01 | Nombre de la entidad en código | `job_opening`: tablas `job_openings`, modelos `JobOpening` (ya en `main`), códigos `job_opening_*`, rutas `/job-openings` | `job_posting`: glosario de la constitución (`JobPosting`), códigos `job_posting_*`; RNF-BE-22 usa `job_posting_not_found` como ejemplo | Códigos de error, tipos generados, `T-FE-00.02` (mapea los códigos), glosario o modelos |
| C-02 | Valor de código del nivel semi-senior | `semi_senior` (data-model M3, `SeniorityLevel` en `enums.py`, cuerpo de ejemplo) | `mid` (glosario de la constitución; la interfaz muestra «semi-senior») | Enum, migración, `locales`, glosario |
| C-03 | Longitud del título | 1–150 caracteres tras recortar (`varchar(150)`) | 3–120 caracteres tras recortar | Pydantic, `CHECK`, validación del formulario, CA-B-03-05, CA-API-07 |
| C-04 | Longitud de la descripción | 1–5000 | 20–5000 | Ídem |
| C-05 | Máximo de requisitos por vacante | 1–30 elementos en `requirements` | Máximo 20 | Pydantic, formulario, CA-B-03-06 |
| C-06 | Ubicación según modalidad | Siempre opcional (`location` ≤ 120 o `null`), sin regla por `work_mode` | Obligatoria con `onsite` o `hybrid`; opcional con `remote` | Validación en servicio, formulario, CA-B-03-04 |
| C-07 | Qué se puede editar en `published` | `PUT` reemplaza todos los campos **y los requisitos** en `draft` y `published`; después llama a `on_requirements_changed`. `409 job_opening_not_editable` solo en `closed` (Q2 presupone que los requisitos cambian) | En `published` solo título y descripción; requisitos bloqueados. Tocar un campo bloqueado → `409 job_posting_not_editable` (F-15: así las postulaciones evaluadas no se ven afectadas) | Servicio, contrato de `PUT`, formulario, CA-B-03-11, CA-API-12, Q2 |
| C-08 | Eliminar borradores | No contemplado: no hay `DELETE` en el contrato ni regla de borrado | Se puede eliminar un `draft`; nunca una `published` o `closed` (en «Alcance») | Contrato (`DELETE /recruiter/job-openings/{id}`), panel, CA-B-04-04 |
| C-09 | Códigos de error de requisitos | Tres códigos específicos: `job_opening_requires_required_skill`, `duplicate_requirement_skill`, `unknown_skill`; el exceso va como `validation_error` | Un solo código, `invalid_job_requirements` (repetición, falta de obligatorio, exceso), además de `validation_error` | Tabla de códigos, `locales`, CA-B-03-06, CA-API-05/06 |
| C-10 | Código y semántica del `409` de transición | `invalid_status_transition` para **cualquier** transición no permitida (cerrar un borrador, publicar una cerrada, repetir una ya aplicada) | `job_posting_transition_conflict`, reservado para una transición **ya aplicada** (doble clic, F-42); no define código para cerrar un borrador o publicar una cerrada | Servicio, tabla de códigos, CA-B-04-03, CA-B-04-08, CA-API-11 |
| C-11 | Desempate en el orden del listado público | `published_at DESC`, sin desempate | `published_at DESC` y, en empate, `id DESC` (orden estable para paginar; los ids son UUID) | Consulta de `GET /job-openings`, CA-B-05-02, CA-API-09 |
| C-12 | Filtros del listado público | `seniority_level` y `skill` (slug), **deseables**: «solo si sobra tiempo». No dice si `skill` busca en obligatorios, deseables o ambos | Filtro por nivel y por habilidad dentro de RF-B-05 (prioridad I, patrón «Donde …»); el de habilidad busca en obligatorios **y** deseables (F-43) | Prioridad de la tarea, consulta, landing, CA-B-05-07 |
| C-13 | Recursos de aprendizaje de cada habilidad | `{title, url, language}` con `language` ∈ {`es`, `en`}, y al menos uno en español cuando exista un buen recurso (igual que data-model) | Solo en inglés, campo único sin idioma; URL obligatoriamente `https` (F-24) | `skills.json`, jsonb de `skills`, validación del seed, CA-B-02-05 |
| C-14 | Categorías del catálogo | No las enumera; remite a data-model, que define cinco: `language`, `framework`, `database`, `tool`, `cloud` | Cuatro cerradas: `language`, `framework`, `database`, `tool` (F-22) | `CHECK` de `skills.category`, `locales`, CA-B-02-03 |
| C-16 | Forma del token de sesión | «La forma exacta de las rutas y del token es la que ya existe en `main`»: solo se verifica y completa; caducidad ≤ 8 h | Token opaco ≥ 256 bits generado con `secrets`, guardado solo como hash SHA-256, caducidad ≤ 8 h; el logout borra el registro en el servidor (F-09, F-31) | Implementación del login en backend (ver N-01), CA-B-01-04, CA-B-01-06 |
| C-17 | Numeración RF-B-07 y RF-B-08 | RF-B-07 en adelante son las **postulaciones** (`rf.md`, data-model §3.5) | RF-B-07 = interfaz bilingüe; RF-B-08 = detalle en el panel (F-06, F-27) | Trazabilidad de `frontend/tasks.md`, que cita RF-B-07 y RF-B-08 |

### 15.2 Solo un borrador lo contempla

| ID | Tema | Borrador de backend | Borrador de frontend |
|---|---|---|---|
| G-01 | Límite de intentos de login | No lo contempla | Cinco intentos fallidos por email + IP en 15 min → `429 too_many_attempts`, espera de 15 min (CA-B-01-07, F-34) |
| G-02 | HTML en título y descripción | No lo contempla | La API rechaza etiquetas con `422 html_not_allowed`; la interfaz escapa; se admiten saltos de línea (CA-B-03-10, F-33) |
| G-03 | Fallo de base de datos | No lo contempla | `503 service_unavailable`; la landing muestra error con reintento (CA-B-05-06, F-39) |
| G-04 | Validación del login | Solo «el email se compara en minúsculas» | Email RFC 5322 simplificado y normalizado a minúsculas; contraseña de 8 a 128 caracteres (CA-B-01-08, F-30) |
| G-05 | Igualar tiempos de respuesta en login | No lo contempla | Verificación de hash ficticia cuando el email no existe (CA-B-01-09, F-40) |
| G-06 | Reclutador inactivo | `is_active = false` → `401 invalid_credentials` (CA-API-18) | No lo contempla (la baja queda fuera del alcance, F-35) |
| G-07 | `id` que no es UUID en rutas públicas | `404 job_opening_not_found`, no `422` (CA-API-15) | No lo contempla |
| G-08 | Forma de la paginación | Respuesta `{items, total, page, page_size}`; `page_size` fuera de rango → `422` (CA-API-14) | Solo fija `page`, `page_size`, 20 por defecto y 50 máximo |
| G-09 | Listado del panel | `GET /recruiter/job-openings` por `updated_at DESC`, filtro `status`, paginado | Solo «el panel lista todas las vacantes con su estado» (CA-B-04-06) |
| G-10 | Punto de extensión para F3 | `on_requirements_changed(job_opening_id)` tras editar requisitos | No lo contempla (y en `published` los requisitos no cambian, C-07) |
| G-11 | Transacción única y capa de servicio | Crear y editar en una transacción; reglas en `app/services/job_openings.py` | No lo contempla |
| G-12 | Tamaño mínimo del catálogo | Las 14 habilidades de las vacantes de demo | Al menos 30 habilidades más las de la demo (CA-B-02-06, F-22). Compatible con el de backend, pero más exigente |
| G-13 | Validación de alias al cargar semillas | No lo contempla | Alias únicos en todo el catálogo, en minúsculas y sin espacios; el seed rechaza los que no cumplan (CA-B-02-04, F-23) |
| G-14 | Rendimiento | ≤ 300 ms en listado y detalle públicos, `selectinload` | No lo contempla |
| G-15 | Código del `401` sin sesión | No fija el nombre (usa «el que ya existe») | `authentication_required` (CA-B-01-03, CA-B-08-03; el mock de `frontend/tasks.md` ya lo usa) |

### 15.3 Notas de la fusión

- **N-01.** El borrador de backend parte de que «el login (RF-B-01) ya está en `main` (rama `feat/login`)». Lo que entró con esa rama es el login del **frontend** (`frontend/src/features/auth`, `features/i18n`, MSW y tipos generados de un OpenAPI mock); el backend sigue sin rutas de autenticación, sin servicio de sesión y sin tabla de tokens. Las tareas de backend de RF-B-01 hay que crearlas enteras, y la forma del token (C-16) queda abierta.
- **N-02.** El borrador de backend cita `specs/000-mvp/rf.md` y la ruta `specs/vacante/`. Ninguna de las dos existe en el repo: la carpeta es `specs/001-vacantes/` y los RF transversales no están en `000-mvp/` (solo `data-model.md`, `rnf-backend.md` y `rnf-frontend.md`).
- **N-03.** El contrato mock que ya usa `frontend/tasks.md` (`POST /auth/login`, `GET /auth/session`, `POST /auth/logout`, errores `{code, message?, fieldErrors?}`) no coincide con la forma de error del backend (`{code, message, fields?}`). Se reconcilia cuando exista el contrato real en `/openapi.json`, según la propia fase 13 de esas tareas.

## 16. Trazabilidad

Cada criterio `CA-B-XX-NN` y `CA-API-NN` se implementa con al menos un test. Los tests de esta feature cubren autenticación, catálogo y seed, vacantes y su ciclo de vida, listado y detalle públicos, panel, bilingüismo y códigos de error. Los tests de F1, F3 y F6 no se incluyen aquí.
