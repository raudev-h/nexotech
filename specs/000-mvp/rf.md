# Requisitos funcionales — MVP de NEXOTECH

Versión 0.2 (borrador para revisar) · 13 de noviembre de 2026 · Raúl y Aniel
Ruta en el repo: `specs/000-mvp/rf.md`

## 1. Contexto

NEXOTECH es el módulo de reclutamiento técnico de Avangenio y Yarey Tech, con su landing pública.
Tesis: **contratar por evidencia, no por CV.**

No hay un cliente al que entrevistar. Los requisitos se derivan de tres fuentes:

1. Cómo contrata una empresa de software como Yarey: vacantes técnicas con stack y nivel.
2. Las reglas del AvanCode Challenge: solo datos sintéticos o públicos, IA declarada y producto desplegado.
3. El recorrido de la demo (sección 3). Si un requisito no aparece en la demo, no entra en el MVP.

El MVP tiene tres funcionalidades diferenciadoras sobre una base mínima de ATS:

| Código | Funcionalidad | Qué resuelve |
|---|---|---|
| **F1** | Perfil verificado desde GitHub | El CV dice "sé FastAPI"; el perfil lo demuestra con enlaces al código |
| **F3** | Matching explicable | El reclutador ve por qué encaja cada candidato y qué le falta, no un porcentaje opaco |
| **F6** | Retroalimentación al descartado | Cero *ghosting*: el descartado se va con brechas concretas y una ruta de aprendizaje |

El mini-reto técnico (**F2**) queda fuera hasta que F1, F3 y F6 estén terminadas.

**Candidatos sin código público.** Muchos desarrolladores tienen todo su código en repos privados de su empresa. NEXOTECH no los deja fuera: pueden declarar habilidades del catálogo, que cuentan en el matching con menos peso que las verificadas (RF-F1-07). La puntuación ordena, pero no decide: el proceso sigue teniendo etapas y personas que deciden (RF-F3-04). F2, el mini-reto, es la vía para que estos candidatos generen evidencia.

**Principio de diseño:** el núcleo de F1, F3 y F6 es determinista. El LLM solo redacta texto a partir de datos ya calculados y siempre tiene un respaldo de plantilla (`LLMProvider` con `TemplateProvider`). Si el LLM falla, el producto sigue funcionando.

## 2. Actores

| Actor | Quién es | Cómo accede |
|---|---|---|
| Visitante | Cualquier persona que entra en la landing | Sin cuenta |
| Candidato | Visitante que se postula a una vacante | Sin cuenta. Usa un enlace privado de seguimiento |
| Reclutador | Personal de Avangenio/Yarey | Email y contraseña. El equipo crea las cuentas; no hay registro público |

## 3. Recorrido de la demo

1. La reclutadora inicia sesión y publica la vacante "Backend Python semi-senior": FastAPI y PostgreSQL obligatorios, Docker deseable.
2. La vacante aparece en la landing.
3. Una candidata se postula con su usuario de GitHub, añade a su bio el código que le muestra la confirmación y verifica que la cuenta es suya.
4. El sistema analiza sus repos públicos y construye su perfil verificado: cada habilidad enlaza a su prueba.
5. La reclutadora ve las postulaciones ordenadas por encaje y, en cada una, qué requisitos cumple, con qué evidencia y qué falta. Pasa a la candidata a entrevista (la puntuación ordena, pero decide ella) y filtra la lista para ver solo las postulaciones en entrevista.
6. Descarta a otro candidato. El sistema propone una retroalimentación con ruta de aprendizaje; ella la revisa y la publica.
7. El candidato descartado abre su enlace de seguimiento y lee la retroalimentación.

## 4. Requisitos

Prioridad: **I** = imprescindible (el MVP no se entrega sin él) · **D** = deseable (si sobra tiempo, antes de F2).

### 4.1 Base: vacantes y postulaciones

#### RF-B-01 · Inicio de sesión del reclutador · I
- Con email y contraseña válidos, el reclutador entra en el panel.
- Con credenciales inválidas ve un mensaje genérico, que no indica qué campo falló.
- Sin sesión válida, las pantallas del panel redirigen al login y los endpoints de reclutador responden `401`.
- Puede cerrar sesión.
- No hay registro público: las cuentas se crean con un script o con los datos semilla.

