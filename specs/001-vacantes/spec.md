# Spec 001 · Vacantes

Versión 0.3 · 14 de noviembre de 2026 · Raúl y Aniel
Ruta en el repo: `specs/001-vacantes/spec.md`

Estado: **en revisión** (pasa a *aprobada* cuando los dos la aprueben en el MR)

Esta versión redacta los 60 criterios en formato EARS y resuelve los hallazgos de `specs/001-vacantes/archive/findings-r1.md`. Las decisiones que tocan documentos compartidos se aplican en su MR de docs propio.

## Objetivo

Que una reclutadora pueda iniciar sesión, crear una vacante técnica con requisitos del catálogo de habilidades y publicarla, y que cualquier visitante la vea en la landing. La interfaz está en español y en inglés; el contenido que escribe la reclutadora (título y descripción) se muestra en el idioma en que se escribió, sin traducir. Cubre los **pasos 1 y 2 de la demo** (`docs/producto.md`).

Esta feature también deja montadas tres piezas que usan todas las demás: la autenticación del reclutador, el catálogo de habilidades y la interfaz bilingüe.

## Alcance

- Inicio y cierre de sesión del reclutador, con cuentas creadas por el equipo.
- Catálogo cerrado de habilidades, cargado con datos semilla.
- Crear, editar, publicar, cerrar y eliminar borradores de vacantes.
- Listado y detalle público de vacantes publicadas; detalle público de cerradas.
- Interfaz bilingüe español/inglés y contrato de errores traducibles.

## Fuera del alcance

- Flujo de postulaciones, perfil verificado (F1), matching (F3), retroalimentación (F6) y mini-reto (F2). Las postulaciones se declaran como dependencia futura.
- Registro público de reclutadores y recuperación de contraseña.
- Desactivación de cuentas desde la interfaz; se gestiona con el script de cuentas.
- Edición del catálogo de habilidades desde la interfaz.
- Traducción del título y la descripción de las vacantes.
- Detección de conflictos de edición concurrente: gana el último guardado.
- Eliminación de vacantes publicadas o cerradas.
- Registro de auditoría y limitación de tasa global (solo se limita el login).

## Convenciones

- Prioridad: **I** = imprescindible · **D** = deseable.
- Cada criterio se identifica como `CA-B-XX-NN` y tiene al menos un test (constitución VII y RNF-BE-19).
- Los identificadores y códigos de error van en inglés `snake_case` (constitución VIII).
- Los valores de enum siguen el glosario de la constitución: nivel `junior` / `mid` / `senior`, modalidad `remote` / `onsite` / `hybrid`, estado `draft` / `published` / `closed`. La interfaz muestra "semi-senior" para `mid`.
- Todo identificador es interno; ningún texto visible se escribe en el código (constitución IX).

### Formato EARS

Todos los criterios son enunciados EARS con sujeto explícito (`El sistema`, `La API`, `La interfaz`, `La landing`, `El panel`, `La vista de detalle`) y el verbo normativo `debe`. Se usan estos patrones:

- **Ubicuo:** «El sistema debe …».
- **Evento:** «Cuando …, el sistema debe …».
- **Estado:** «Mientras …, el sistema debe …».
- **No deseado:** «Si …, entonces el sistema debe …».
- **Opcional:** «Donde …, el sistema debe …».

## Requisitos

### RF-B-01 · Inicio y cierre de sesión del reclutador · I

**Por qué:** es la puerta de todas las pantallas de reclutador y debe ser segura sin registro público.

**Criterios de aceptación:**

