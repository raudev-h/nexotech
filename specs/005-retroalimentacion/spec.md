# Spec 005 · Retroalimentación al candidato descartado (F6)

Versión 0.3 (borrador) · 24 de noviembre de 2026 · Aniel, revisa Raúl
Cambios de la v0.3 (Raúl, desde el plan de backend): los estados de F3 son los de la 004 v0.3 (Q-09: todas las detecciones, verificadas o no), así que desaparece "sin evidencia verificada"; D-01 pasa a un proveedor compatible con la API de OpenAI elegido por configuración.
Ruta en el repo: `specs/005-retroalimentacion/spec.md` (plan y tareas irán en `specs/005-retroalimentacion/backend/` y `specs/005-retroalimentacion/frontend/`)

Estado: **borrador**. Pasa a *aprobada* cuando los dos la aprueben en el MR (constitución I).
Revisión QA: `specs/005-retroalimentacion/archive/findings-r1.md` (42 hallazgos, R-01 a R-42; decisiones aplicadas en esta versión).

Esta spec describe **qué** hace F6 y **por qué**, con sus criterios de aceptación (§11). El cómo (rutas exactas, esquemas, prompts, estructura interna de la plantilla, integración con el proveedor LLM) va en el plan.

## 1. Objetivo

Cero *ghosting*. Cuando la reclutadora descarta a un candidato, el sistema le propone un borrador de retroalimentación: agradecimiento, fortalezas con evidencia, brechas, motivo y una ruta de aprendizaje con recursos del catálogo. Ella lo revisa, lo edita si quiere y lo publica. El candidato lo lee en su enlace de seguimiento.

**Por qué:** un descarte sin explicación no le sirve de nada al candidato. Un descarte con brechas concretas y recursos para cubrirlas le dice qué mejorar. La revisión humana es obligatoria (constitución IV): el sistema propone, pero publica siempre una persona.

**Cubre:** RF-F6-02, RF-F6-03 y RF-F6-04 de `specs/000-mvp/rf.md`, el nuevo RF-F6-05 (derivado de H-05) y las filas de `rf.md` §10 dirigidas a F6: RF-B-08 (campo `feedback` en el seguimiento, spec 002 §6.1, H-08), RF-F6-02 (rellenar `on_application_rejected`, spec 002 §3), H-34 (spec 003 §6.4), H-05 y M-67 (spec 004, findings-r2) (R-31). RF-F6-01 (motivo del descarte) ya lo cubre la spec 002, y esta spec la continúa a partir del punto de extensión `on_application_rejected`.
**Pasos de la demo:** 6 (descarte con retroalimentación) y 7 (el candidato lee su retroalimentación).

## 2. Alcance

- Borrador generado al descartar, dentro de la misma petición, en el idioma preferido del candidato, a partir de los datos de F1 y F3.
- Borrador **montado por el sistema**: las listas de fortalezas, brechas, motivos y recursos salen de los datos; el LLM solo redacta la prosa que las acompaña (R-09).
- Redacción con un LLM real (compatible con la API de OpenAI; DeepSeek previsto, D-01) detrás de `LLMProvider`, con una plantilla bilingüe (`TemplateProvider`) de respaldo.
- Ruta de aprendizaje con los recursos del catálogo (RF-B-02).
- Validación de la prosa del LLM: si trae una URL, nombra una habilidad ajena a sus datos, no respeta el formato o desborda el límite, se descarta.
- Avisos al reclutador sobre la última generación (plantilla y motivo, sin datos de F1, ruta acortada), y opción de generar o regenerar el borrador mientras no esté publicado.
- Edición como texto plano, publicación irreversible y congelación del texto publicado.
- Vista de la retroalimentación publicada en el seguimiento del candidato.
- Marca de "pendiente de publicar" en el listado y en el detalle de los descartes sin publicar desde hace más de N días (H-05).

## 3. Fuera del alcance

Esto **no** se construye en la 005:

- Publicar la retroalimentación automáticamente, también por plazo vencido (constitución IV).
- Editar, retirar o despublicar una retroalimentación ya publicada.
- Regenerar el borrador después de publicarlo.
- Revertir un descarte o reabrir la postulación.
- Enviar la retroalimentación por correo, Telegram u otro canal (`rf.md` §5, `docs/decisions.md` 19 nov). El candidato la consulta en su enlace.
- Que el candidato responda, recurra o valore la retroalimentación.
- Historial de versiones del borrador, deshacer una regeneración o control de versiones optimista entre ediciones (R-08).
- Traducir automáticamente el texto que edita el reclutador (constitución IX: el contenido de usuario no se traduce).
- Formato enriquecido (Markdown, HTML) en el texto de la retroalimentación (R-24).
- Editar el catálogo de habilidades o sus recursos desde la interfaz.
- Validar los enlaces que el reclutador escribe a mano en el texto.
- Filtrar el listado por "pendientes de publicar" (R-04). Solo hay marca.
- Avisar de la incoherencia entre el motivo elegido y los datos de F3 (R-18).
- RF-F3-05 (explicación del encaje con LLM). Sigue aplazado, aunque podrá reutilizar el `LLMProvider` de esta spec.
- Elegir o comparar varios proveedores LLM desde la interfaz.