#### RF-B-02 · Catálogo de habilidades · I
- El sistema tiene un catálogo cerrado de habilidades técnicas, como lenguajes, frameworks, bases de datos y herramientas.
- Cada habilidad tiene nombre, categoría y los alias que usa la detección de F1 (por ejemplo, `fastapi` en `pyproject.toml`).
- Cada habilidad tiene de 1 a 3 recursos de aprendizaje con título y URL, que usa F6.
- Se carga con datos semilla y cubre como mínimo todas las habilidades de las vacantes de la demo. En el MVP no se edita desde la interfaz.

#### RF-B-03 · Crear y editar vacantes · I
- Campos: título, descripción, nivel (junior, semi-senior, senior), modalidad (remoto, presencial, híbrido), ubicación opcional y requisitos.
- Cada requisito es una habilidad del catálogo marcada como **obligatoria** o **deseable**. Debe haber al menos un requisito obligatorio.
- No se guarda sin título, descripción y requisitos. Los errores se muestran junto a cada campo.
- Una vacante nueva se crea en estado borrador.

#### RF-B-04 · Publicar y cerrar vacantes · I
- Estados: borrador → publicada → cerrada.
- Solo las vacantes publicadas aparecen en la landing y aceptan postulaciones.
- Cerrar una vacante conserva sus postulaciones.

#### RF-B-05 · Listado público de vacantes · I
- La landing muestra las vacantes publicadas, de la más reciente a la más antigua, con título, nivel, modalidad y habilidades obligatorias.
- Si no hay vacantes publicadas, muestra un estado vacío en lugar de un error.
- (D) Filtro por nivel y por habilidad.

#### RF-B-06 · Detalle de vacante · I
- Muestra todos los campos, separa los requisitos en obligatorios y deseables, y ofrece el botón para postularse.
- Una vacante cerrada muestra el aviso "ya no acepta postulaciones", sin el botón.
- Una vacante inexistente o en borrador responde `404` en la vista pública.

#### RF-B-07 · Postularse a una vacante · I
- Formulario: nombre, email, usuario de GitHub (opcional), habilidades declaradas (opcional, RF-F1-07), idioma preferido (español o inglés) y, si se indica la cuenta, aceptación explícita del análisis de sus repos públicos.
- El candidato debe aportar **una cuenta de GitHub o al menos una habilidad declarada**. Si no aporta ninguna, el formulario lo indica y no se envía.
- Si indica una cuenta, el sistema comprueba contra la API de GitHub que el usuario existe. Si no existe, lo indica en ese campo.
- No admite dos postulaciones con el mismo email a la misma vacante.
- Al enviar, el candidato recibe una confirmación con su **enlace privado de seguimiento**, que contiene un token aleatorio imposible de adivinar.
- La postulación se registra aunque el análisis de F1 no haya terminado.

#### RF-B-08 · Seguimiento de la postulación · I
- Con su enlace, el candidato ve la vacante, la fecha de postulación, la etapa actual, su perfil verificado (F1) y su retroalimentación, si ya está publicada (F6).
- La etapa se le muestra simplificada (decisión del 19 nov): **recibida**, **en revisión** (también cuando está en entrevista u oferta) o **descartada**. Descartada solo se muestra cuando la retroalimentación ya está publicada; hasta entonces ve "en revisión". Así el descarte no se nota antes de que llegue la explicación.
- No ve la puntuación de encaje ni las notas internas.
- Un token inválido responde `404` sin revelar si la postulación existe.

#### RF-B-09 · Gestionar las postulaciones de una vacante · I
- El reclutador ve las postulaciones de cada vacante con nombre, fecha, etapa, puntuación de encaje (F3) y estado del análisis (F1).
- Puede mover una postulación por las etapas recibida → en revisión → entrevista → oferta, o descartarla desde cualquier etapa activa.
- Puede filtrar las postulaciones de una vacante por etapa.
- Descartar exige completar el flujo de RF-F6-01.
- La postulación guarda solo su etapa actual; no hay historial de cambios.

#### RF-B-10 · Interfaz bilingüe · I
- Toda la interfaz está en español e inglés; arranca en español y el usuario puede cambiar de idioma en cualquier pantalla (constitución IX).
- Los errores de la API se muestran por su código, traducidos; el contenido que escriben los usuarios no se traduce.
- Detalle y criterios: `specs/001-vacantes/spec.md` (en 001 se numeró RF-B-07; ver su C-17).

