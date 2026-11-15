# Spec 001 · Vacantes

Versión 0.2 · 14 de noviembre de 2026 · Raúl y Aniel
Ruta en el repo: `specs/001-vacantes/spec.md`

Estado: **en revisión** (pasa a *aprobada* cuando los dos la aprueben en el MR)

Los cambios de esta versión resuelven los hallazgos de `specs/001-vacantes/archive/findings-r1.md`. Las decisiones que tocan documentos compartidos se aplican en su MR de docs propio.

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

## Requisitos

### RF-B-01 · Inicio y cierre de sesión del reclutador · I

**Por qué:** es la puerta de todas las pantallas de reclutador y debe ser segura sin registro público.

**Reglas:** la cuenta se crea con un script o con datos semilla; las contraseñas iniciales se pasan por variable de entorno o prompt y nunca van al repo ni a los logs. La sesión usa un token opaco de al menos 256 bits generado con `secrets`; se guarda solo su hash SHA-256 y caduca como máximo a las 8 horas. El logout borra el registro del token en el servidor.

**Criterios de aceptación:**

- CA-B-01-01 · Con email y contraseña válidos, el reclutador entra en el panel.
- CA-B-01-02 · Con credenciales inválidas ve un mensaje genérico con código `invalid_credentials`, que no indica qué campo falló.
- CA-B-01-03 · Sin sesión válida, las pantallas del panel redirigen al login y los endpoints de reclutador responden `401` con código `authentication_required`.
- CA-B-01-04 · Al cerrar sesión, el token se invalida en el servidor (se borra su hash) y cualquier uso posterior responde `401`.
- CA-B-01-05 · No hay registro público; las cuentas se crean con el script o con los datos semilla.
- CA-B-01-06 · El token de sesión es opaco, de al menos 256 bits, se guarda solo como hash SHA-256 y caduca como máximo a las 8 horas; nunca se guarda en claro.
- CA-B-01-07 · Tras cinco intentos fallidos por email más IP en 15 minutos, el login responde `429` con código `too_many_attempts` y no acepta intentos hasta pasados 15 minutos.
- CA-B-01-08 · El email se valida con un formato RFC 5322 simplificado y se normaliza a minúsculas; la contraseña tiene entre 8 y 128 caracteres.
- CA-B-01-09 · El login ejecuta una verificación de hash ficticia cuando el email no existe, para no revelar cuentas por el tiempo de respuesta.
- CA-B-01-10 · Tras iniciar sesión se vuelve a la pantalla interna del panel que se había pedido; si no había ninguna, se entra al panel.
- CA-B-01-11 · Si la sesión caduca durante la edición, se avisa y se redirige al login; el formulario se conserva en el navegador hasta un nuevo login.

### RF-B-02 · Catálogo de habilidades · I

**Por qué:** es la fuente común de requisitos de vacante y de detección de F1; sin un catálogo cerrado no hay matching comparable.

**Reglas:** el catálogo es cerrado y se carga con datos semilla idempotentes (upsert por clave natural). En el MVP no se edita desde la interfaz. Los nombres de las habilidades no se traducen; las categorías sí, porque son valores fijos de la interfaz.

**Criterios de aceptación:**

- CA-B-02-01 · El sistema tiene un catálogo cerrado de habilidades técnicas.
- CA-B-02-02 · Cada habilidad tiene nombre, categoría y los alias que usará la detección de F1.
- CA-B-02-03 · Las categorías son cuatro y cerradas: `language`, `framework`, `database`, `tool`; se traducen en la interfaz.
- CA-B-02-04 · Los alias son únicos en todo el catálogo, en minúsculas y sin espacios; un alias nunca pertenece a dos habilidades y las semillas lo validan.
- CA-B-02-05 · Cada habilidad tiene de 1 a 3 recursos de aprendizaje con título y URL, escritos solo en inglés; la URL se valida y debe usar `https`.
- CA-B-02-06 · Las semillas cubren como mínimo 30 habilidades y todas las de las vacantes de la demo.
- CA-B-02-07 · Ejecutar el script de semillas dos veces no duplica ni borra datos.