## 4. Dependencias

| Spec | Qué usa la 005 |
|---|---|
| 001 | Catálogo de habilidades con sus 1 a 3 recursos `{title, url, language}` (RF-B-02); requisitos de la vacante (máximo 20, obligatorios y deseables); autorización: todo reclutador autenticado gestiona todas las vacantes (Q1) |
| 002 | Descarte con motivos y nota interna (RF-F6-01), punto de extensión `on_application_rejected`, etapa visible para el candidato (`candidate_visible_stage`: `rejected` solo con la retroalimentación publicada), idioma preferido y enlace de seguimiento. **Cambio:** `/reject` fija además `rejected_at` (§9) |
| 003 | Estado del análisis de F1 (`analysis_status`), detecciones por cuenta y su propiedad (`OwnershipStatus`) |
| 004 | Explicación por requisito de F3 (`met` / `partial` / `declared` / `no_evidence`, calculada con `evidence_level` sobre todas las detecciones, verificadas o no: spec 004 v0.3, Q-09), con `repository_count` y `last_activity_at` |

## 5. Definiciones

Todas se calculan sobre los requisitos de la vacante y la explicación de F3 (R-11, R-12). Las habilidades que la vacante no pide no aparecen en el borrador.

- **Fortaleza:** requisito con estado `met` en F3.
- **Brecha:** requisito con estado `partial` o `no_evidence` en F3. Entran obligatorios y deseables, señalados como tales (R-17).
- **Solo declarado:** requisito con estado `declared` en F3. No es ni fortaleza ni brecha (RF-F6-02).
- **Orden:** en fortalezas, brechas y ruta, primero los obligatorios y luego los deseables; dentro de cada grupo, en el orden en que la API de la 001 devuelve los requisitos de la vacante.
- **Sin datos de F1:** el análisis está `pending`, `running` o `failed` en el momento de generar. `not_applicable` (sin cuentas) **no** cuenta: se genera de forma normal, porque sus brechas son ciertas (R-14).
- **Entrada del LLM:** la lista blanca de §6.1. Nada fuera de ella llega al LLM.
- **Borrador:** retroalimentación mientras `feedback_published_at` está vacío. Es editable y el candidato no lo ve.
- **Borrador editado:** borrador en el que el reclutador ha guardado un texto distinto del vigente (`feedback_edited = true`). Vuelve a `false` al regenerar (R-28).
- **Publicada:** retroalimentación con fecha de publicación. Es inmutable y la ve el candidato.
- **Pendiente de publicar:** postulación `rejected`, sin `feedback_published_at`, con `rejected_at` y con `now − rejected_at > N × 24 h` (reloj de la base) (R-30).

## 6. Requisitos funcionales (EARS)

Formato EARS: *ubicuo* ("El sistema debe…"), *por evento* ("Cuando…, el sistema debe…"), *por estado* ("Mientras…, el sistema debe…"), *no deseado* ("Si…, entonces el sistema debe…") y *opcional* ("Donde…, el sistema debe…").

### 6.1 Estructura del borrador y entrada del LLM

El borrador tiene siempre cinco partes en este orden. El sistema monta las listas; la prosa la redacta el LLM o la plantilla (R-09).

| Parte | La monta el sistema | Prosa (LLM o plantilla) |
|---|---|---|
| 1. Agradecimiento | — | Agradecimiento |
| 2. Fortalezas | Requisitos `met` (nombre del catálogo, obligatorio/deseable), o la frase fija de "no hay" / "no se pudo analizar" | Introducción |
| 3. Brechas | Requisitos `partial` (con nº de repos y última actividad) y `no_evidence` ("sin evidencia"), o la frase fija | Introducción |
| 4. Motivo | Una frase fija por motivo, en el orden del enum (`missing_required_skills`, `seniority_mismatch`, `position_filled`, `other`) | — |
| 5. Ruta de aprendizaje | Recursos del catálogo por brecha (o del puesto sin F1), la sugerencia de publicar evidencia de lo solo declarado, o la frase fija de "no hay brechas" | Introducción o cierre |

**Lista blanca de la entrada del LLM** (R-02, R-03, R-10, R-33): idioma de redacción; título y nivel de la vacante; por requisito, el nombre de catálogo de la habilidad, si es obligatorio o deseable, el estado de F3, `repository_count` y `last_activity_at`; los motivos como valores del enum; y si el borrador va sin datos de F1. **Nunca**: nombre, email, usuarios de GitHub/GitLab, nombres de repos, rutas de archivo, URLs, puntuación, descripción de la vacante, nota interna ni ningún otro texto libre.