#### RF-B-11 · Detalle de vacante en el panel · I
- El reclutador ve el detalle de cualquier vacante, borradores incluidos, con todos sus campos y los requisitos separados en obligatorios y deseables.
- Detalle y criterios: `specs/001-vacantes/spec.md` (en 001 se numeró RF-B-08; ver su C-17).

### 4.2 F1 · Perfil verificado desde GitHub

#### RF-F1-01 · Análisis de repositorios públicos · I
- Tras la postulación, el sistema obtiene los repos públicos del usuario indicado mediante la API de GitHub. GitLab queda fuera del MVP (decisión del 23 nov, §6).
- Solo analiza repos de la cuenta personal, no de organizaciones. Excluye forks y repos archivados, y analiza como máximo N repos (configurable; por defecto, 10): primero los fijados en el perfil y después los de actividad más reciente (spec 003 §7.1).
- Se ejecuta en segundo plano: la respuesta al candidato no espera al análisis.
- Estados: pendiente, en curso, completado, fallido y no aplica (el candidato no indicó ninguna cuenta). Un fallo guarda su motivo: sin repos públicos, límite de la API alcanzado o error de red.
- El reclutador puede relanzar un análisis fallido.

#### RF-F1-02 · Detección de habilidades con evidencia · I
- Detecta habilidades del catálogo a partir de los lenguajes que informa la API de cada repo y de los archivos de dependencias y configuración: `requirements.txt`, `pyproject.toml`, `package.json`, `Dockerfile`, `docker-compose.yml` y `.gitlab-ci.yml` / `.github/workflows`.
- Un lenguaje solo cuenta si ocupa al menos un porcentaje configurable de los bytes del repo (por defecto, 10 %), para no detectar habilidades por un script suelto o por dependencias copiadas en el repo.
- La detección es determinista: el mismo repo siempre da el mismo resultado y no depende del LLM.
- Cada habilidad detectada guarda su evidencia: repo, archivo si corresponde y enlace directo.
- Lo que no está en el catálogo se ignora.

#### RF-F1-03 · Nivel de evidencia por habilidad · I
- Para cada habilidad se calcula el número de repos donde aparece y la fecha de su actividad más reciente.
- Nivel de evidencia: **fuerte** si aparece en 2 o más repos y alguno tuvo actividad en los últimos 12 meses; **débil** en cualquier otro caso. Los umbrales son configurables.

#### RF-F1-04 · Vista del perfil verificado · I
- Muestra las habilidades agrupadas por categoría, cada una con su nivel de evidencia y los enlaces a sus pruebas.
- Las habilidades declaradas aparecen en un bloque aparte, con la etiqueta "declarada, sin verificar".
- Si el análisis está pendiente o falló, muestra ese estado en lugar de un perfil vacío.
- La ve el reclutador, en la postulación. El candidato la ve en su seguimiento con cada habilidad, su nivel, su número de repos y su actividad más reciente, pero sin repos ni enlaces, para que un enlace de seguimiento filtrado no revele quién se postuló (D4, 21 nov).

#### RF-F1-05 · Resumen del perfil en lenguaje natural · D
- El LLM redacta un resumen de 3 a 5 frases **a partir de las habilidades y evidencias ya detectadas**, no leyendo el código libremente.
- Si el LLM no responde, se usa un resumen de plantilla.

#### RF-F1-06 · Verificación de propiedad de la cuenta · I *(decisión D1, 19 nov)*
> Sin esta verificación, cualquiera puede postularse con el usuario de otra persona y presentar su código como propio, y la tesis "contratar por evidencia" deja de sostenerse. Desde la spec 003 forma parte del paso 3 de la demo (§3) y de la trazabilidad (§7), como exige la constitución II. Detalle en `specs/003-perfil-verificado/spec.md` §8.

- El sistema muestra al candidato un código único para que lo añada a la bio de su cuenta.
- El sistema lo comprueba con la API y marca la cuenta como "propiedad verificada".
- Sin verificar, el perfil se muestra igual, con la etiqueta "propiedad no verificada".
- Solo cuentas de GitHub: GitLab.com no deja leer la bio sin token, así que una cuenta de GitLab no se podría verificar (decisión del 23 nov, §6).

#### RF-F1-07 · Habilidades declaradas · I
- En la postulación, el candidato puede elegir hasta 15 habilidades del catálogo, aunque no tenga código público que las respalde.
- Se guardan con origen **declarada**; las que detecta el análisis tienen origen **detectada**.
- Si una habilidad está declarada y además se detecta, prevalece la detectada.

