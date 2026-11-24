# Spec 005 · Retroalimentación al candidato descartado (F6)

Versión 0.1 (borrador) · 24 de noviembre de 2026 · Aniel, revisa Raúl
Ruta en el repo: `specs/005-retroalimentacion/spec.md` (plan y tareas irán en `specs/005-retroalimentacion/backend/` y `specs/005-retroalimentacion/frontend/`)

Estado: **borrador**. Pasa a *aprobada* cuando los dos la aprueben en el MR (constitución I).

Esta spec describe **qué** hace F6 y **por qué**. El cómo (endpoints, esquemas, prompts, estructura de la plantilla) va en el plan.

## 1. Objetivo

Cero *ghosting*. Cuando la reclutadora descarta a un candidato, el sistema le propone un borrador de retroalimentación: agradecimiento, fortalezas con evidencia, brechas, motivo y una ruta de aprendizaje con recursos del catálogo. Ella lo revisa, lo edita si quiere y lo publica. El candidato lo lee en su enlace de seguimiento.

**Por qué:** un descarte sin explicación no le sirve de nada al candidato. Un descarte con brechas concretas y recursos para cubrirlas le dice qué mejorar. La revisión humana es obligatoria (constitución IV): el sistema propone, pero publica siempre una persona.

**Cubre:** RF-F6-02, RF-F6-03 y RF-F6-04 de `specs/000-mvp/rf.md`, y las filas de `rf.md` §10 dirigidas a F6: H-05, H-34 (spec 003 §6.4) y M-67 (spec 004 §14). RF-F6-01 (motivo del descarte) ya lo cubre la spec 002, y esta spec la continúa a partir del punto de extensión `on_application_rejected`.
**Pasos de la demo:** 6 (descarte con retroalimentación) y 7 (el candidato lee su retroalimentación).

## 2. Alcance

- Borrador generado al descartar, en el idioma preferido del candidato, a partir de los datos de F1 y F3.
- Redacción con un LLM real detrás de `LLMProvider`, con una plantilla bilingüe (`TemplateProvider`) de respaldo.
- Ruta de aprendizaje con los recursos del catálogo (RF-B-02).
- Validación de la salida del LLM: si trae enlaces o hechos que no están en los datos, se descarta.
- Avisos al reclutador cuando el borrador se ha generado sin datos de F1 o con la plantilla, y opción de regenerarlo mientras no esté publicado.
- Edición como texto libre, publicación irreversible y congelación del texto publicado.
- Vista de la retroalimentación publicada en el seguimiento del candidato.
- Aviso en el panel de los descartes sin publicar desde hace más de N días (H-05).

## 3. Fuera del alcance

Esto **no** se construye en la 005:

- Publicar la retroalimentación automáticamente, también por plazo vencido (constitución IV).
- Editar, retirar o despublicar una retroalimentación ya publicada.
- Regenerar el borrador después de publicarlo.
- Revertir un descarte o reabrir la postulación.
- Enviar la retroalimentación por correo, Telegram u otro canal (`rf.md` §5, `docs/decisions.md` 19 nov). El candidato la consulta en su enlace.
- Que el candidato responda, recurra o valore la retroalimentación.
- Historial de versiones del borrador o deshacer una regeneración.
- Traducir automáticamente el texto que edita el reclutador (constitución: el contenido de usuario no se traduce).
- Editar el catálogo de habilidades o sus recursos desde la interfaz.
- Validar los enlaces que el reclutador escribe a mano en el texto.
- RF-F3-05 (explicación del encaje con LLM). Sigue aplazado, aunque podrá reutilizar el `LLMProvider` de esta spec.
- Elegir o comparar varios proveedores LLM desde la interfaz.

## 4. Dependencias

| Spec | Qué usa la 005 |
|---|---|
| 001 | Catálogo de habilidades con sus 1 a 3 recursos `{title, url, language}` (RF-B-02); requisitos de la vacante |
| 002 | Descarte con motivos y nota interna (RF-F6-01), punto de extensión `on_application_rejected`, etapa visible para el candidato (`rejected` solo con la retroalimentación publicada), idioma preferido y enlace de seguimiento |
| 003 | Estado del análisis de F1 (`estado_analisis`) y nivel de evidencia por habilidad |
| 004 | Explicación por requisito de F3: cumplido con evidencia, parcial, sin evidencia o solo declarado |

## 5. Definiciones

- **Fortaleza:** habilidad relevante para la vacante con evidencia fuerte según F1 y F3.
- **Brecha:** requisito de la vacante que F3 marca como parcial o sin evidencia.
- **Solo declarado:** requisito cubierto únicamente por una habilidad que el candidato declaró, sin evidencia en el código. No es ni fortaleza ni brecha (RF-F6-02).
- **Borrador:** retroalimentación mientras `feedback_published_at` está vacío. Es editable y el candidato no lo ve.
- **Publicada:** retroalimentación con fecha de publicación. Es inmutable y la ve el candidato.