**Salida del LLM:** un JSON con un texto breve por cada parte con prosa (agradecimiento, introducción de fortalezas, introducción de brechas, introducción o cierre de la ruta).

### RF-F6-02 · Borrador de retroalimentación

**Por qué:** el reclutador no tiene que escribir desde cero cada descarte, y el contenido sale de datos verificados, no de la memoria ni del LLM.

- **RF-F6-02.1** · Cuando un reclutador descarta una postulación, el sistema debe generar el borrador en la misma petición, después del commit del descarte (`on_application_rejected`), y devolverlo en la respuesta de `/reject` (R-22).
- **RF-F6-02.2** · El sistema debe redactar el borrador en el idioma preferido del candidato (`es` o `en`).
- **RF-F6-02.3** · El sistema debe incluir siempre en el borrador, sea cual sea el motivo del descarte, las cinco partes de §6.1, en ese orden.
- **RF-F6-02.4** · El sistema debe montar las fortalezas, las brechas, el motivo y los recursos solo a partir de los datos de F1 y F3 y de los motivos elegidos al descartar. El LLM solo redacta la prosa de §6.1.
- **RF-F6-02.5** · El sistema no debe presentar como fortaleza ni como brecha un requisito solo declarado. En su lugar, la ruta de aprendizaje debe sugerir al candidato que publique evidencia de esa habilidad.
- **RF-F6-02.6** · El sistema debe redactar una brecha `no_evidence` como "sin evidencia" y nunca como que el candidato no tiene la habilidad (constitución IV, RF-F3-02).
- **RF-F6-02.7** · Si no hay fortalezas o no hay brechas, el sistema debe mantener esa parte con una frase fija que lo diga, en lugar de omitirla o inventar contenido.
- **RF-F6-02.8** · El sistema no debe incluir nunca en el borrador la nota interna del descarte.
- **RF-F6-02.9** · El sistema debe enviar al LLM solo los datos de la lista blanca de §6.1.
- **RF-F6-02.10** · Si generar el borrador falla del todo (ni LLM ni plantilla), entonces el descarte debe quedar hecho igualmente, `/reject` debe responder `200`, `feedback_text` debe quedar vacío y el detalle debe mostrar "No se pudo generar el borrador" con la acción **Generar** (R-07).
- **RF-F6-02.11** · Donde el reclutador escriba un texto en un borrador vacío, el sistema debe aceptarlo como cualquier edición (RF-F6-04.1).
- **RF-F6-02.12** · El sistema debe redactar cada parte de la plantilla y las frases fijas en los dos idiomas, sin el nombre del candidato y sin datos que no estén en §6.1.
- **RF-F6-02.13** · El sistema debe dar a cada motivo una frase fija y neutra. `other` lleva una frase genérica. El sistema no comprueba si el motivo es coherente con los datos de F3: lo revisa el reclutador (R-18, R-19).

#### Respaldo y validación del LLM

**Por qué:** el LLM puede fallar, tardar o inventar. El candidato nunca debe recibir un enlace o un hecho que no salga de los datos.

- **RF-F6-02.14** · Donde haya un proveedor LLM configurado, el sistema debe usarlo para redactar la prosa del borrador.
- **RF-F6-02.15** · Si no hay un LLM configurado, el LLM devuelve un error o no responde en el tiempo de RNF-BE-14 (15 s), entonces el sistema debe usar la plantilla bilingüe (R-21).
- **RF-F6-02.16** · Si la salida del LLM no es un JSON válido con todas las partes de prosa, alguna parte de prosa contiene una URL, nombra una habilidad del catálogo (por nombre o alias) que no está en su entrada o el borrador resultante supera los 8 000 caracteres, entonces el sistema debe descartar toda la prosa del LLM y usar la plantilla (R-09, R-20).
- **RF-F6-02.17** · Cuando el borrador se genera con la plantilla en lugar del LLM, el sistema debe guardar el motivo (`no_llm_configured`, `llm_error`, `llm_timeout` u `output_rejected`) y avisar al reclutador en el detalle. `output_rejected` no detalla qué regla falló; eso va solo al log (R-27).

#### Análisis de F1 incompleto (H-34)

**Por qué:** que no haya análisis no significa que no haya evidencia. Presentar todos los requisitos como brechas sería falso y dañino.

- **RF-F6-02.18** · Si al generar no hay datos de F1 (§5), entonces el sistema debe generar el borrador sin ellos, marcarlo (`feedback_generated_without_analysis`) y avisar al reclutador en el detalle.
- **RF-F6-02.19** · Mientras un borrador esté generado sin datos de F1, el sistema debe redactar fortalezas y brechas con la frase fija "no se pudo analizar el código", citar los requisitos solo declarados como "declarados", y ofrecer en la ruta los recursos de los **requisitos obligatorios** de la vacante como recursos del puesto, no como brechas del candidato (R-16).

#### Generación y regeneración