- CA-B-01-01 · Cuando el reclutador envía un email y una contraseña válidos, el sistema debe permitirle entrar en el panel.
- CA-B-01-02 · Si las credenciales son inválidas, entonces la interfaz debe mostrar un mensaje genérico con código `invalid_credentials` y no debe indicar qué campo falló.
- CA-B-01-03 · Si no hay una sesión válida, entonces el panel debe redirigir al login y la API de reclutador debe responder `401` con código `authentication_required`.
- CA-B-01-04 · Cuando el reclutador cierra sesión, el sistema debe borrar el registro del token en el servidor y la API debe responder `401` a cualquier uso posterior de ese token.
- CA-B-01-05 · El sistema no debe ofrecer registro público; las cuentas de reclutador se crean con el script o con los datos semilla, y el script debe leer las contraseñas iniciales de una variable de entorno o de un prompt, sin escribirlas en el repositorio ni en los logs.
- CA-B-01-06 · El sistema debe usar un token de sesión opaco de al menos 256 bits, generado con `secrets`, y debe almacenarlo solo como hash SHA-256, con una caducidad máxima de 8 horas y sin guardarlo nunca en claro.
- CA-B-01-07 · Cuando un email y una IP acumulan cinco intentos fallidos en 15 minutos, la API debe responder `429` con código `too_many_attempts` y no debe aceptar nuevos intentos hasta pasados 15 minutos.
- CA-B-01-08 · Cuando el reclutador inicia sesión, el sistema debe validar el email con un formato RFC 5322 simplificado, normalizarlo a minúsculas y exigir una contraseña de entre 8 y 128 caracteres.
- CA-B-01-09 · Cuando el email no existe, el sistema debe ejecutar igualmente una verificación de hash ficticia para no revelar cuentas por el tiempo de respuesta.
- CA-B-01-10 · Cuando el reclutador inicia sesión y había pedido una pantalla interna del panel, el sistema debe devolverlo a esa pantalla; en caso contrario, debe llevarlo al panel.
- CA-B-01-11 · Si la sesión caduca mientras el reclutador edita, entonces la interfaz debe avisar, redirigir al login y conservar el formulario en el navegador hasta un nuevo login.

### RF-B-02 · Catálogo de habilidades · I

**Por qué:** es la fuente común de requisitos de vacante y de detección de F1; sin un catálogo cerrado no hay matching comparable.

**Criterios de aceptación:**

- CA-B-02-01 · El sistema debe mantener un catálogo cerrado de habilidades técnicas y no debe permitir editarlo desde la interfaz.
- CA-B-02-02 · El sistema debe almacenar para cada habilidad un nombre, una categoría y los alias que usará la detección de F1.
- CA-B-02-03 · El sistema debe usar cuatro categorías cerradas (`language`, `framework`, `database`, `tool`), debe traducirlas en la interfaz y no debe traducir los nombres de las habilidades.
- CA-B-02-04 · Cuando se cargan las semillas del catálogo, el sistema debe rechazar alias repetidos, en mayúsculas o con espacios, y debe garantizar que cada alias pertenezca a una sola habilidad.
- CA-B-02-05 · El sistema debe asociar a cada habilidad de 1 a 3 recursos de aprendizaje con título y URL, escritos solo en inglés, y debe validar que la URL use `https`.
- CA-B-02-06 · El sistema debe cargar con las semillas al menos 30 habilidades y todas las habilidades de las vacantes de la demo.
- CA-B-02-07 · Cuando el script de semillas se ejecuta dos veces, el sistema debe evitar duplicados y no debe borrar datos existentes.

### RF-B-03 · Crear y editar vacantes · I

**Por qué:** es el paso 1 de la demo y el origen de todo el contenido que ve el visitante.

**Criterios de aceptación:**