## 6. Requisitos funcionales (EARS)

Formato EARS: *ubicuo* ("El sistema debe…"), *por evento* ("Cuando…, el sistema debe…"), *por estado* ("Mientras…, el sistema debe…"), *no deseado* ("Si…, entonces el sistema debe…") y *opcional* ("Donde…, el sistema debe…").

### RF-F6-02 · Borrador de retroalimentación

**Por qué:** el reclutador no tiene que escribir desde cero cada descarte, y el contenido sale de datos verificados, no de la memoria ni del LLM.

- **RF-F6-02.1** · Cuando un reclutador descarta una postulación, el sistema debe generar un borrador de retroalimentación para esa postulación.
- **RF-F6-02.2** · El sistema debe redactar el borrador en el idioma preferido del candidato (`es` o `en`).
- **RF-F6-02.3** · El sistema debe incluir siempre en el borrador, sea cual sea el motivo del descarte, cinco partes: agradecimiento, fortalezas, brechas, motivo del descarte y ruta de aprendizaje.
- **RF-F6-02.4** · El sistema debe tomar las fortalezas, las brechas y el motivo solo de los datos de F1 y F3 y de los motivos elegidos al descartar. El LLM solo redacta.
- **RF-F6-02.5** · El sistema no debe presentar como fortaleza ni como brecha un requisito solo declarado. En su lugar, el borrador puede sugerir al candidato que publique evidencia de esa habilidad.
- **RF-F6-02.6** · Si un requisito no tiene evidencia, el borrador debe decir "sin evidencia" y nunca dar a entender que el candidato no tiene la habilidad (coherente con RF-F3-02).
- **RF-F6-02.7** · Si no hay fortalezas o no hay brechas, el borrador debe mantener esa parte con una frase que lo diga, en lugar de omitirla o inventar contenido.
- **RF-F6-02.8** · El sistema no debe incluir nunca en el borrador la nota interna del descarte.
- **RF-F6-02.9** · El sistema no debe enviar al LLM la nota interna, el email ni los usuarios de GitHub o GitLab del candidato.
- **RF-F6-02.10** · Si generar el borrador falla, entonces el descarte debe quedar hecho igualmente. El fallo del borrador no deshace ni bloquea el descarte.

#### Respaldo y validación del LLM

**Por qué:** el LLM puede fallar, tardar o inventar. El candidato nunca debe recibir un enlace o un hecho que no salga de los datos.

- **RF-F6-02.11** · Donde haya un proveedor LLM configurado, el sistema debe usarlo para redactar el borrador.
- **RF-F6-02.12** · Si no hay un LLM configurado, el LLM devuelve un error o no responde dentro del tiempo máximo configurado, entonces el sistema debe generar el borrador con la plantilla bilingüe.
- **RF-F6-02.13** · Si el texto del LLM contiene una URL que no está en los recursos del catálogo seleccionados para ese borrador, entonces el sistema debe descartar ese texto y usar la plantilla.
- **RF-F6-02.14** · Si el texto del LLM nombra como fortaleza o como brecha una habilidad que no está en los datos de entrada, o cambia el motivo del descarte, entonces el sistema debe descartar ese texto y usar la plantilla.
- **RF-F6-02.15** · Cuando el borrador se genera con la plantilla en lugar del LLM, el sistema debe avisar al reclutador en el detalle de la postulación y decirle por qué (sin LLM, error, tiempo agotado o salida rechazada).

#### Análisis de F1 incompleto (H-34)

**Por qué:** que no haya análisis no significa que no haya evidencia. Presentar todos los requisitos como brechas sería falso y dañino.

- **RF-F6-02.16** · Si el análisis de F1 está fallido o pendiente en el momento del descarte, entonces el sistema debe generar el borrador sin datos de F1 y avisar de ello al reclutador en el detalle de la postulación.
- **RF-F6-02.17** · Mientras un borrador esté generado sin datos de F1, el sistema no debe presentar los requisitos como brechas por falta de evidencia. La ruta de aprendizaje debe ofrecer los recursos de los requisitos de la vacante como recursos del puesto, no como brechas del candidato.

#### Regeneración

- **RF-F6-02.18** · Mientras la retroalimentación no esté publicada, el sistema debe permitir al reclutador regenerar el borrador con los datos actuales de F1 y F3.
- **RF-F6-02.19** · Cuando el reclutador pide regenerar un borrador que ha editado, el sistema debe pedirle confirmación y avisarle de que sus cambios se perderán.
- **RF-F6-02.20** · El sistema no debe regenerar un borrador de forma automática, ni cuando termina un análisis de F1 relanzado ni cuando se recalcula el matching. Solo lo regenera el reclutador.