- **RF-F6-02.20** · Mientras la retroalimentación no esté publicada, el sistema debe permitir al reclutador generar o regenerar el borrador con los datos actuales de F1 y F3 (la misma operación sirve para un borrador vacío).
- **RF-F6-02.21** · Si el reclutador pide regenerar un borrador editado sin confirmar que descarta sus cambios, entonces la API debe responder `409 feedback_has_edits` sin tocar el texto. La interfaz pide confirmación y repite la petición confirmando (R-28).
- **RF-F6-02.22** · El sistema no debe regenerar un borrador de forma automática, ni cuando termina un análisis de F1 relanzado ni cuando se recalcula el matching. Solo lo regenera el reclutador.
- **RF-F6-02.23** · El sistema debe llamar al LLM fuera de cualquier transacción y, al guardar el resultado, bloquear la fila (`SELECT … FOR UPDATE`) y comprobar de nuevo que la retroalimentación no está publicada. Si ya lo está, debe descartar el resultado y responder `409 feedback_already_published` (R-08).

### RF-F6-03 · Ruta de aprendizaje

**Por qué:** una brecha sin un camino para cubrirla solo desanima. Los recursos salen de un catálogo revisado para que no haya enlaces inventados ni rotos.

- **RF-F6-03.1** · El sistema debe incluir en la ruta, por cada brecha y en el orden de §5, los recursos que el catálogo tiene para esa habilidad (título y URL).
- **RF-F6-03.2** · El sistema debe tomar todos los enlaces de la ruta del catálogo (RF-B-02). Ni el LLM ni la plantilla pueden añadir otros.
- **RF-F6-03.3** · Donde una habilidad tenga recursos en el idioma del candidato y en otro, el sistema debe mostrar primero los del idioma del candidato. Los recursos en el otro idioma se incluyen igualmente, marcados con su idioma (`ES`/`EN`) (R-35).
- **RF-F6-03.4** · Si no hay brechas, entonces la ruta de aprendizaje debe decirlo en una frase, sin enlaces (salvo la sugerencia de RF-F6-02.5, que no lleva enlace).
- **RF-F6-03.5** · Si el borrador montado con la plantilla supera los 8 000 caracteres, entonces el sistema debe acortar la ruta: primero, un solo recurso por habilidad (el del idioma del candidato si lo hay); después, sin recursos para las brechas deseables. Debe marcarlo (`feedback_learning_path_shortened`) y avisar al reclutador (R-25).

### RF-F6-04 · Revisión y publicación

**Por qué:** ninguna retroalimentación llega al candidato sin que un reclutador la apruebe (constitución IV). Una vez publicada, no cambia: el candidato tiene que poder fiarse de lo que leyó.

- **RF-F6-04.1** · Mientras la retroalimentación no esté publicada, el sistema debe permitir al reclutador editarla como un único texto plano, con saltos de línea.
- **RF-F6-04.2** · Si el reclutador guarda o publica un texto vacío (o solo con espacios), de más de 8 000 caracteres, con HTML o con el carácter nulo, entonces el sistema debe rechazarlo (`422 validation_error` o `422 html_not_allowed`) y conservar el texto anterior (R-24, R-25).
- **RF-F6-04.3** · Mientras la retroalimentación no esté publicada, el sistema no debe mostrársela al candidato, que ve `in_review` según `candidate_visible_stage` de la spec 002 (R-34).
- **RF-F6-04.4** · Cuando el reclutador publica, el sistema debe validar, guardar y publicar en una sola transacción **el texto enviado en la petición**, guardar la fecha de publicación y hacerla visible en el enlace de seguimiento (R-26).
- **RF-F6-04.5** · Antes de publicar, la interfaz debe pedir confirmación al reclutador y avisarle de que, una vez publicada, la retroalimentación no se podrá editar.
- **RF-F6-04.6** · Si alguien intenta editar, generar, regenerar o volver a publicar una retroalimentación ya publicada, entonces la API debe responder `409 feedback_already_published` sin cambiar el texto ni la fecha. Si la postulación no está `rejected`, debe responder `409 application_not_rejected`.
- **RF-F6-04.7** · Cuando se publica la retroalimentación, el sistema debe congelar el texto publicado. Los recálculos posteriores del matching (spec 004 §7.4), los análisis relanzados de F1 y los cambios en el catálogo no deben modificarlo (M-67).
- **RF-F6-04.8** · Cuando el candidato abre su enlace de seguimiento de una postulación con retroalimentación publicada, el sistema debe mostrarle la etapa "descartada", el texto publicado y su fecha (sin hora, con `Intl` según el idioma activo de la interfaz) (R-38).
- **RF-F6-04.9** · El sistema debe mostrar al candidato el texto tal como lo publicó el reclutador, sin traducirlo, con los saltos de línea. Solo las URLs `http`/`https` se convierten en enlaces (`rel="noopener noreferrer"`); cualquier otro esquema se muestra como texto (R-24).
- **RF-F6-04.10** · El sistema no debe mostrar nunca al candidato la nota interna, los avisos del borrador, la puntuación ni el origen del texto (LLM o plantilla). En el seguimiento, `feedback` solo lleva `text` y `published_at`, y es `null` mientras no esté publicada.
- **RF-F6-04.11** · Solo un reclutador autenticado puede ver, editar, generar, regenerar o publicar el borrador; cualquiera de ellos, no solo quien descartó (spec 001, Q1) (R-37).
- **RF-F6-04.12** · Los avisos del borrador describen la última generación: deben seguir tras editar, cambiar al regenerar y ocultarse en la interfaz tras publicar (R-27).