### RF-B-03 · Crear y editar vacantes · I

**Por qué:** es el paso 1 de la demo y el origen de todo el contenido que ve el visitante.

**Reglas:** una vacante tiene título, descripción, nivel, modalidad, ubicación y requisitos. Título, descripción, nivel, modalidad y al menos un requisito obligatorio son obligatorios; no hay valores por defecto. La ubicación es obligatoria para modalidad presencial o híbrida y opcional para remota. Título y descripción son texto plano: se escapan en el frontend y el backend rechaza etiquetas HTML.

**Criterios de aceptación:**

- CA-B-03-01 · Los campos son título, descripción, nivel, modalidad, ubicación y requisitos.
- CA-B-03-02 · No se guarda sin título, descripción, nivel, modalidad y al menos un requisito obligatorio.
- CA-B-03-03 · El nivel acepta `junior`, `mid` o `senior`; la modalidad acepta `remote`, `onsite` o `hybrid`.
- CA-B-03-04 · La ubicación es obligatoria para `onsite` y `hybrid`, y opcional para `remote`.
- CA-B-03-05 · El título tiene de 3 a 120 caracteres y la descripción de 20 a 5000; se recortan los espacios y un valor de solo espacios cuenta como vacío.
- CA-B-03-06 · Cada requisito es una habilidad del catálogo marcada como obligatoria o deseable; una habilidad no se repite en la vacante, hay como máximo 20 requisitos y los deseables son opcionales.
- CA-B-03-07 · Los errores se muestran junto a cada campo y la API responde `422` con código `validation_error` y detalle por campo.
- CA-B-03-08 · Una vacante nueva se crea en estado `draft`.
- CA-B-03-09 · El título y la descripción se muestran tal como los escribió la reclutadora, en cualquier idioma de la interfaz; no se traducen.
- CA-B-03-10 · Título y descripción son texto plano: el backend rechaza etiquetas HTML con `422` y código `html_not_allowed`; el frontend escapa todo y se permiten saltos de línea en la descripción.
- CA-B-03-11 · En `draft` todo es editable; en `published` solo cambian título y descripción, los requisitos quedan bloqueados; en `closed` nada es editable. Editar un campo bloqueado responde `409` con código `job_posting_not_editable`.
- CA-B-03-12 · Ante dos ediciones concurrentes gana el último guardado; no hay detección de conflicto de edición.

### RF-B-04 · Publicar, cerrar y eliminar vacantes · I

**Por qué:** el visitante solo debe ver vacantes vigentes, y el ciclo de vida debe ser predecible y sin retrocesos.

**Reglas:** los estados avanzan `draft` → `published` → `closed` y no se puede volver atrás. El equipo comparte las vacantes: todo reclutador autenticado ve y gestiona todas. Cerrar no borra datos; el efecto sobre postulaciones se define en la spec de postulaciones (dependencia futura).

**Criterios de aceptación:**

- CA-B-04-01 · Los estados son `draft` → `published` → `closed` y ninguna transición vuelve atrás.
- CA-B-04-02 · Solo las vacantes `published` aparecen en la landing y aceptan postulaciones.
- CA-B-04-03 · Un borrador no se puede cerrar sin publicarse antes.
- CA-B-04-04 · Un borrador se puede eliminar; una vacante publicada o cerrada no se elimina.
- CA-B-04-05 · Cerrar una vacante conserva sus postulaciones; la spec de postulaciones define el resto del comportamiento.
- CA-B-04-06 · El panel lista todas las vacantes con su estado.
- CA-B-04-07 · Todo reclutador autenticado ve y gestiona todas las vacantes (equipo compartido).
- CA-B-04-08 · El botón de publicar o cerrar se deshabilita mientras se procesa; si la transición ya se había aplicado, la API responde `409` con código `job_posting_transition_conflict`.

### RF-B-05 · Listado público de vacantes · I