### 4.3 F3 · Matching explicable

#### RF-F3-01 · Puntuación de encaje · I
- Cada postulación recibe una puntuación de 0 a 100 frente a los requisitos de su vacante.
- La fórmula es determinista, está documentada y no usa el LLM. Propuesta inicial: un requisito obligatorio pesa 3 y uno deseable 1; la evidencia fuerte vale 1, la débil 0,5, una habilidad solo declarada 0,25 y la ausencia de evidencia 0. Puntuación = suma ponderada / máximo posible × 100.
- Se recalcula cuando termina o se relanza el análisis de F1 y cuando cambian los requisitos de la vacante.

#### RF-F3-02 · Explicación por requisito · I
- Para cada requisito de la vacante muestra su estado: **cumple** (evidencia fuerte), **parcial** (evidencia débil), **declarada** (sin verificar) o **sin evidencia**, con enlaces a las pruebas cuando existen.
- Incluye un resumen del tipo "obligatorios cubiertos: 2 de 3".
- Dice "sin evidencia" y nunca "no sabe": que no haya código público no prueba que no tenga la habilidad.

#### RF-F3-03 · Ordenar y filtrar por encaje · I
- La lista de postulaciones se puede ordenar por puntuación.
- Se puede filtrar para ver solo quienes cubren todos los requisitos obligatorios.

#### RF-F3-04 · La decisión es humana · I
- El sistema nunca descarta ni hace avanzar candidatos por sí mismo. La puntuación es una ayuda; la etapa solo la cambia un reclutador.

#### RF-F3-05 · Explicación en lenguaje natural · D
- El LLM redacta 2 o 3 frases sobre el encaje a partir de la explicación estructurada de RF-F3-02. Si falla, se usa una plantilla.

### 4.4 F6 · Retroalimentación al candidato descartado

#### RF-F6-01 · Motivo del descarte · I
- Para descartar, el reclutador elige uno o más motivos de una lista cerrada: faltan requisitos obligatorios, nivel no adecuado para el puesto, vacante cubierta u otro.
- Puede añadir una nota interna, que el candidato no ve.
- Sin al menos un motivo no se puede descartar.

#### RF-F6-02 · Borrador de retroalimentación · I
- Al descartar, el sistema genera un borrador en el idioma preferido del candidato con: agradecimiento, fortalezas (habilidades relevantes con evidencia fuerte), brechas (requisitos parciales o sin evidencia) y el motivo.
- Los requisitos cubiertos solo con habilidades declaradas no se presentan ni como fortalezas ni como brechas. El borrador puede sugerir que el candidato muestre evidencia pública de ellas.
- El contenido sale de los datos de F1 y F3; el LLM solo lo redacta. Si el LLM falla, se usa una plantilla.

#### RF-F6-03 · Ruta de aprendizaje · I
- Por cada brecha, el borrador incluye los recursos de esa habilidad del catálogo (RF-B-02).
- Los enlaces salen siempre del catálogo; el LLM nunca los inventa.

#### RF-F6-04 · Revisión y publicación · I
- El reclutador puede editar el borrador y tiene que aprobarlo. Hasta entonces, el candidato no lo ve.
- Una vez publicada, la retroalimentación aparece en el seguimiento con su fecha y ya no se puede editar.

## 5. Fuera del alcance del MVP

Esto **no** se construye, aunque un agente lo sugiera:

- F2, el mini-reto técnico. Tendrá su propio documento si F1, F3 y F6 quedan terminadas.
- Cuentas de candidato e inicio de sesión con GitHub (OAuth).
- Cuentas de GitLab en la postulación y en el perfil verificado (decisión del 23 nov; fila en §10).
- Registro público de reclutadores y gestión de usuarios o roles desde la interfaz.
- Varias empresas en la misma instalación (multiempresa).
- Entrevistas, *scorecards* y calendario.
- Notificaciones por correo o Telegram. El candidato consulta su enlace de seguimiento.
- Análisis de repos privados y ejecución del código del candidato.
- Subida y lectura de CV en PDF.
- Edición del catálogo de habilidades desde la interfaz.

## 6. Decisiones pendientes

| # | Decisión | Opciones | Propuesta |
|---|---|---|---|
| D2 | ¿El candidato tiene cuenta? | (a) Enlace privado de seguimiento · (b) Registro con login | (a): menos trabajo, y la demo no lo necesita |