### RF-F6-05 · Descartes sin publicar (H-05)

**Por qué:** si nadie publica, el candidato ve "en revisión" para siempre y es *ghosting* encubierto. Se mitiga recordándoselo al reclutador, nunca publicando sola (constitución IV).

- **RF-F6-05.1** · Mientras una postulación esté pendiente de publicar (§5), el sistema debe marcarla como tal en su fila del listado de postulaciones de la vacante y en su detalle, también si la vacante está cerrada. La API lo expone como `feedback_overdue` (R-29).
- **RF-F6-05.2** · El sistema debe tomar N de `FEEDBACK_OVERDUE_DAYS` (entero ≥ 1, 3 por defecto). Un valor fuera de rango o no entero debe dar `RuntimeError` al primer uso, como las variables de la 004 (R-30).
- **RF-F6-05.3** · Si una postulación descartada no tiene `rejected_at` (dato anterior a la migración sin rellenar), entonces el sistema no debe marcarla.
- **RF-F6-05.4** · El sistema no debe publicar ni modificar una retroalimentación por haber superado el plazo.

### Requisitos transversales

- **RF-F6-T.1** · El sistema debe tener la plantilla de respaldo, las frases fijas y todos los textos que genera en los dos idiomas (constitución IX).
- **RF-F6-T.2** · El sistema debe poder probar toda la lógica de F6 sin red, sustituyendo el LLM por un doble de prueba (constitución VII).
- **RF-F6-T.3** · El sistema no debe escribir en los logs el texto de la retroalimentación, la prosa del LLM, la nota interna, el prompt ni el mensaje o cuerpo de un error del proveedor. Solo puede registrar el identificador de la postulación, el origen del borrador, el motivo del respaldo, la regla de validación que falló y un código de error estable (p. ej. `llm_http_error`) (R-41).
- **RF-F6-T.4** · `TemplateProvider` debe ser determinista: la misma entrada da siempre el mismo texto (R-42).

### Datos que añade la 005

Columnas nuevas en `applications`, en una migración compatible con la versión anterior (constitución VII), **sin `CHECK`**, para que el código anterior pueda seguir escribiendo (patrón de la 003) (R-05, R-06):

| Columna | Tipo | Regla |
|---|---|---|
| `rejected_at` | timestamptz | La fija `/reject` (cambio en la 002). La migración la rellena con `updated_at` en las postulaciones ya descartadas |
| `feedback_source` | varchar | `llm` / `template`; `NULL` si no se ha generado |
| `feedback_fallback_reason` | varchar | `no_llm_configured` / `llm_error` / `llm_timeout` / `output_rejected`; solo con `template` |
| `feedback_generated_without_analysis` | bool | NN, `false` |
| `feedback_learning_path_shortened` | bool | NN, `false` |
| `feedback_generated_at` | timestamptz | Fecha de la última generación |
| `feedback_edited` | bool | NN, `false` |

## 7. Casos límite y su comportamiento esperado

| Caso | Comportamiento | RF |
|---|---|---|
| El motivo es solo "vacante cubierta" u "otro" | El borrador sigue teniendo las cinco partes; "otro" lleva una frase genérica | RF-F6-02.3, .13 |
| Motivo `missing_required_skills` con todos los obligatorios `met` | Se genera igual; lo revisa el reclutador | RF-F6-02.13 |
| El candidato cumple todos los requisitos con evidencia | Brechas y ruta con una frase que dice que no hay | RF-F6-02.7, RF-F6-03.4 |
| Todo es solo declarado | Sin fortalezas ni brechas; la ruta sugiere publicar evidencia | RF-F6-02.5 |
| Código detectado en una cuenta sin verificar | Cuenta como evidencia, igual que en F3 (spec 004 v0.3, Q-09): el borrador coincide con el encaje del panel y con el perfil del seguimiento | §4 |
| Análisis `pending`, `running` o `failed` al generar | Borrador sin F1, aviso y opción de regenerar | RF-F6-02.18 a .20 |
| Candidato sin cuentas (`not_applicable`) | Generación normal | §5 |
| El análisis termina después del descarte | El borrador no cambia solo; el reclutador puede regenerarlo | RF-F6-02.22 |
| El LLM tarda, falla, devuelve JSON inválido, una URL o una habilidad ajena | Plantilla y aviso con el motivo | RF-F6-02.15 a .17 |
| Falla también la plantilla | Descarte hecho, borrador vacío, "No se pudo generar" y botón Generar | RF-F6-02.10 |
| 20 requisitos con 3 recursos y el texto supera 8 000 caracteres | Ruta acortada y aviso | RF-F6-03.5 |
| El reclutador vacía el texto o pega HTML | Se rechaza y se conserva el anterior | RF-F6-04.2 |
| El reclutador añade un enlace propio | Se acepta: es contenido humano y responsabilidad suya. Solo `http`/`https` se enlaza | §3, RF-F6-04.9 |
| Un recurso se retira del catálogo tras generar el borrador | Puede publicarse igual: lo revisa el reclutador (R-36) | RF-F6-04.7 |
| Regenerar un borrador editado | `409 feedback_has_edits` hasta que se confirma | RF-F6-02.21 |
| Doble clic en publicar o dos pestañas | Solo vale la primera; la segunda da `409 feedback_already_published` | RF-F6-04.6 |
| Regeneración en curso mientras otra pestaña publica | La regeneración se descarta con `409`; el texto publicado no cambia | RF-F6-02.23 |
| Dos ediciones a la vez | Gana la última que se guarda (sin versión, §3) | RF-F6-02.23 |
| Recálculo del matching tras publicar | El texto publicado no cambia | RF-F6-04.7 |
| Nadie publica en N días | Marca de pendiente en el listado y el detalle; nunca se publica sola | RF-F6-05 |