### RF-F6-03 · Ruta de aprendizaje

**Por qué:** una brecha sin un camino para cubrirla solo desanima. Los recursos salen de un catálogo revisado para que no haya enlaces inventados ni rotos.

- **RF-F6-03.1** · El sistema debe incluir en el borrador, por cada brecha, los recursos de aprendizaje que el catálogo tiene para esa habilidad (título y URL).
- **RF-F6-03.2** · El sistema debe tomar todos los enlaces de la ruta del catálogo (RF-B-02). Ni el LLM ni la plantilla pueden añadir otros.
- **RF-F6-03.3** · Donde una habilidad tenga recursos en el idioma del candidato y en otro, el sistema debe mostrar primero los del idioma del candidato.
- **RF-F6-03.4** · Si no hay brechas, entonces la ruta de aprendizaje debe decirlo en una frase, sin enlaces.

### RF-F6-04 · Revisión y publicación

**Por qué:** ninguna retroalimentación llega al candidato sin que un reclutador la apruebe (constitución IV). Una vez publicada, no cambia: el candidato tiene que poder fiarse de lo que leyó.

- **RF-F6-04.1** · Mientras la retroalimentación no esté publicada, el sistema debe permitir al reclutador editarla como un único texto libre.
- **RF-F6-04.2** · Si el reclutador guarda o publica un texto vacío (o solo con espacios) o un texto que supera el límite máximo de longitud, entonces el sistema debe rechazarlo con un error que lo explique y conservar el texto anterior.
- **RF-F6-04.3** · Mientras la retroalimentación no esté publicada, el sistema no debe mostrársela al candidato, que sigue viendo la etapa "en revisión".
- **RF-F6-04.4** · Cuando el reclutador publica la retroalimentación, el sistema debe guardar la fecha de publicación y hacerla visible en el enlace de seguimiento del candidato.
- **RF-F6-04.5** · Antes de publicar, el sistema debe pedir confirmación al reclutador y avisarle de que, una vez publicada, la retroalimentación no se podrá editar.
- **RF-F6-04.6** · Si alguien intenta editar, regenerar o volver a publicar una retroalimentación ya publicada, entonces el sistema debe rechazar la operación sin cambiar el texto ni la fecha.
- **RF-F6-04.7** · Cuando se publica la retroalimentación, el sistema debe congelar el texto publicado. Los recálculos posteriores del matching (spec 004 §7.4), los análisis relanzados de F1 y los cambios en el catálogo no deben modificarlo (M-67).
- **RF-F6-04.8** · Cuando el candidato abre su enlace de seguimiento de una postulación con retroalimentación publicada, el sistema debe mostrarle la etapa "descartada", el texto publicado y su fecha.
- **RF-F6-04.9** · El sistema debe mostrar al candidato el texto tal como lo publicó el reclutador, sin traducirlo.
- **RF-F6-04.10** · El sistema no debe mostrar nunca al candidato la nota interna, los avisos internos del borrador, la puntuación ni el origen del texto (LLM o plantilla).
- **RF-F6-04.11** · Solo un reclutador autenticado puede ver, editar, regenerar o publicar el borrador.

### RF-F6-05 · Descartes sin publicar (H-05)

**Por qué:** si nadie publica, el candidato ve "en revisión" para siempre y es *ghosting* encubierto. Se mitiga recordándoselo al reclutador, nunca publicando sola (constitución IV).

- **RF-F6-05.1** · Mientras una postulación descartada tenga la retroalimentación sin publicar desde hace más de N días desde el descarte, el sistema debe marcarla en el panel del reclutador como pendiente de publicar.
- **RF-F6-05.2** · El sistema debe tomar N de la configuración, con 3 días por defecto.
- **RF-F6-05.3** · El sistema debe permitir al reclutador filtrar las postulaciones de una vacante para ver solo los descartes con la retroalimentación sin publicar.
- **RF-F6-05.4** · El sistema no debe publicar ni modificar una retroalimentación por haber superado el plazo.

### Requisitos transversales

- **RF-F6-T.1** · El sistema debe tener la plantilla de respaldo y todos los textos que genera en los dos idiomas (constitución, bilingüismo).
- **RF-F6-T.2** · El sistema debe poder probar toda la lógica de F6 sin red, sustituyendo el LLM por un doble de prueba (constitución).
- **RF-F6-T.3** · El sistema no debe escribir en los logs el texto de la retroalimentación ni la nota interna. Solo puede registrar el identificador de la postulación, el origen del borrador y el motivo del respaldo.

