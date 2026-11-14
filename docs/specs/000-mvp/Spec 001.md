# Spec 001 · Vacantes
Versión 0.1 (borrador para revisar) · 14 de noviembre de 2026 · Raúl y Aniel

Estado: **en revisión** (pasa a *aprobada* cuando los dos la aprueben en el MR)

## Objetivo

Que una reclutadora pueda iniciar sesión, crear una vacante técnica con requisitos del catálogo de habilidades y publicarla, y que cualquier visitante la vea en la landing, en español o en inglés. Cubre los **pasos 1 y 2 de la demo** (`docs/producto.md`).

Esta feature también deja montadas tres piezas que usan todas las demás: la autenticación del reclutador, el catálogo de habilidades y la interfaz bilingüe.

## Requisitos

Prioridad: **I** = imprescindible · **D** = deseable.

### RF-B-01 · Inicio de sesión del reclutador · I

- Con email y contraseña válidos, el reclutador entra en el panel.

- Con credenciales inválidas ve un mensaje genérico, que no indica qué campo falló.

- Sin sesión válida, las pantallas del panel redirigen al login y los endpoints de reclutador responden `401`.

- Puede cerrar sesión.

- No hay registro público: las cuentas se crean con un script o con los datos semilla.

### RF-B-02 · Catálogo de habilidades · I

- El sistema tiene un catálogo cerrado de habilidades técnicas, como lenguajes, frameworks, bases de datos y herramientas.

- Cada habilidad tiene nombre, categoría y los alias que usa la detección de F1 (por ejemplo, `fastapi` en `pyproject.toml`).

- Cada habilidad tiene de 1 a 3 recursos de aprendizaje con título y URL, que usa F6.

- Se carga con datos semilla y cubre como mínimo todas las habilidades de las vacantes de la demo. En el MVP no se edita desde la interfaz.

- Los nombres de las habilidades no se traducen (FastAPI es FastAPI en los dos idiomas); las categorías sí, porque son valores fijos de la interfaz.

### RF-B-03 · Crear y editar vacantes · I

- Campos: título, descripción, nivel (junior, semi-senior, senior), modalidad (remoto, presencial, híbrido), ubicación opcional y requisitos.

- Cada requisito es una habilidad del catálogo marcada como **obligatoria** o **deseable**. Debe haber al menos un requisito obligatorio, y una habilidad no puede repetirse en la misma vacante.

- No se guarda sin título, descripción y requisitos. Los errores se muestran junto a cada campo.

- Una vacante nueva se crea en estado borrador.

- El título y la descripción se muestran tal como los escribió el reclutador, en cualquier idioma de la interfaz; no se traducen.

### RF-B-04 · Publicar y cerrar vacantes · I

- Estados: borrador → publicada → cerrada. No se puede volver atrás.

- Solo las vacantes publicadas aparecen en la landing y aceptan postulaciones.

- Cerrar una vacante conserva sus postulaciones.

- El panel del reclutador lista todas sus vacantes con su estado.

### RF-B-05 · Listado público de vacantes · I

- La landing muestra las vacantes publicadas, de la más reciente a la más antigua, con título, nivel, modalidad y habilidades obligatorias.

- Si no hay vacantes publicadas, muestra un estado vacío en lugar de un error.

- Devuelve como máximo 50 vacantes por página (RNF-BE-13).

- (D) Filtro por nivel y por habilidad.

### RF-B-06 · Detalle de vacante · I

- Muestra todos los campos y separa los requisitos en obligatorios y deseables.

- Una vacante cerrada muestra el aviso "ya no acepta postulaciones".

- Una vacante inexistente o en borrador responde `404` en la vista pública.