## 8. Decisiones

| # | Pregunta | Decisión |
|---|---|---|
| D-01 | ¿Entra un LLM real en la 005? | Sí, un proveedor **compatible con la API de OpenAI** detrás de `LLMProvider`, elegido por configuración (URL, modelo y clave), con la plantilla bilingüe de respaldo. Previsto: **DeepSeek**; de emergencia, los modelos gratuitos de NVIDIA, porque el pago de DeepSeek depende de alguien fuera de Cuba. La integración la define el plan de backend y el proveedor final se elige al terminar la feature (R-23) |
| D-02 | ¿Qué pasa si F1 está incompleto o el LLM falla al descartar? (H-34) | Se genera el borrador igualmente, se avisa al reclutador y este puede regenerarlo mientras no esté publicado. Regenerar sustituye sus ediciones tras confirmarlo |
| D-03 | ¿Qué contiene el borrador si el motivo no tiene que ver con las habilidades? | Siempre las cinco partes, sea cual sea el motivo |
| D-04 | ¿Cómo se edita y qué se congela? (M-67) | Un único texto plano, no vacío, de 8 000 caracteres como máximo. Publicar envía el texto y congela texto y fecha |
| D-05 | ¿Cómo se mitigan los borradores olvidados? (H-05) | Marca en el listado y el detalle tras N días (3 por defecto). Sin filtro. Nunca se publica sola |
| D-06 | ¿Qué pasa con las URLs ajenas al catálogo? | Si vienen del LLM, se descarta su prosa y se usa la plantilla. Si las escribe el reclutador, se aceptan |
| D-07 | Derivada de D-02: ¿brechas sin datos de F1? | No se presentan. La ruta ofrece los recursos de los obligatorios como recursos del puesto |
| D-08 | ¿Quién monta el borrador? (R-09) | El sistema monta listas, motivos y recursos; el LLM solo devuelve prosa en JSON |
| D-09 | ¿Qué recibe el LLM? (R-02, R-03, R-10) | Solo la lista blanca de §6.1: sin datos personales ni texto libre |
| D-10 | ¿Síncrono o en segundo plano? (R-22) | Síncrono dentro de `/reject`, como mucho 15 s de espera del LLM |
| D-11 | ¿Concurrencia? (R-08) | LLM fuera de la transacción; `FOR UPDATE` y recomprobación al escribir; entre ediciones gana la última |
| D-12 | ¿Qué es fortaleza, brecha y solo declarado? (R-11, R-12) | Mapeo directo a los estados de F3, solo sobre los requisitos de la vacante |
| D-13 | ¿Datos nuevos? (R-05, R-06) | Las columnas de §6 ("Datos que añade la 005"), sin `CHECK` |

## 9. Cambios en documentos compartidos (MR de docs)

- `rf.md` §10: borrar las filas incorporadas por esta spec: RF-B-08 (campo `feedback`), RF-F6-02 (`on_application_rejected`), RF-F6-02 (H-34) y RF-F6-04 (H-05). La fila de M-67 la añade el MR de docs de la 004: si ya existe cuando se aplique este MR, se borra; si no, no se crea y M-67 queda cubierta por RF-F6-04.7 (R-32).
- `rf.md` §4.4: añadir RF-F6-05 (marca de los descartes sin publicar) como imprescindible derivado de H-05.
- `docs/producto.md`, paso 6 de la demo: añadir que, si no se publica en N días, el panel marca el descarte como pendiente (R-04, constitución II).
- `specs/000-mvp/data-model.md` §3.5: añadir las columnas de §6 ("Datos que añade la 005").
- `specs/002-postulaciones/spec.md` §8: `/reject` fija también `rejected_at`.
- `README.md`: declarar el proveedor LLM elegido como servicio de terceros (constitución XIII), cuando se cierre D-01.