**Por qué:** es el paso 2 de la demo: la vacante publicada debe aparecer en la landing.

**Reglas:** la landing solo muestra vacantes publicadas. El orden es por fecha de publicación descendente y, en empate, por `id` descendente, para que la paginación sea estable.

**Criterios de aceptación:**

- CA-B-05-01 · La landing muestra solo vacantes `published`.
- CA-B-05-02 · El orden es por fecha de publicación de la más reciente a la más antigua y, en empate, por `id` descendente.
- CA-B-05-03 · La paginación usa `page` y `page_size`, con `page_size` por defecto 20 y máximo 50; la landing permite avanzar con "Cargar más" o paginación.
- CA-B-05-04 · Cada elemento muestra título, nivel, modalidad y habilidades obligatorias.
- CA-B-05-05 · Si no hay vacantes publicadas, se muestra un estado vacío en lugar de un error.
- CA-B-05-06 · Si falla la base de datos, la API responde `503` con código `service_unavailable` y la landing muestra un error con reintento, nunca un estado vacío.
- CA-B-05-07 · (D) Se puede filtrar por nivel y por habilidad; el filtro por habilidad busca tanto en requisitos obligatorios como en deseables.

### RF-B-06 · Detalle público de vacante · I

**Por qué:** el visitante necesita ver todos los requisitos antes de decidir postularse, y una vacante cerrada debe comunicar que ya no acepta postulaciones.

**Criterios de aceptación:**

- CA-B-06-01 · El detalle muestra todos los campos y separa los requisitos en obligatorios y deseables.
- CA-B-06-02 · Una vacante cerrada muestra el aviso "ya no acepta postulaciones".
- CA-B-06-03 · Una vacante inexistente o en borrador responde `404` con código `job_posting_not_found`.
- CA-B-06-04 · Una vacante cerrada no aparece en el listado, pero su detalle es accesible por URL y muestra el aviso.

### RF-B-07 · Interfaz bilingüe · I

**Por qué:** la constitución IX exige español e inglés desde la primera feature, y esta monta la base que usan las demás.

**Reglas:** el idioma por defecto es el español y se puede cambiar en cualquier pantalla. Ningún texto visible se escribe en el código: cada texto vive en un archivo por idioma y se usa por su clave. El contenido que escribe el usuario no se traduce. Los errores de la API se traducen a partir de su código.

**Criterios de aceptación:**

- CA-B-07-01 · La aplicación arranca en español.
- CA-B-07-02 · Hay un selector de idioma accesible en cualquier pantalla.
- CA-B-07-03 · La elección de idioma se conserva en el navegador entre visitas.
- CA-B-07-04 · Ningún texto visible está escrito en los componentes; todos usan claves de los archivos `locales/es.json` y `locales/en.json`.
- CA-B-07-05 · Un test automático comprueba que cada clave existe en los dos idiomas y su ausencia hace fallar el pipeline.
- CA-B-07-06 · El frontend muestra los errores de la API por su `code`; el campo `message` no se muestra al usuario.
- CA-B-07-07 · Fechas y números se formatean con `Intl` según el idioma activo.
- CA-B-07-08 · El título y la descripción de las vacantes no se traducen.

### RF-B-08 · Detalle de vacante en el panel · I

**Por qué:** la reclutadora necesita ver cualquier vacante, incluidos los borradores, antes de editarla o publicarla.

**Criterios de aceptación:**

- CA-B-08-01 · El panel tiene una vista de detalle de cualquier vacante, incluido un borrador.
- CA-B-08-02 · El detalle muestra todos los campos y los requisitos separados en obligatorios y deseables.
- CA-B-08-03 · La vista exige sesión; sin ella responde `401` con código `authentication_required`.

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

Cada criterio `CA-B-XX-NN` se implementa con al menos un test. Los tests de F1, F3 y F6 no se incluyen aquí; los de esta feature cubren autenticación, catálogo, vacantes, listado público, detalle, bilingüismo y códigos de error.