- CA-B-03-01 · El sistema debe modelar una vacante con título, descripción, nivel, modalidad, ubicación y requisitos.
- CA-B-03-02 · Si falta título, descripción, nivel, modalidad o al menos un requisito obligatorio, entonces el sistema debe rechazar el guardado y no debe aplicar valores por defecto.
- CA-B-03-03 · El sistema debe aceptar solo los niveles `junior`, `mid` y `senior`, y las modalidades `remote`, `onsite` y `hybrid`.
- CA-B-03-04 · Mientras la modalidad sea `onsite` o `hybrid`, el sistema debe exigir la ubicación; mientras sea `remote`, debe aceptarla como opcional.
- CA-B-03-05 · Cuando el sistema guarda una vacante, debe recortar los espacios, exigir un título de 3 a 120 caracteres y una descripción de 20 a 5000, y tratar un valor de solo espacios como vacío.
- CA-B-03-06 · El sistema debe exigir que cada requisito sea una habilidad del catálogo marcada como obligatoria o deseable, debe impedir que una habilidad se repita en la vacante y debe limitar la vacante a 20 requisitos; los deseables son opcionales.
- CA-B-03-07 · Si la validación falla, entonces la interfaz debe mostrar el error junto a cada campo y la API debe responder `422` con código `validation_error` y detalle por campo.
- CA-B-03-08 · Cuando se crea una vacante, el sistema debe asignarle el estado `draft`.
- CA-B-03-09 · El sistema debe mostrar el título y la descripción tal como los escribió la reclutadora, en cualquier idioma de la interfaz, y no debe traducirlos.
- CA-B-03-10 · Si el título o la descripción contienen etiquetas HTML, entonces la API debe responder `422` con código `html_not_allowed` y la interfaz debe escapar el contenido; la descripción puede contener saltos de línea.
- CA-B-03-11 · Mientras la vacante esté en `draft`, el sistema debe permitir editar todos los campos; mientras esté en `published`, solo el título y la descripción, con los requisitos bloqueados; mientras esté en `closed`, no debe permitir editar ningún campo. Si se intenta editar un campo bloqueado, la API debe responder `409` con código `job_posting_not_editable`.
- CA-B-03-12 · Cuando dos reclutadores editan la misma vacante, el sistema debe conservar el último guardado y no debe detectar conflictos de edición.

### RF-B-04 · Publicar, cerrar y eliminar vacantes · I

**Por qué:** el visitante solo debe ver vacantes vigentes, y el ciclo de vida debe ser predecible y sin retrocesos.

**Criterios de aceptación:**

- CA-B-04-01 · El sistema debe permitir solo las transiciones `draft` → `published` → `closed` y no debe permitir volver atrás.
- CA-B-04-02 · Mientras una vacante esté en `published`, el sistema debe mostrarla en la landing y aceptar postulaciones.
- CA-B-04-03 · Si un borrador no se ha publicado, entonces el sistema no debe permitir cerrarlo.
- CA-B-04-04 · El sistema debe permitir eliminar un borrador y no debe permitir eliminar una vacante publicada o cerrada.
- CA-B-04-05 · Cuando se cierra una vacante, el sistema debe conservar sus postulaciones y no debe borrar datos.
- CA-B-04-06 · El panel debe listar todas las vacantes con su estado.
- CA-B-04-07 · Mientras el reclutador tenga una sesión válida, el sistema debe permitirle ver y gestionar todas las vacantes del equipo.
- CA-B-04-08 · Mientras una transición de publicar o cerrar esté en curso, la interfaz debe deshabilitar el botón. Si la transición ya se había aplicado, la API debe responder `409` con código `job_posting_transition_conflict`.

### RF-B-05 · Listado público de vacantes · I

**Por qué:** es el paso 2 de la demo: la vacante publicada debe aparecer en la landing.

**Criterios de aceptación:**

- CA-B-05-01 · La landing debe mostrar solo vacantes en estado `published`.
- CA-B-05-02 · El sistema debe ordenar el listado por fecha de publicación descendente y, en empate, por `id` descendente.
- CA-B-05-03 · Cuando la landing solicita vacantes, la API debe paginar con `page` y `page_size`, usar 20 por defecto y 50 como máximo, y la landing debe permitir avanzar con "Cargar más" o paginación.
- CA-B-05-04 · La landing debe mostrar por cada vacante el título, el nivel, la modalidad y las habilidades obligatorias.
- CA-B-05-05 · Si no hay vacantes publicadas, entonces la landing debe mostrar un estado vacío en lugar de un error.
- CA-B-05-06 · Si falla la base de datos, entonces la API debe responder `503` con código `service_unavailable` y la landing debe mostrar un error con reintento, nunca un estado vacío.
- CA-B-05-07 · Donde el visitante active el filtro por nivel o por habilidad, la landing debe filtrar las vacantes y el filtro por habilidad debe buscar tanto en requisitos obligatorios como en deseables.