## 10. Errores nuevos

| Código | Estado | Cuándo |
|---|---|---|
| `feedback_already_published` | 409 | Editar, generar, regenerar o publicar una retroalimentación publicada |
| `feedback_has_edits` | 409 | Regenerar un borrador editado sin confirmar |
| `application_not_rejected` | 409 | Cualquier operación de retroalimentación sobre una postulación no descartada |
| `validation_error` | 422 | Texto vacío, de más de 8 000 caracteres o con carácter nulo |
| `html_not_allowed` | 422 | Texto con HTML |

## 11. Criterios de aceptación

Cada criterio se implementa con al menos un test que lleva su id en el nombre o en el docstring. `CA-F6-01-*` es de la spec 002; la 005 empieza en `CA-F6-02-01` (R-39).

### RF-F6-02 · Borrador

- CA-F6-02-01 · Cuando el reclutador descarta, la respuesta de `/reject` debe incluir el borrador generado y `feedback_generated_at`.
- CA-F6-02-02 · El sistema debe redactar el borrador en el `preferred_language` del candidato, para `es` y para `en`.
- CA-F6-02-03 · Para cada combinación de motivos, el borrador debe contener las cinco partes en el orden de §6.1, y los motivos en el orden del enum.
- CA-F6-02-04 · Con requisitos `met`, `partial`, `declared` y `no_evidence`, las fortalezas deben ser exactamente los `met`, las brechas los `partial` y `no_evidence`, y los `declared` solo deben aparecer como sugerencia en la ruta; todos en el orden de §5.
- CA-F6-02-05 · Una brecha `no_evidence` debe decir "sin evidencia"; nunca un texto equivalente a "no sabe".
- CA-F6-02-06 · Sin fortalezas o sin brechas, la parte correspondiente debe llevar su frase fija.
- CA-F6-02-07 · El borrador no debe contener la nota interna, aunque esta se repita en otros campos.
- CA-F6-02-08 · Un `FakeProvider` que registra lo que recibe debe comprobar que la entrada es exactamente la lista blanca de §6.1 y que no contiene nombre, email, usuarios, nombres de repos, rutas, URLs, puntuación, descripción ni nota interna.
- CA-F6-02-09 · Si el LLM y la plantilla fallan, `/reject` debe responder `200` con la postulación `rejected` y el borrador vacío, y el detalle debe permitir **Generar**.
- CA-F6-02-10 · El reclutador debe poder guardar un texto propio en un borrador vacío.
- CA-F6-02-11 · Con un `FakeProvider` que responde bien, el borrador debe usar su prosa y `feedback_source = llm`.
- CA-F6-02-12 · Sin LLM configurado, con error o con un `FakeProvider` que supera los 15 s, el borrador debe salir de la plantilla con `no_llm_configured`, `llm_error` o `llm_timeout`.
- CA-F6-02-13 · Si la prosa del LLM es un JSON inválido, le falta una parte, contiene una URL, nombra una habilidad del catálogo ajena a su entrada o hace que el borrador supere 8 000 caracteres, el borrador debe salir de la plantilla con `output_rejected`.
- CA-F6-02-14 · Con el análisis `pending`, `running` o `failed`, el borrador debe llevar `feedback_generated_without_analysis = true`, las frases de "no se pudo analizar" y en la ruta solo los recursos de los obligatorios; con `not_applicable`, debe generarse de forma normal.
- CA-F6-02-15 · Regenerar debe usar los datos actuales de F1 y F3, poner `feedback_edited = false` y actualizar los avisos y `feedback_generated_at`.
- CA-F6-02-16 · Regenerar un borrador editado sin confirmar debe responder `409 feedback_has_edits` sin cambiar el texto; confirmando, debe regenerarlo.
- CA-F6-02-17 · Terminar un análisis de F1 o ejecutar el comando de la 004 §7.4 no debe cambiar `feedback_text` ni los avisos.
- CA-F6-02-18 · Si se publica mientras una regeneración espera al LLM, la regeneración debe responder `409 feedback_already_published` y el texto publicado no debe cambiar.

### RF-F6-03 · Ruta de aprendizaje

- CA-F6-03-01 · Cada brecha debe llevar los recursos del catálogo de su habilidad, con título y URL, y ninguna URL de la ruta debe estar fuera del catálogo.
- CA-F6-03-02 · Con recursos en los dos idiomas, deben ir primero los del idioma del candidato; con recursos solo en el otro idioma, deben aparecer marcados con su idioma.
- CA-F6-03-03 · Sin brechas, la ruta debe llevar su frase fija y ningún enlace.
- CA-F6-03-04 · Con 20 brechas de 3 recursos cuyo borrador supera 8 000 caracteres, la ruta debe acortarse según RF-F6-03.5, el borrador debe caber y debe llevar `feedback_learning_path_shortened = true`.