**Decididas**
- 13 nov · Se puede postular sin GitHub ni GitLab, con habilidades declaradas que pesan menos en el matching (antes D3).
- 13 nov · No se guarda historial de cambios de etapa; la postulación solo tiene su etapa actual.
- 19 nov · D1: la propiedad de la cuenta se comprueba con un código en la bio (opción b), y RF-F1-06 pasa a imprescindible. Sin comprobarla, cualquiera puede postularse con el usuario de otra persona. OAuth sigue fuera del alcance.
- 21 nov · D4: el candidato ve su perfil verificado en el seguimiento, con las habilidades y su nivel, pero sin repos ni enlaces. Los enlaces a la evidencia (`github.com/<usuario>/…`) revelarían quién se postuló si el enlace se filtra (H-16 de la spec 002). Spec 003, Q1.
- 23 nov · GitLab sale del MVP: solo cuentas de GitHub. GitLab.com no deja leer la bio sin token, así que una cuenta de GitLab nunca se podría verificar (RF-F1-06), y una evidencia que no se puede verificar va contra D1. Specs 002 v0.5 y 003 v0.4.

## 7. Trazabilidad: demo → requisitos

| Paso de la demo | Requisitos |
|---|---|
| 1. Publicar la vacante | RF-B-01, RF-B-02, RF-B-03, RF-B-04, RF-B-11 |
| 2. La vacante aparece en la landing | RF-B-05, RF-B-06 |
| 3. La candidata se postula y verifica su cuenta | RF-B-07, RF-F1-06, RF-F1-07 |
| 4. Perfil verificado | RF-F1-01 a RF-F1-04 |
| 5. Postulaciones ordenadas y explicadas; paso a entrevista y filtro por etapa | RF-B-09, RF-F3-01 a RF-F3-04 |
| 6. Descarte con retroalimentación | RF-F6-01 a RF-F6-04 |
| 7. El candidato lee su retroalimentación | RF-B-08 |

RF-B-10 (interfaz bilingüe) es transversal: aplica a todos los pasos.

## 8. Entidades que se desprenden

Punto de partida para el modelo de datos. Regla: un concepto tiene tabla propia si hay muchos por cada padre o si se comparte; si hay uno por padre, va en columnas del padre.

| Tabla | Contenido principal |
|---|---|
| `Reclutador` | email, hash de la contraseña, nombre |
| `Habilidad` | nombre, categoría, alias de detección, recursos de aprendizaje (JSON) |
| `Vacante` | título, descripción, nivel, modalidad, ubicación, estado |
| `RequisitoVacante` | vacante, habilidad, obligatoria o deseable (relación N:M) |
| `Postulacion` | vacante, nombre, email, cuentas, idioma, etapa, hash del token, `estado_analisis`, `error_analisis`, puntuación cacheada, motivos y texto de la retroalimentación, fecha de publicación |
| `EvidenciaHabilidad` | postulación, habilidad, origen (detectada o declarada), repo, archivo, URL, fecha de actividad |

Lo que no tiene tabla: el análisis y la retroalimentación son columnas de `Postulacion`, y el resultado del matching se calcula a partir de los requisitos y las evidencias.

## 9. Orden de implementación sugerido

1. **Feature 1**, en marcha: RF-B-01 a RF-B-06, RF-B-10 y RF-B-11 (publicar una vacante y que aparezca en la landing, con la interfaz bilingüe).
2. **Postulación y pipeline**: RF-B-07 a RF-B-09.
3. **F1**, después **F3** (depende de F1) y después **F6** (depende de F3).
4. Los requisitos deseables, en ese mismo orden.

## 10. Cobertura y pendientes entre specs

Lo que una spec dejó para otra, para que no se pierda. **Al escribir la spec de una feature**, se revisan las filas dirigidas a ella: cada una se incorpora a la spec o se rechaza con su motivo, y entonces se borra de aquí. **Al cerrar una spec**, lo que se aplace se añade a esta tabla. Regla en `docs/AGENTS.md`.

