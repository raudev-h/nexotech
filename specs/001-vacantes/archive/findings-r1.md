# Hallazgos QA · Ronda 1 · Spec 001 (Vacantes)

Fecha de la revisión: 14 de noviembre de 2026
Fecha de resolución: 14 de noviembre de 2026
Documento revisado originalmente: `specs/000-mvp/Spec 001.md` (v0.1, borrador; ruta histórica)
Ubicación nueva de la spec: `specs/001-vacantes/spec.md` (v0.3, criterios en EARS)
Contrastado con: `docs/constitution.md` (v0.2), `docs/producto.md` (v0.3), `docs/AGENTS.md`, `docs/decisions.md`, `specs/000-mvp/rnf-backend.md`, `specs/000-mvp/rnf-frontend.md`

Este informe detecta los hallazgos y registra la decisión tomada para cada uno. Las decisiones se reflejan en la spec y en los documentos compartidos correspondientes, aplicados en MR de docs propio (constitución XII y AGENTS).

## Leyenda

- **Severidad:** Alta = bloquea la aprobación o crea riesgo de seguridad/alcance. Media = la implementación tendría que decidir algo que la spec no decide. Baja = inconsistencia menor o de documentación.
- **Tipo:** Ambigüedad · Contradicción · Caso límite · Conflicto con constitución/documentos · Trazabilidad.
- **Estado:** Resuelto · Parcial (queda un subpunto abierto) · Sin resolver.

## Resumen

| Estado | Cantidad |
|---|---|
| Resueltos | 43 |
| Parciales | 0 |
| Sin resolver | 0 |
| **Total** | **43** |

## Hallazgos y decisiones