### RF-F6-04 · Revisión y publicación

- CA-F6-04-01 · Guardar un texto válido debe sustituir el borrador y, si es distinto del vigente, poner `feedback_edited = true`.
- CA-F6-04-02 · Guardar o publicar un texto vacío, solo con espacios, de 8 001 caracteres, con HTML o con el carácter nulo debe responder `422` y conservar el texto anterior.
- CA-F6-04-03 · Antes de publicar, el seguimiento debe mostrar `in_review` y `feedback = null`.
- CA-F6-04-04 · Publicar debe guardar el texto enviado y `feedback_published_at` en la misma transacción.
- CA-F6-04-05 · La interfaz debe pedir confirmación antes de publicar, con el aviso de que no se podrá editar, en los dos idiomas.
- CA-F6-04-06 · Editar, generar, regenerar o publicar una retroalimentación publicada debe responder `409 feedback_already_published` sin cambiar texto ni fecha; dos publicaciones simultáneas deben dejar solo la primera. Sobre una postulación no descartada, `409 application_not_rejected`.
- CA-F6-04-07 · Tras publicar, el comando de la 004 §7.4, un análisis relanzado y un cambio en el catálogo no deben cambiar el texto ni la fecha.
- CA-F6-04-08 · Tras publicar, el seguimiento debe mostrar `rejected`, el texto y la fecha sin hora con `Intl` en el idioma activo.
- CA-F6-04-09 · El seguimiento debe mostrar el texto sin traducir y con sus saltos de línea; una URL `https` debe ser un enlace con `rel="noopener noreferrer"` y una `javascript:` debe quedar como texto.
- CA-F6-04-10 · La respuesta del seguimiento debe llevar en `feedback` solo `text` y `published_at`, sin nota interna, avisos, puntuación ni origen.
- CA-F6-04-11 · Todas las rutas de retroalimentación del reclutador deben responder `401` sin token, y cualquier reclutador autenticado debe poder operar sobre cualquier postulación.
- CA-F6-04-12 · Los avisos deben seguir tras editar, cambiar al regenerar y no mostrarse en la interfaz tras publicar.

### RF-F6-05 · Descartes sin publicar

- CA-F6-05-01 · Con N = 3, una postulación descartada hace 3 × 24 h + 1 min sin publicar debe tener `feedback_overdue = true` en el listado y en el detalle, también en una vacante cerrada; una descartada hace exactamente 3 × 24 h, `false`.
- CA-F6-05-02 · Con `FEEDBACK_OVERDUE_DAYS` igual a `0`, `-1` o `abc`, el sistema debe dar `RuntimeError` al primer uso; sin la variable, N debe ser 3.
- CA-F6-05-03 · Una postulación descartada sin `rejected_at` o con la retroalimentación publicada debe tener `feedback_overdue = false`.
- CA-F6-05-04 · Superar el plazo no debe cambiar `feedback_text` ni `feedback_published_at`.

### Transversales

- CA-F6-T-01 · Todas las claves de la plantilla, las frases fijas, los avisos y los textos de la interfaz de F6 deben existir en `es` y en `en` (test de paridad).
- CA-F6-T-02 · La suite de F6 debe pasar sin red, con un `FakeProvider` que cubre éxito, error, tiempo agotado, JSON inválido, URL inventada y habilidad inventada.
- CA-F6-T-03 · Tras generar con un `FakeProvider` que falla con un mensaje que contiene el prompt, los logs no deben contener el texto, la prosa, la nota, el prompt ni el mensaje del error, solo los campos de RF-F6-T.3.
- CA-F6-T-04 · `TemplateProvider` llamado dos veces con la misma entrada debe devolver el mismo texto.

## 12. Criterios de finalización

La spec 005 está terminada cuando:

1. Esta spec está **aprobada** por Aniel y Raúl en el MR (constitución I).
2. Cada criterio de §11 tiene al menos un test que lleva su id en el nombre o en el docstring.
3. Toda la suite de F6 pasa **sin red** (CA-F6-T-02).
4. Los pasos 6 y 7 de la demo funcionan de principio a fin en los dos idiomas: descartar, revisar el borrador, editarlo, publicarlo y leerlo desde el enlace de seguimiento.
5. La demo funciona también **sin LLM configurado**, solo con la plantilla.
6. Antes de publicar, el candidato ve "en revisión"; después, "descartada" con el texto y la fecha (comprobado contra `candidate_visible_stage` de la spec 002).
7. Ningún test ni revisión encuentra en lo que ve el candidato la nota interna, una URL ajena al catálogo generada por el sistema o un texto distinto del publicado.
8. Se han aplicado los cambios de §9 en los documentos compartidos.
9. D-01 está cerrada en el plan de backend (proveedor, variables y viabilidad).
10. La checklist de `docs/checklist-entrega.md` aplicable a la feature está en verde.