### RF-B-06 · Detalle público de vacante · I

**Por qué:** el visitante necesita ver todos los requisitos antes de decidir postularse, y una vacante cerrada debe comunicar que ya no acepta postulaciones.

**Criterios de aceptación:**

- CA-B-06-01 · La vista de detalle debe mostrar todos los campos y debe separar los requisitos en obligatorios y deseables.
- CA-B-06-02 · Mientras una vacante esté en `closed`, la vista de detalle debe mostrar el aviso "ya no acepta postulaciones".
- CA-B-06-03 · Si la vacante no existe o está en `draft`, entonces la API pública debe responder `404` con código `job_posting_not_found`.
- CA-B-06-04 · El sistema no debe mostrar una vacante cerrada en el listado, pero debe mantener su detalle accesible por URL con el aviso.

### RF-B-07 · Interfaz bilingüe · I

**Por qué:** la constitución IX exige español e inglés desde la primera feature, y esta monta la base que usan las demás.

**Criterios de aceptación:**

- CA-B-07-01 · El sistema debe arrancar la interfaz en español.
- CA-B-07-02 · El sistema debe ofrecer un selector de idioma accesible en cualquier pantalla.
- CA-B-07-03 · Cuando el usuario cambia de idioma, el sistema debe conservar la elección en el navegador entre visitas.
- CA-B-07-04 · El sistema no debe escribir ningún texto visible en los componentes; cada texto debe resolverse por una clave de los archivos `locales/es.json` y `locales/en.json`.
- CA-B-07-05 · Cuando se ejecuta la suite de tests, el sistema debe comprobar que cada clave existe en los dos idiomas y debe hacer fallar el pipeline si falta una.
- CA-B-07-06 · La interfaz debe mostrar los errores de la API por su `code` y no debe mostrar el campo `message` al usuario.
- CA-B-07-07 · El sistema debe formatear fechas y números con `Intl` según el idioma activo.
- CA-B-07-08 · El sistema no debe traducir el título ni la descripción de las vacantes.

### RF-B-08 · Detalle de vacante en el panel · I

**Por qué:** la reclutadora necesita ver cualquier vacante, incluidos los borradores, antes de editarla o publicarla.

**Criterios de aceptación:**

- CA-B-08-01 · El panel debe ofrecer una vista de detalle de cualquier vacante, incluido un borrador.
- CA-B-08-02 · La vista de detalle del panel debe mostrar todos los campos y los requisitos separados en obligatorios y deseables.
- CA-B-08-03 · Si no hay una sesión válida, entonces la API del panel debe responder `401` con código `authentication_required` al solicitar el detalle.

## Códigos de error

| Código | HTTP | Cuándo |
|---|---|---|
| `invalid_credentials` | 401 | Credenciales de login incorrectas |
| `authentication_required` | 401 | Falta una sesión válida |
| `too_many_attempts` | 429 | Demasiados intentos de login |
| `validation_error` | 422 | Entrada inválida, con detalle por campo |
| `html_not_allowed` | 422 | Título o descripción con etiquetas HTML |
| `job_posting_not_found` | 404 | Vacante inexistente o no visible en la vista pública |
| `job_posting_not_editable` | 409 | Cambio sobre un campo bloqueado por el estado |
| `job_posting_transition_conflict` | 409 | Transición de estado ya aplicada |
| `invalid_job_requirements` | 422 | Requisitos que incumplen las reglas (repetición, falta de obligatorio, exceso) |
| `service_unavailable` | 503 | Fallo de la base de datos u otro servicio interno |

## Dependencias

- **Postulaciones:** dependencia futura. Esta feature solo cambia el estado de la vacante y no implementa el flujo de postulación.
- **F1, F3 y F6:** usan el catálogo de habilidades y los estados de esta feature, pero no forman parte de esta spec.

## Trazabilidad

Cada criterio `CA-B-XX-NN` es un enunciado EARS y se implementa con al menos un test. Los tests de F1, F3 y F6 no se incluyen aquí; los de esta feature cubren autenticación, catálogo, vacantes, listado público, detalle, bilingüismo y códigos de error.