| ID | Sev. | Tipo | Referencia | Hallazgo | Decisión | Estado |
|---|---|---|---|---|---|---|
| F-01 | Alta | Conflicto con constitución | `producto.md`; constitución II; AGENTS | `producto.md` solo tiene las secciones 1 (Contexto), 2 (Actores) y 3 (Recorrido). No existen las secciones de alcance, "Fuera del alcance", mapa de features ni el "anexo" de requisitos que citan la constitución, AGENTS y el propio `producto.md`. La regla de la constitución II no se puede aplicar a esta spec. | Se añadieron `Alcance` y `Fuera del alcance` en `docs/producto.md`; el alcance de esta feature queda además declarado en la spec. | Resuelto |
| F-02 | Alta | Trazabilidad | Spec 001, RF-B-01 a RF-B-06; constitución I y VII | Los requisitos son viñetas sin criterios de aceptación numerados; sin IDs no se puede trazar a tests (RNF-BE-19). | Cada RF tiene criterios numerados `CA-B-XX-NN`, comprobables, y cada criterio se mapea a al menos un test. | Resuelto |
| F-03 | Media | Conflicto con constitución | Spec 001 (estructura); constitución I | La spec no tiene sección "Fuera del alcance" ni explica el "por qué" de cada requisito. | La spec incluye `Por qué` en cada RF y una sección `Fuera del alcance`. | Resuelto |
| F-04 | Media | Conflicto con documentos | Ruta `specs/000-mvp/Spec 001.md`; AGENTS (`specs/NNN-nombre/spec.md`) | La ruta y el nombre no siguen la convención de AGENTS. | La spec se movió a `specs/001-vacantes/spec.md`; `plan.md` y `tasks.md` se crearán en esa carpeta antes de tocar código. | Resuelto |
| F-05 | Baja | Referencia rota | Spec 001, Objetivo; constitución; AGENTS | La spec cita `docs/producto.md`, pero el archivo real era `docs/product.md`. | El archivo se renombró a `docs/producto.md`; las referencias a `producto.md` de spec, constitución y AGENTS quedan válidas. | Resuelto |
| F-06 | Alta | Conflicto con constitución | Spec 001 (ausente); constitución IX; Objetivo | La spec dice que deja montada "la interfaz bilingüe", pero no tiene ningún RF para ella. | Se añade `RF-B-07 · Interfaz bilingüe`: español por defecto, selector global en cualquier pantalla, elección persistida en el navegador, contenido de usuario sin traducir y clave ausente = fallo de test. | Resuelto |
| F-07 | Media | Conflicto con constitución | RNF-FE-01; constitución IX y VII | La constitución IX exige un test automático de paridad de claves ES/EN; RNF-FE-01 solo prevé verificación manual. | Se adopta un test automático de paridad de claves en CI que hace fallar el pipeline; RNF-FE-01 quedó actualizado. | Resuelto |
| F-08 | Media | Conflicto con constitución | RNF-BE-22; constitución VIII | El ejemplo de RNF-BE-22 usa `vacante_no_encontrada`, un identificador en español. La spec no define sus códigos de error. | Todos los códigos de error van en inglés `snake_case` (p. ej. `job_posting_not_found`). La spec incluye una tabla de códigos; el ejemplo de RNF-BE-22 quedó corregido. | Resuelto |
| F-09 | Alta | Conflicto con constitución | RF-B-01; constitución V; RNF-BE-05 | La constitución V exige guardar los tokens como hash; RF-B-01 no dice cómo se guarda el token de sesión. | Sesión con token opaco de al menos 256 bits generado con `secrets`, guardado solo como hash SHA-256 y con caducidad máxima de 8 horas; el logout borra su registro. Cumple el principio V sin cambios en la constitución. | Resuelto |
| F-10 | Media | Conflicto con constitución | RF-B-01 ("datos semilla"); constitución V; RNF-BE-01 | No se define dónde ni cómo se guardan las contraseñas iniciales de las cuentas semilla. | Las contraseñas iniciales se pasan por variable de entorno o prompt al ejecutar el script; nunca van al repo ni a los logs. | Resuelto |
| F-11 | Media | Trazabilidad | RF-B-01, RF-B-04, RF-B-06; constitución XI; RNF-BE-21 | "Endpoints de reclutador" nunca se enumera; no hay contrato por endpoint. | La spec fija las reglas de autenticación y las rutas públicas; la enumeración exacta de endpoints, modelos y códigos se hace en `plan.md`, antes de escribir código. El contrato definitivo sale de `/openapi.json`. | Resuelto (en plan.md) |
| F-12 | Baja | Conflicto con constitución | Spec 001, RF-B-03 (nivel); glosario de constitución | La spec usa "semi-senior" y el glosario fija el valor de código `mid`. | El valor de código es `mid`; la interfaz muestra "semi-senior". | Resuelto |
| F-13 | Baja | Referencia rota | `rnf-backend.md`, línea 4 | "Ruta en el repo" indicaba `specs/000-mvp/rnf-backend.md`, pero entonces la ruta real era `docs/specs/000-mvp/rnf-backend.md`. | La carpeta `specs/` se movió a la raíz del repo; la ruta `specs/000-mvp/rnf-backend.md` queda correcta. | Resuelto |
| F-14 | Alta | Ambigüedad | RF-B-03, RF-B-04 ("sus vacantes") | No se define la propiedad de las vacantes ni las reglas de autorización. | Modelo de equipo compartido: todos los reclutadores autenticados ven y gestionan todas las vacantes. No hay propiedad individual. | Resuelto |
| F-15 | Alta | Ambigüedad | RF-B-03 ("crear y editar"), RF-B-04 | No hay reglas de edición por estado ni impacto en postulaciones. | Borrador: todo editable. Publicada: solo título y descripción; requisitos bloqueados. Cerrada: no editable. Las postulaciones ya evaluadas no se ven afectadas porque los requisitos no cambian tras publicar. | Resuelto |
| F-16 | Media | Ambigüedad | RF-B-05 ("más reciente a la más antigua") | No se especifica la fecha de ordenación ni el desempate. | Orden por fecha de publicación descendente y, en empate, por `id` descendente. Orden estable para paginar. | Resuelto |
| F-17 | Media | Contradicción | Objetivo ("en español o en inglés") vs RF-B-03 ("no se traduce") | El Objetivo sugiere que el contenido se ve en el idioma elegido; RF-B-03 dice que no se traduce. | La interfaz alrededor del contenido cambia de idioma; el título y la descripción se muestran en el idioma en que se escribieron. Se corrige el Objetivo. | Resuelto |
| F-18 | Media | Ambigüedad | RF-B-03 (campos) | No se dice si nivel y modalidad son obligatorios ni si tienen valor por defecto. | Son obligatorios título, descripción, nivel, modalidad y al menos un requisito obligatorio. Sin valores por defecto. | Resuelto |
| F-19 | Media | Ambigüedad | RF-B-03 ("ubicación opcional") | No se define si la ubicación es obligatoria según la modalidad. | Ubicación obligatoria para modalidad presencial o híbrida; opcional para remota. | Resuelto |
| F-20 | Media | Caso límite | RF-B-03; RNF-BE-06 | No hay longitud máxima para título ni descripción, ni regla para valores con solo espacios. | Título de 3 a 120 caracteres; descripción de 20 a 5000. Se recortan espacios al guardar y un valor de solo espacios cuenta como vacío. | Resuelto |
| F-21 | Media | Caso límite | RF-B-03 (requisitos) | No se define repetición obligatoria/deseable, mínimo de deseables ni máximo de requisitos. | Una habilidad no puede repetirse en la vacante (ni como obligatoria ni como deseable); al menos un requisito obligatorio; máximo 20 requisitos; los deseables son opcionales. | Resuelto |
| F-22 | Media | Ambigüedad | RF-B-02 | No se enumeran las categorías ni el número mínimo de habilidades. | Cuatro categorías cerradas: `language`, `framework`, `database`, `tool`. Mínimo 30 habilidades en las semillas, cubriendo las de la demo. | Resuelto |
| F-23 | Baja | Ambigüedad | RF-B-02 (alias) | No se define unicidad ni normalización de alias. | Los alias son únicos en todo el catálogo, en minúsculas y sin espacios; un alias nunca pertenece a dos habilidades. Se valida al cargar las semillas. | Resuelto |
| F-24 | Media | Ambigüedad / seguridad | RF-B-02 (recursos) | No se define el idioma de los recursos ni qué URLs son válidas. | Los recursos de aprendizaje van solo en inglés (campo único, sin idioma por recurso) y sus URLs deben usar `https`. | Resuelto |
| F-25 | Media | Ambigüedad | RF-B-05 ("máximo 50 por página") | No se define el mecanismo de paginación ni la navegación. | Parámetros `page` y `page_size`, con `page_size` por defecto 20 y máximo 50; orden estable; la landing pagina con "Cargar más" o paginación. | Resuelto |
| F-26 | Media | Ambigüedad | RF-B-05 vs RF-B-06 | No se dice si el detalle de una cerrada es accesible por URL directa. | Una cerrada no aparece en el listado, pero su detalle es accesible por URL y muestra el aviso "ya no acepta postulaciones". | Resuelto |
| F-27 | Media | Ambigüedad | RF-B-06 | Solo se define la vista pública; no hay detalle para el reclutador. | Se añade `RF-B-08 · Detalle de vacante en el panel`: muestra cualquier estado, incluido borrador, con todos los campos. | Resuelto |
| F-28 | Media | Ambigüedad | RF-B-04 | No se dice si un borrador se puede cerrar sin publicarse ni si se puede eliminar. | Un borrador no se puede cerrar sin publicarse y sí se puede eliminar. Publicadas y cerradas no se eliminan. | Resuelto |
| F-29 | Alta | Contradicción / dependencia | RF-B-04 ("aceptan postulaciones"; "conserva sus postulaciones"); RF-B-06 | La spec menciona postulaciones sin que esa feature esté en el alcance ni declarada como dependencia. | Esta spec solo cambia el estado de la vacante. El efecto sobre postulaciones se define en la spec de postulaciones, que queda como dependencia futura declarada. Cerrar no borra datos. | Resuelto |
| F-30 | Media | Ambigüedad | RF-B-01 ("email y contraseña válidos") | No se definen formato de email, normalización ni longitud de contraseña. | Email con formato RFC 5322 simplificado y normalizado a minúsculas; contraseña de 8 a 128 caracteres. | Resuelto |
| F-31 | Media | Ambigüedad | RF-B-01 ("puede cerrar sesión"); RNF-BE-04 | No se define si cerrar sesión invalida el token en el servidor. | El logout borra el registro del token en el servidor; cualquier uso posterior devuelve `401`. | Resuelto |
| F-32 | Baja | Ambigüedad | RF-B-01 ("redirigen al login") | No se define la pantalla de destino tras iniciar sesión. | Tras el login se vuelve a la pantalla interna del panel que se había pedido; si no había ninguna, al panel. | Resuelto |
| F-33 | Alta | Caso límite / seguridad | RF-B-03 (último punto); RF-B-05; RF-B-06 | El contenido del reclutador se muestra en la landing sin regla de escape o sanitización. | Título y descripción son texto plano: el frontend escapa todo y el backend rechaza etiquetas HTML con `422`. Se permiten saltos de línea en la descripción. | Resuelto |
| F-34 | Alta | Caso límite / seguridad | RF-B-01 | No hay límite de intentos de login ni bloqueo temporal. | Cinco intentos fallidos por email más IP en 15 minutos; después, `429` con código estable y espera de 15 minutos. | Resuelto |
| F-35 | Media | Caso límite | RF-B-01 | No hay requisito para desactivar una cuenta de reclutador ni invalidar sus sesiones. | Fuera del MVP: la baja se gestiona con el script de cuentas. Queda declarado en "Fuera del alcance". | Resuelto |
| F-36 | Media | Caso límite | RF-B-01; RNF-BE-04 (8 h) | No se define qué pasa si la sesión caduca mientras se edita. | Aviso y redirección al login; el formulario se conserva en el navegador hasta un nuevo login. | Resuelto |
| F-37 | Media | Caso límite | RF-B-03, RF-B-04 | No hay control de concurrencia: gana el último guardado o se muestra conflicto. | Se acepta "gana el último guardado". No hay detección de conflicto en la edición concurrente; el 409 se reserva para transiciones ya aplicadas (F-42). | Resuelto |
| F-38 | Media | Caso límite | RF-B-02 ("datos semilla") | No se define si el script de semillas es idempotente. | El script es idempotente: hace upsert por clave natural; ejecutarlo dos veces no duplica ni borra datos. | Resuelto |
| F-39 | Media | Caso límite | RF-B-05 ("estado vacío en lugar de un error") | No se define el resultado si falla la base de datos. | Un fallo de base de datos devuelve `503` con código `service_unavailable`; la landing muestra error con reintento, nunca un estado vacío. | Resuelto |
| F-40 | Baja | Caso límite | RF-B-01 ("mensaje genérico") | El tiempo de respuesta puede revelar qué cuentas existen. | El login ejecuta igualmente una verificación de hash contra un hash ficticio cuando el email no existe, para igualar tiempos. | Resuelto |
| F-41 | Baja | Caso límite | RF-B-05, RF-B-06, panel | No se definen estados de carga ni de error de red. | Cada pantalla define estados de carga, vacío y error con reintento. | Resuelto |
| F-42 | Baja | Caso límite | RF-B-04 | No se define el doble clic o reenvío en "publicar" o "cerrar". | El botón se deshabilita mientras se procesa; si la transición ya se aplicó, el servidor responde `409` con código estable. | Resuelto |
| F-43 | Baja | Ambigüedad | RF-B-05 (D, "filtro por habilidad") | No se dice si el filtro por habilidad busca en obligatorias, deseables o ambas. | El filtro por habilidad busca tanto en requisitos obligatorios como en deseables. | Resuelto |

## Estado de las acciones

1. `docs/producto.md`: aplicado; se añadieron `Alcance` y `Fuera del alcance` (F-01).
2. `specs/000-mvp/rnf-backend.md`: aplicado; el ejemplo de RNF-BE-22 es `job_posting_not_found` (F-08).
3. `specs/000-mvp/rnf-frontend.md`: aplicado; RNF-FE-01 usa un test automático de paridad de claves (F-07).
4. `docs/constitution.md`: sin cambios; la decisión F-09 pasa a token opaco con hash, que cumple el principio V.
5. `specs/001-vacantes/plan.md` y `tasks.md`: no se generan en esta ronda; es el siguiente paso de la feature (F-04, F-11).
6. Reacomodo aplicado: `specs/` vive en la raíz del repo y este informe se movió a `specs/001-vacantes/archive/`.

## Notas

- Las decisiones se reflejan en `specs/001-vacantes/spec.md` (v0.3).
- No queda ningún hallazgo abierto: 43 de 43 resueltos.
- La spec v0.3 redacta los 60 criterios en EARS, con sujeto explícito y verbo `debe`.
- Los cambios en archivos compartidos se aplican en MR de docs, separado del código (constitución XII y AGENTS).