| Requisito | Cubierto en | Queda para | Qué falta | Origen |
|---|---|---|---|---|
| RF-B-08 | 002, 003 | F6 | La retroalimentación publicada en el seguimiento, campo `feedback`. Se añade a la respuesta como cambio aditivo | spec 002 §6.1; H-08 |
| RF-B-09 | 002, 003 | F3 | `fit_score` y `covers_all_required_skills` en el listado, y el orden por puntuación. Cambios aditivos | H-08; H-18 |
| RF-F3-01 | 003 | F3 | Rellenar `on_analysis_completed` (recalcular la puntuación cuando termina o se relanza el análisis) | spec 003 §4 |
| RF-F3-01 | 003 | F3 | Decidir si la puntuación usa `evidence_level` (con la cuenta sin verificar) o `verified_evidence_level` (solo si está verificada). Si usa el verificado, verificar la cuenta tiene que recalcular la caché (`on_ownership_verified` o reutilizar `on_analysis_completed`) | spec 003 §9; H-04 |
| RF-F3-01 | 003 | F3 | La caché de `fit_score` se queda vieja con el paso del tiempo: el nivel de evidencia se calcula al leer y depende de la fecha (umbral de 12 meses de RF-F1-03). Decidir si se recalcula al leer, cada cierto tiempo o se acepta el desfase | spec 003 §9; H-20 |
| RF-F3-03 | — | F3 | El filtro "cubre todos los obligatorios" | spec 002 §2 |
| RF-F6-02 | — | F6 | Rellenar `on_application_rejected` (generar el borrador de retroalimentación) | spec 002 §3 |
| RF-F6-02 | 003 | F6 | Si el análisis de F1 estaba fallido al descartar, el borrador se genera sin datos de F1. Decidir cómo avisar al reclutador. Relanzar el análisis después no cambia una retroalimentación ya publicada | spec 003 §6.4; H-34 |
| RF-F6-04 | — | F6 | Si el reclutador nunca aprueba la retroalimentación, el candidato ve "en revisión" para siempre. Mitigarlo sin publicarla sola (constitución IV), p. ej. con un aviso en el panel de los descartes sin publicar desde hace más de N días | H-05 |
| RF-B-08 | 002 | Después del MVP | Recuperar un enlace de seguimiento perdido por correo (endpoint de reenvío que genera un token nuevo y lo envía solo al email registrado). Solo si hay dominio propio y un proveedor viable desde Cuba | H-01; `docs/decisions.md`, 19 nov |
| RF-F1-01 | 003 | Después del MVP | Volver a analizar un análisis `completed`, p. ej. tras cambiar los alias del catálogo o cuando el candidato publica repos nuevos. Hoy solo se relanzan los fallidos | spec 003 §3; H-24 |
| RF-F1-01, RF-F1-06 | 002, 003 | Después del MVP | Volver a añadir las cuentas de GitLab. Salieron porque GitLab.com no deja leer la bio sin token (`GET /api/v4/users/{id}` responde `403` sin autenticar, comprobado el 23 nov), así que no se podían verificar. Opciones: leer el código del **estado** del usuario (`GET /api/v4/users/{usuario}/status`, campo `message`, público y de una petición) o un `GITLAB_TOKEN` para leer la bio. Hay que devolver el campo al formulario, la columna `gitlab_username`, el cliente y un `accounts` en lista en el perfil (spec 003 §11) | spec 002 v0.5; spec 003 v0.4; `docs/decisions.md`, 23 nov |
| RF-B-09 | 002 | Después del MVP | Permitir retroceder una etapa entre las etapas activas, para corregir un avance equivocado (el descarte sigue siendo irreversible). ~15 min de backend, sin migración ni riesgo técnico; el candidato no lo nota (H-05). Cambia la decisión Q2 de la spec 002 (solo se avanza) | H-19 |
| RF-B-11 | 001 | Rama del backend de 002 | Corregir tres docstrings que citan RF-B-08 con el significado antiguo de 001 (ahora RF-B-11): `app/services/job_openings.py`, `app/schemas/job_openings.py` y `app/api/routers/recruiter_job_openings.py`. Van con código, no en un MR de docs. El docstring del router sale en el contrato: en el mismo MR hay que regenerar `frontend/openapi/openapi.json` y ejecutar `npm run generate:api` (`types.gen.ts`), o fallará el job `frontend-contract`. | H-30 |

Los códigos H-NN remiten a `specs/002-postulaciones/archive/findings-r1.md`.

Las filas de RF-F1-01, RF-F1-06, la cuota de GitHub (RNF-BE-11, RNF-BE-15), el seed de demo y la parte de F1 de RF-B-08 y RF-B-09 se incorporaron a la spec 003 (§19) y se borraron de esta tabla.