## 7. Casos límite y su comportamiento esperado

| Caso | Comportamiento | RF |
|---|---|---|
| El motivo es solo "vacante cubierta" u "otro" | El borrador sigue teniendo las cinco partes | RF-F6-02.3 |
| El candidato cumple todos los requisitos con evidencia | Brechas y ruta con una frase que dice que no hay | RF-F6-02.7, RF-F6-03.4 |
| Todo es solo declarado | Sin fortalezas ni brechas por evidencia; sugiere publicar evidencia | RF-F6-02.5 |
| Análisis de F1 pendiente o fallido al descartar | Borrador sin F1, aviso y opción de regenerar | RF-F6-02.16 a .18 |
| El análisis termina después del descarte | El borrador no cambia solo; el reclutador puede regenerarlo | RF-F6-02.20 |
| El LLM tarda, falla o inventa una URL o una habilidad | Plantilla y aviso con el motivo | RF-F6-02.12 a .15 |
| El reclutador vacía el texto | Se rechaza y se conserva el anterior | RF-F6-04.2 |
| El reclutador añade un enlace propio | Se acepta: es contenido humano y responsabilidad suya | §3 |
| Doble clic en publicar o dos pestañas | Solo vale la primera publicación; la segunda se rechaza | RF-F6-04.6 |
| Recálculo del matching tras publicar | El texto publicado no cambia | RF-F6-04.7 |
| Nadie publica en N días | Marca de pendiente en el panel; nunca se publica sola | RF-F6-05 |

## 8. Decisiones de esta ronda

| # | Pregunta | Decisión |
|---|---|---|
| D-01 | ¿Entra un LLM real en la 005? | Sí, detrás de `LLMProvider`, con la plantilla bilingüe de respaldo |
| D-02 | ¿Qué pasa si F1 está incompleto o el LLM falla al descartar? (H-34) | Se genera el borrador igualmente, se avisa al reclutador y este puede regenerarlo mientras no esté publicado. Regenerar sustituye sus ediciones tras confirmarlo |
| D-03 | ¿Qué contiene el borrador si el motivo no tiene que ver con las habilidades? | Siempre las cinco partes, sea cual sea el motivo |
| D-04 | ¿Cómo se edita y qué se congela? (M-67) | Un único texto libre, no vacío y con límite de longitud. Al publicar se congelan el texto y la fecha |
| D-05 | ¿Cómo se mitigan los borradores olvidados? (H-05) | Marca y filtro en el panel tras N días (3 por defecto). Nunca se publica sola |
| D-06 | ¿Qué pasa con las URLs ajenas al catálogo? | Si vienen del LLM, se descarta su texto y se usa la plantilla. Si las escribe el reclutador, se aceptan |
| D-07 | Derivada de D-02: ¿brechas sin datos de F1? | No se presentan. La ruta ofrece los recursos del puesto (RF-F6-02.17) |

**Pendiente para el plan:** el valor del límite de longitud del texto y del tiempo máximo de espera del LLM. Los dos son configurables y no cambian el comportamiento descrito.

## 9. Cambios en documentos compartidos (MR de docs)

- `rf.md` §10: cerrar las filas de RF-F6-02 (H-34), RF-F6-04 (H-05) y la de M-67 de la spec 004, con referencia a esta spec.
- `rf.md` §4.4: añadir RF-F6-05 (aviso de los descartes sin publicar) como imprescindible derivado de H-05.

## 10. Criterios de finalización

La spec 005 está terminada cuando:

1. Esta spec está **aprobada** por Aniel y Raúl en el MR (constitución I).
2. Cada requisito RF-F6-02.x a RF-F6-05.x y RF-F6-T.x tiene al menos un criterio de aceptación `CA-F6-XX-NN` en el plan y un test que lleva su id en el nombre o en el docstring.
3. Toda la suite de F6 pasa **sin red**, con el LLM sustituido por un doble de prueba que cubre éxito, error, tiempo agotado, URL inventada y habilidad inventada.
4. Los pasos 6 y 7 de la demo funcionan de principio a fin en los dos idiomas: descartar, revisar el borrador, editarlo, publicarlo y leerlo desde el enlace de seguimiento.
5. La demo funciona también **sin LLM configurado**, solo con la plantilla.
6. Antes de publicar, el candidato ve "en revisión"; después, "descartada" con el texto y la fecha (comprobado contra `candidate_visible_stage` de la spec 002).
7. Ningún test ni revisión encuentra en lo que ve el candidato la nota interna, una URL ajena al catálogo generada por el sistema o un texto distinto del publicado.
8. Se han aplicado los cambios de §9 en los documentos compartidos.
9. La checklist de `docs/checklist-entrega.md` aplicable a la feature está en verde.
