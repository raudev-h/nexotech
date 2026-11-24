# Spec 003 · Perfil verificado desde GitHub (F1)

Versión 0.6 · 24 de noviembre de 2026 · Raúl y Aniel
Ruta en el repo: `specs/003-perfil-verificado/spec.md` (plan y tareas en `specs/003-perfil-verificado/backend/` y `specs/003-perfil-verificado/frontend/`)

Estado: **en revisión** (pasa a *aprobada* cuando los dos la aprueben en el MR; constitución I)

La v0.2 recoge las decisiones Q1 a Q6 (21 nov). La v0.3 aplica las decisiones de la revisión QA de la v0.2 (36 hallazgos, todos resueltos el 21 y 22 nov), que cambian Q2 y Q5. El informe completo, con el motivo de cada decisión, está en `specs/003-perfil-verificado/archive/findings-r1.md`; la sección 22 lo resume.

La v0.4 quita GitLab del MVP (23 nov; `docs/decisions.md`). El plan de backend comprobó que GitLab.com no deja leer la bio sin token (`GET /api/v4/users/{id}` responde `403` sin autenticar), así que sus cuentas no se podrían verificar, y una evidencia que nunca se puede verificar va contra D1. La postulación tiene como mucho una cuenta, la de GitHub: desaparecen el análisis en paralelo, el resultado combinado y el resultado por cuenta, y el contrato pasa de `accounts` (lista) a `account` (objeto o `null`), sin `provider` (§11). La spec 002 v0.5 quita GitLab del formulario. Las tablas de §17 y §22 se dejan como se decidieron.

La v0.5 cambia CA-F1-02-11 (23 nov, Raúl): ninguno de los repos fijados de las cuentas de la demo tiene Docker, porque se usó por primera vez en este proyecto, que no es público. La detección debe devolver FastAPI y PostgreSQL, y Docker se declara en el formulario y aparece como habilidad declarada sin prueba.

La v0.6 (24 nov, Raúl; Q-10 de la spec 004) sustituye `on_analysis_completed` por `on_analysis_saved(session, application_id)`: se llama al guardar el resultado, `completed` o `failed`, dentro de la misma transacción y antes del `commit`. Así la puntuación de F3 se recalcula a la vez que se escriben las evidencias, también cuando un análisis relanzado falla y borra las del anterior. Si falla, se revierte el guardado entero y el barrido reintenta el análisis (§4, §6.1, CA-F1-01-02, CA-F1-01-20).

Se escribe mientras se implementa el backend de la spec 002. Se apoya en la spec 002 y en lo que su rama ya tiene en commits (el puerto `CodeHostVerifier`, el cliente de GitHub y `on_application_created`). Si al cerrar 002 se aplaza algo a F1 (`rf.md` §10), se incorpora aquí antes de aprobarla.

## 1. Objetivo

Tras postularse con su usuario de GitHub, el sistema analiza en segundo plano los repos públicos de la cuenta personal de la candidata, detecta las habilidades del catálogo con un enlace a cada prueba y calcula para cada una un nivel de evidencia (fuerte o débil). La candidata demuestra que la cuenta es suya añadiendo un código a su bio. La reclutadora ve el perfil verificado en la postulación, con el estado del análisis, si la cuenta está verificada y qué habilidades dependen de ella mientras no lo esté, y puede relanzar un análisis fallido. Los análisis que corta un despliegue se recuperan solos.

El núcleo (selección de repos y archivos, detección y nivel de evidencia) es determinista: funciones puras, sin red, sin base de datos y sin LLM (constitución III). Esta spec no usa LLM.

**Cubre:** RF-F1-01, RF-F1-02, RF-F1-03, RF-F1-04, RF-F1-06 y RF-F1-07 (la regla "prevalece la detectada" en la vista), de `specs/000-mvp/rf.md`. Completa la parte de F1 de RF-B-08 (perfil en el seguimiento) y de RF-B-09 (estado del análisis en el panel).
**Pasos de la demo:** 3 (la candidata se postula y verifica su cuenta, §15) y 4 (perfil verificado).

## 2. Alcance

- Análisis de los repos públicos en segundo plano, con sus estados, sus motivos de fallo y su recuperación automática.
- Detección de habilidades con evidencia y nivel de evidencia por habilidad, con y sin la cuenta sin verificar.
- Verificación de la propiedad de la cuenta con un código en la bio.
- Perfil verificado en el detalle del reclutador y en el seguimiento del candidato.
- Estado del análisis en el listado y el detalle del reclutador, y relanzar un análisis fallido.
- Protección de la cuota de GitHub ante abuso.
- Postulaciones de demo en el seed: una con la cuenta de Aniel y varias solo con habilidades declaradas (§13.2).

## 3. Fuera del alcance

- **RF-F1-05**, el resumen en lenguaje natural (deseable). Constitución II: primero los imprescindibles de F1, F3 y F6.
- Calcular la puntuación y la explicación del encaje (F3). Esta spec solo deja el punto de extensión `on_analysis_saved` (§4).
- Repos privados, ejecutar el código del candidato y OAuth (`rf.md` §5).
- **Repos de organizaciones** (H-23): en un repo de organización trabajan muchas personas, y contar su stack para cualquiera que contribuyó haría que un cambio de una línea en un repo conocido diera evidencia "fuerte". Saber qué hizo cada uno exige mirar commits, fuera del presupuesto de RNF-BE-11.
- Leer archivos que no estén en la lista cerrada de §7.2, o más allá del primer nivel de carpetas.
- **GitLab** (v0.4): su bio no se puede leer sin token, así que sus cuentas no se podrían verificar. Volver a añadirlo está en `rf.md` §10.
- **Volver a analizar un análisis `completed`** (H-24), p. ej. tras cambiar el catálogo o publicar repos nuevos. Anotado en `rf.md` §10 para después del MVP.
- Quitar la verificación si el candidato borra después el código de su bio (§8.3).
- **Compartir la verificación entre postulaciones** (H-17, motivo en §8.3).
- Una cola de trabajos o un proceso aparte para los análisis (§6.2).
- Usar cuentas de terceros en la demo o en el seed (RNF-BE-31; §13.2).

**Regla de contrato (H-08 de 002):** nada que dependa de F3 o F6 entra en el contrato de esta spec. Todo lo que añade es aditivo.

## 4. Puntos de extensión

| Función | Cuándo se llama | Estado |
|---|---|---|
| `on_application_created(application_id)` | Tras crear una postulación con cuenta de GitHub (spec 002 §4) | **Se rellena aquí:** pide el análisis al lanzador (§6.2) |
| `on_analysis_saved(session, application_id)` | **Nuevo.** Al guardar el resultado de un análisis, `completed` o `failed`, **dentro** de la transacción del guardado y antes del commit (§6.1) | Vacío. Lo rellena F3 con `recompute_fit` (spec 004 §7.2, Q-10) |

Mismo patrón que `on_requirements_changed` en 001 y los dos de 002, que se mantuvieron en la revisión de 002 (H-08), con una diferencia: `on_analysis_saved` se llama **antes** del commit y recibe la sesión, para que la puntuación de F3 y las evidencias nunca queden desalineadas. También se llama con `failed`, porque un análisis relanzado que falla borra las evidencias `detected` del anterior. Si falla, se revierte la transacción entera: ni las evidencias, ni el estado, ni la caché de F3 cambian, la postulación sigue `running` y el barrido (§6.2) la reintenta; el error va al log, sin datos del candidato. F3 puntúa con `evidence_level` y no con `verified_evidence_level`, así que verificar una cuenta no necesita otro punto de extensión (spec 004, Q-09). Sustituye a `on_analysis_completed` de la v0.4, que se llamaba tras el commit y solo con `completed` (spec 004, Q-10, 24 nov).

## 5. Convenciones

- Mismas convenciones que las specs 001 y 002: prioridad I/D, identificadores en inglés, ningún texto visible en el código, criterios EARS con sujeto explícito y verbo "debe".
- Criterios: `CA-F1-01-NN` a `CA-F1-04-NN`, `CA-F1-06-NN` y `CA-F1-07-NN` (continúa en `-03`, porque 002 usó `-01` y `-02`). Los criterios de API continúan la numeración de 002: `CA-API-36` en adelante.
- Valores:
  - `AnalysisStatus` = `pending` / `running` / `completed` / `failed` / `not_applicable`.
  - `AnalysisError` = `no_public_repos` / `rate_limited` / `network_error` / `unexpected_error`.
  - `EvidenceLevel` = `strong` / `weak`.
  - `OwnershipStatus` = `verified` / `not_verified` (nuevo).
  - Resultado de comprobar la cuenta (§8.2) = `verified` / `code_not_found` / `user_not_found` / `unavailable`.
- Términos nuevos del glosario (constitución v0.6): propiedad de la cuenta → `OwnershipStatus`, código de verificación → `ownership_challenge_code`, nivel de evidencia con cuentas verificadas → `verified_evidence_level`, repo fijado → `pinned_repository`.

## 6. Análisis (RF-F1-01)

### 6.1 Estados

```
pending ──→ running ──→ completed
               │
               └──────→ failed ──(relanzar a mano)──→ running
not_applicable   (sin cuenta; nunca cambia)
```

| Estado | Cuándo |
|---|---|
| `pending` | Postulación creada con cuenta; el análisis aún no empezó |
| `running` | El análisis empezó (`analysis_started_at` fijado) |
| `completed` | Terminó bien. Puede no haber detectado ninguna habilidad |
| `failed` | Falló con un motivo (§6.3). `analysis_error` presente (lo exige el `CHECK`) |
| `not_applicable` | Sin cuenta (spec 002) |

**Al empezar** (reclamar) un análisis, con la fila bloqueada (`SELECT … FOR UPDATE`, mismo patrón que las etapas en 002 §8) y comprobando el estado leído:
- `analysis_status = running`, `analysis_started_at = now()`, `analysis_finished_at` y `analysis_error` a `NULL`.
- `analysis_attempts` suma 1. Relanzar a mano lo pone antes a 0 (§6.4).

**Al guardar**, en **una sola transacción** (H-03, H-14):
1. Bloquea la postulación con `SELECT … FOR UPDATE` y comprueba que sigue en `running` y que `analysis_started_at` es el que fijó este análisis. Si no coincide, otro análisis más nuevo la reclamó: **descarta lo obtenido**, no modifica la postulación y lo registra en el log, sin datos del candidato.
2. Si coincide: borra las evidencias `detected` de la postulación (red de seguridad; con estas reglas no debería haber ninguna), inserta las nuevas, fija `analysis_finished_at`, el estado y, si falló, el motivo. Las `declared` no se tocan.
3. Llama a `on_analysis_saved` (§4) y después hace el commit.

`analysis_started_at` funciona así como identificador de cada ejecución, sin columna nueva. Por qué hace falta: una instancia pausada puede reanudar un análisis antiguo después de que otro lo relanzara, y sin esta comprobación un `failed` tardío pisaría un `completed`.

### 6.2 Ejecución en segundo plano

- **Un único lanzador** dentro del proceso de la API, sin cola ni dependencias nuevas (constitución X). Lo usan los tres caminos que inician un análisis: `on_application_created`, el relanzamiento del reclutador (§6.4) y el barrido (abajo). Cada análisis es una tarea de `asyncio`; el servicio no conoce HTTP (AGENTS).
- La respuesta al candidato **no espera** al análisis (RNF-BE-10).
- **Como mucho 3 análisis a la vez por proceso.** Los demás esperan en `pending`. Si mientras esperan otra instancia los reclama, la tarea original lo ve al reclamar y no hace nada.
- **La base de datos solo se usa para reclamar y para guardar**, nunca mientras se espera a GitHub (mismo patrón que P-05 de 002).
- Al apagarse el proceso, las tareas en curso se cancelan; el barrido las recupera.

**Barrido automático (H-02; cambia Q2).** Cada merge a `main` despliega (RNF-BE-26) y reinicia el proceso, y FastAPI Cloud puede parar o pausar una instancia: un análisis en curso se pierde.
- Al arrancar y después **cada 2 minutos**, cada instancia busca análisis **atascados**: `running` con `analysis_started_at` de hace más de 5 minutos, o `pending` con `created_at` de hace más de 5 minutos (un `pending` solo existe desde la creación). Un análisis dura como máximo unos 60 s (§10).
- Los reclama de forma **atómica** (`UPDATE … WHERE <atascado> RETURNING id`): con varias instancias (`docs/decisions.md`, 20 nov), solo una gana cada análisis.
- **Tope:** solo se relanza un análisis que haya empezado menos de 3 veces (el primero más 2 reintentos automáticos). Si no, pasa a `failed` con `unexpected_error`, para que un análisis que tumba el proceso no entre en bucle.
- El barrido respeta la reserva de cuota (§6.5).
- Recoge las postulaciones que cortó un despliegue, las creadas antes de F1 (`rf.md` §10) y las del seed (§13.2). **No hay comando manual.**
- Limitación aceptada: con la instancia parada por inactividad no corre el barrido, pero entonces nadie está usando la app.

### 6.3 Resultado y clases de fallo (H-07 a H-10)

Los fallos se clasifican en tres clases:

| Clase | Ejemplos | Qué pasa |
|---|---|---|
| **Del repo o del archivo** | `404`, `409` o redirección al pedir el árbol, los lenguajes o un archivo (repo vacío, borrado o renombrado); archivo de más de 100 KB o que no se puede interpretar; un valor que no cabe en su columna (§7.4) | Se salta ese repo o archivo, se cuenta en el log y el análisis sigue |
| **Transitorio** | `5xx`, timeout o error de red | **Un reintento.** Si vuelve a fallar, `failed` con `network_error` |
| **De la cuenta o de la cuota** | Falla el listado de repos; `401` del token; límite agotado o reserva alcanzada (§6.5); respuesta no prevista al listar | `failed` enseguida: `rate_limited` por cuota, `unexpected_error` en otro caso (el `401` con log ERROR "GITHUB_TOKEN rechazado", como en 002) |

- Un árbol truncado (repo muy grande) se usa tal como llega.
- Saltar un repo como mucho deja una habilidad en débil en vez de fuerte: el error va en la dirección prudente. Un transitorio no se salta: si GitHub está caído, saltar acabaría en `completed` con el perfil vacío.
- **Cuenta que ya no existe** (`404` del usuario, borrado o renombrado): cuenta como una cuenta **sin repos** (H-10).
- Si la consulta de repos fijados (§7.1) falla, se sigue solo con los recientes y se registra un aviso.

Resultado del análisis:

| Situación | Resultado |
|---|---|
| Falla la cuenta (clase transitoria tras el reintento, o de la cuenta o la cuota) | `failed` con su motivo, **sin guardar ninguna evidencia detectada** (Q4): un perfil a medias sin aviso haría creer al reclutador que falta una habilidad |
| La cuenta no tiene repos analizables (§7.1), o no existe | `failed` con `no_public_repos` |
| En otro caso, con o sin habilidades detectadas | `completed` |

- Logs como en 002 §6.3: código HTTP y motivo; nunca el usuario, los nombres de repo, las rutas ni las URL.
- Al terminar cada análisis, un log INFO con la duración, el número de peticiones y los repos y archivos saltados (RNF-BE-11), sin datos del candidato.

### 6.4 Relanzar (RF-F1-01)

- El reclutador puede relanzar un análisis **`failed`**, en cualquier etapa de la postulación. Pone `analysis_attempts` a 0, lo reclama (§6.1) y responde `202` con el detalle en `running`; el análisis sigue en segundo plano.
- `completed`, `not_applicable`, `pending` o `running` → `409 analysis_not_relaunchable`. Los atascados los recupera el barrido (§6.2).
- Dos relanzamientos a la vez: uno `202`, el otro `409` (fila bloqueada).

### 6.5 Cuota de GitHub (RNF-BE-11, RNF-BE-15; H-03 de 002)

**Problema:** el formulario es público y cada análisis gasta peticiones de la cuota del `GITHUB_TOKEN` (5000/h). Si se agota, toda postulación con GitHub recibe `503`, porque la comprobación de cuenta de 002 también gasta cuota.

**Decisión (Q3): una reserva de cuota.**
- Antes de empezar, el análisis consulta `GET /rate_limit` (GitHub no lo descuenta de la cuota). Si quedan menos de `GITHUB_RATE_LIMIT_RESERVE` peticiones (por defecto 1000), el análisis termina `failed` con `rate_limited` sin gastar nada.
- Durante el análisis, cada respuesta trae `x-ratelimit-remaining`. Si baja de la reserva, el análisis se detiene y termina igual.
- La reserva queda para las comprobaciones de cuenta de 002 y la verificación de propiedad (§8), que cuestan una petición cada una.
- **Riesgo residual aceptado:** un atacante puede agotar la cuota de análisis durante una hora. Las postulaciones siguen funcionando, los análisis fallan con `rate_limited` y el reclutador los relanza después.
- **La demo en vivo no está protegida por la reserva** (H-18): el seed solo protege sus propias postulaciones. Se cubre con la lista de comprobación previa a la demo (`docs/checklist-entrega.md`).
- Se descartan un límite por IP (en Cuba muchos usuarios comparten IP pública, CGNAT; H-03 de 002) y un tope global de análisis por hora (bloquea igual a los legítimos).

## 7. Detección de habilidades (RF-F1-02)

### 7.1 Qué repos se analizan (H-06, H-29)

- Solo repos **de la cuenta personal**, públicos, que no sean forks ni estén archivados.
- Como máximo `ANALYSIS_MAX_REPOSITORIES` (por defecto **10**):
  1. Primero los **repos fijados** en el perfil (hasta 6), con las mismas condiciones. Así el candidato decide qué se mira primero. GitHub también deja fijar repos ajenos a los que contribuiste; esos no cuentan.
  2. Después, hasta completar, los de actividad más reciente (`pushed_at`), sin repetir. A igual fecha, desempata el nombre completo del repo.
- Solo se pide la **primera página** del listado (100 repos). Si tiene menos repos válidos que el máximo, se analizan los que haya.
- **Por qué 10:** los repos van ordenados por actividad, así que los 10 primeros son los que mejor cumplen la condición de actividad reciente de RF-F1-03. Del 11 al 20 servían sobre todo para habilidades antiguas, y costaban el doble de peticiones y de cuota. Con los fijados, el candidato con muchos repos no pierde sus mejores proyectos.

### 7.2 Qué se lee de cada repo

| Fuente | Qué se busca | Peticiones |
|---|---|---|
| Lenguajes que informa la API | Cada lenguaje que ocupe al menos `EVIDENCE_LANGUAGE_MIN_SHARE` % de los bytes del repo (por defecto 10), en minúsculas, frente a los alias (`Python` → `python`, `C#` → `c#`) | 1 por repo |
| Árbol de archivos | Rutas en la raíz o en una carpeta de primer nivel (p. ej. `backend/pyproject.toml`), más `.github/workflows/` | 1 por repo |
| Presencia de un archivo o carpeta | Las rutas del árbol frente a los alias (§7.3), sin leer el archivo | 0 |
| Contenido de `requirements.txt` | Nombres de paquete | 1 por archivo |
| Contenido de `pyproject.toml` | Nombres de paquete de `[project] dependencies`, `optional-dependencies`, `[dependency-groups]` (solo las cadenas) y `[tool.poetry.*dependencies]` | 1 por archivo |
| Contenido de `package.json` | Claves de `dependencies`, `devDependencies` y `peerDependencies` | 1 por archivo |
| Contenido de `docker-compose.yml`, `docker-compose.yaml`, `compose.yml` o `compose.yaml` | El nombre de cada `image:` | 1 por archivo |

- El umbral de lenguajes quita el ruido: un script `.sh` suelto ya no da `linux`, ni el JavaScript de dependencias copiadas da `javascript`, ni `Dockerfile` cuenta como lenguaje (Docker se detecta por el archivo).
- **Como mucho 5 archivos leídos por repo**, primero los de la raíz y después por orden alfabético de ruta.
- **Presupuesto por análisis:** 1 petición para listar + 10 × (1 + 1 + 5) = 71 peticiones REST como máximo, más una consulta GraphQL para los fijados, que tiene su propio límite. Dentro de RNF-BE-11.
- Un archivo de más de 100 KB se ignora (el árbol de GitHub da el tamaño, así que no se descarga).
- Se interpreta con la biblioteca estándar (`tomllib`, `json`); `requirements.txt` y el `image:` del compose, línea a línea (§7.3). **Sin dependencias nuevas**: no se usa un parser de YAML.
- El contenido nunca se ejecuta ni se guarda; solo se guardan las evidencias.

### 7.3 Coincidencia con el catálogo (H-11, H-30, H-31)

Un alias tiene una de tres formas, que se reconocen por cómo están escritas:

| Forma del alias | Coincide con | Ejemplo |
|---|---|---|
| `nombre` | El nombre del archivo, en minúsculas | `dockerfile` ↔ `Dockerfile`, `backend/Dockerfile` |
| `*.ext` | Cualquier archivo con esa extensión | `*.csproj` ↔ `src/App.csproj` |
| `carpeta/` | Cualquier archivo dentro de esa carpeta, contada desde la raíz | `.github/workflows/` ↔ `.github/workflows/ci.yml` |

**Paquetes, lenguajes e imágenes:** el token normalizado coincide si es **exactamente igual** a un alias, en minúsculas. Sin subcadenas: `express-validator` no es `express`.

- **Paquetes:** se quita lo que va desde el primer `[`, `<`, `>`, `=`, `!`, `~`, `;`, `@` (salvo el `@` inicial de un paquete con ámbito) o espacio, y `_` pasa a `-` (`fastapi[standard]>=0.1` → `fastapi`).
- **`requirements.txt`:** se ignoran las líneas que empiezan por `-` o `#`, y se corta cada línea en su primer `#`.
- **Compose:** se quitan las comillas, se saltan las imágenes con `$` y el nombre es lo que queda tras la última `/` y antes de `:` o `@` (`docker.io/library/postgres:17` → `postgres`).
- Lo que no está en el catálogo se ignora. Un archivo que no se puede interpretar (TOML o JSON inválido, anidamiento excesivo) se salta.

**Cambios en el catálogo** (`app/seed/skills.json`, datos semilla, sin migración):
- `.csproj` → `*.csproj` y `.github/workflows` → `.github/workflows/`.
- Docker: `docker-compose.yml`, `docker-compose.yaml`, `compose.yml` y `compose.yaml`.
- El plan revisa el resto y añade los nombres comunes que hoy no se detectan (p. ej. `mongo` como imagen o `google-cloud-storage`). Las habilidades sin ninguna fuente posible (p. ej. `git`) se documentan como no detectables y aparecen como "sin evidencia". Ninguna está en la demo.

### 7.4 Evidencia

Cada coincidencia es una fila de `skill_evidence` con `source = detected`:

| Columna | Valor |
|---|---|
| `provider` | `github` (la columna se queda; GitLab sale en la v0.4) |
| `repository_full_name`, `repository_url` | Los del repo |
| `file_path` | La ruta del archivo; `NULL` si la prueba es un lenguaje |
| `evidence_url` | Enlace directo: al archivo en la rama por defecto (`…/blob/<rama>/<ruta>`), con la rama y la ruta codificadas por segmentos, o, para un lenguaje, al repo |
| `last_activity_at` | La actividad del repo (§7.1) |

- La misma prueba (habilidad, repo y archivo) se guarda una sola vez, aunque coincidan varios alias (índice `uq_skill_evidence_detected_once`).
- Una prueba cuyo nombre de repo, ruta o URL no cabe en su columna se salta, como un fallo del repo (§6.3).
- Los enlaces se construyen con los datos de la API, nunca se inventan.

### 7.5 Determinismo (RNF-BE-20)

Son funciones puras, que se prueban sin red: elegir los repos (a partir del listado y los fijados), elegir los archivos que se leen (a partir del árbol), detectar las habilidades (a partir de los lenguajes, las rutas, el contenido leído y el catálogo) y calcular el nivel (§9). La misma entrada da siempre la misma salida. La descarga queda fuera, detrás del `Protocol` (§10).

### 7.6 Qué significa "fuerte" (H-05)

"Fuerte" significa "**aparece en varios repos con actividad reciente**", no "domina la habilidad". Ningún análisis estático impide el fraude deliberado: dos repos con un `requirements.txt` de una línea, o una copia de un repo ajeno sin marcar como fork, dan "fuerte". Cualquier umbral se supera con relleno. Se acepta como limitación conocida (`docs/decisions.md`, 22 nov). Lo compensan:
- la verificación de la cuenta (§8);
- que cada nivel enlace a su prueba;
- que la decisión sea humana (constitución IV);
- y F2, el mini-reto, como vía para generar evidencia más profunda (`rf.md` §1).

## 8. Propiedad de la cuenta (RF-F1-06; D1)

### 8.1 Flujo

1. Al crear la postulación, la base genera un **código de verificación** propio de esa postulación: 10 caracteres hexadecimales en grupos, p. ej. `7f3a-9c0d-a2` (unos 40 bits). **No lleva la palabra "nexotech"** (H-16): en una bio pública es una cadena sin sentido y no revela que la persona busca trabajo. La respuesta `201` y el seguimiento lo muestran si hay cuenta.
2. El candidato lo pega en la bio de su cuenta de GitHub.
3. Desde su seguimiento pulsa "verificar". Si la cuenta aún no está verificada, el sistema lee su bio y comprueba que contiene el código.
4. Si tiene el código, la cuenta queda `verified` con su fecha. El seguimiento le dice que ya puede quitar el código de su bio.

- El código no es secreto: va a una bio pública. Lo que impide la suplantación es que solo el dueño puede editar esa bio.
- El análisis no espera a la verificación: el perfil se muestra igual, con la etiqueta "propiedad no verificada" (RF-F1-06), y cada habilidad indica si depende de la cuenta sin verificar (§9).
- **Consentimiento** (H-15): la casilla del formulario dice algo como *"Confirmo que esta cuenta es mía y acepto que se analicen sus repos públicos"*. Si alguien usa la cuenta de otra persona, declara en falso. Son datos públicos (regla del evento), y el sistema nunca afirma que la cuenta sea del candidato hasta que se verifica.

### 8.2 Comprobación (H-25, H-26)

- El campo `bio` de `GET /users/{login}`, la misma llamada de 002.
- Coincidencia: la bio contiene el código exacto. Una bio puede tener varios códigos (de varias postulaciones).
- Plazo: el de la comprobación de 002 (`CODE_HOST_VERIFY_TIMEOUT_SECONDS`), porque el candidato espera la respuesta.

Orden de las comprobaciones:

| # | Comprobación | Respuesta |
|---|---|---|
| 1 | Token ausente, vacío o inexistente | `404 application_not_found` (como el seguimiento) |
| 2 | Postulación sin cuenta | `409 application_has_no_accounts` |
| 3 | Más de 5 comprobaciones que llaman al proveedor en 10 minutos para esa postulación | `429 too_many_ownership_checks` |
| 4 | Cuenta ya verificada | `200` sin llamar al proveedor |
| 5 | No se pudo leer la bio | `503 code_host_unavailable` |
| 6 | En otro caso | `200` con el seguimiento y el resultado |

- Resultado de la comprobación: `verified` (tenía el código; queda verificada), `code_not_found` o `user_not_found` (la cuenta ya no existe, H-10), todos con `200`. Un `code_not_found` no es un error del candidato que impida guardar, así que no se usa el `422`, que en 002 significa que no se guardó nada. `unavailable` responde `503` (paso 5).
- Lo que no llama al proveedor (pasos 1, 2 y 4) no cuenta para el límite. El límite va en memoria y por proceso, como el del login (`app/core/rate_limit.py`; riesgo de varias instancias aceptado el 17 nov).
- Dos verificaciones a la vez: vale la primera (la fecha solo se fija si es `NULL`).

### 8.3 Reglas

- **No caduca:** si el candidato borra el código después, la cuenta sigue `verified` (Q6).
- **Es por postulación, no por cuenta** (H-17). El sistema no sabe si dos postulaciones son de la misma persona: el candidato no tiene cuenta y su email nadie lo comprueba. Si la verificación se copiara entre postulaciones, o todas las de una cuenta compartieran código, un impostor que se postula con el mismo usuario quedaría verificado cuando la dueña verifica la suya. **No se debe "arreglar"**: el candidato verifica cada postulación con su propio código, y en la bio caben varios (unos 12 caracteres cada uno; 160 en GitHub).
- El reclutador ve el estado de la cuenta. La puntuación de F3 usa `evidence_level` (spec 004, Q-09).

## 9. Nivel de evidencia (RF-F1-03; H-04)

- Para cada habilidad detectada: número de **repos distintos** donde aparece y fecha de la actividad más reciente entre ellos.
- **Fuerte** si aparece en al menos `EVIDENCE_STRONG_MIN_REPOSITORIES` repos (por defecto 2) y alguno tuvo actividad en los últimos `EVIDENCE_RECENT_ACTIVITY_MONTHS` meses (por defecto 12). **Débil** en cualquier otro caso.
- Se calculan **dos niveles** con la misma función:
  - `evidence_level`: con todos los repos analizados (RF-F1-03).
  - `verified_evidence_level`: el mismo nivel si la cuenta está **verificada**; `null` si no lo está.
  - Si no coinciden, la interfaz marca que la habilidad depende de la cuenta sin verificar. Así, una cuenta ajena sin verificar no infla el nivel a escondidas. Con una sola cuenta, los dos niveles coinciden o el verificado es `null`; se mantienen los dos para no cambiar la forma si vuelve otro proveedor (`rf.md` §10).
- Función pura que recibe las evidencias, si la cuenta está verificada, la fecha actual y los umbrales. **No se guarda** (`data-model.md` M8): se calcula al leer, así que cambia con el paso del tiempo y al verificar una cuenta, sin volver a analizar. Como F3 puntúa con `evidence_level`, su caché solo se queda vieja con el paso del tiempo (`rf.md` §10; spec 004 §7.3).

## 10. Integración con GitHub

- Se amplía el patrón de 002 §6.1 (H-28): un `Protocol` nuevo en `app/core/ports.py` para leer los repos de una cuenta, sus repos fijados y su bio, con la implementación en `app/integrations/github.py`, el doble en `tests/fakes.py` y la dependencia sustituible con `app.dependency_overrides`. **Los tests nunca llaman a la red**; los clientes reales se prueban con `httpx.MockTransport`.
- Los repos fijados solo salen en la API GraphQL de GitHub (`user { pinnedItems }`), con `httpx`. El plan comprobó (23 nov) que el token *fine-grained* funciona con GraphQL.
- Las peticiones van **de una en una**: unas 71 a unos 300 ms son unos 21 s, y no se dispara el límite secundario de GitHub, que penaliza las peticiones simultáneas.
- Timeout de 10 s por petición (RNF-BE-15) y de 60 s por análisis (RNF-BE-11). Al vencer el del análisis, `failed` con `network_error`.
- Mismo cliente HTTP compartido que 002, con el timeout de cada petición fijado por quien llama. El token solo viaja en las peticiones a GitHub (como en 002).
- No se siguen redirecciones: una redirección es un fallo del repo y se salta (§6.3).

### 10.1 Configuración (H-32)

| Variable | Obligatoria | Uso |
|---|---|---|
| `GITHUB_TOKEN` | Sí | El de 002 |
| `ANALYSIS_MAX_REPOSITORIES` | No | Entero ≥ 1; por defecto `10` (§7.1) |
| `EVIDENCE_STRONG_MIN_REPOSITORIES` | No | Entero ≥ 1; por defecto `2` (§9) |
| `EVIDENCE_RECENT_ACTIVITY_MONTHS` | No | Entero ≥ 1; por defecto `12` (§9) |
| `EVIDENCE_LANGUAGE_MIN_SHARE` | No | Porcentaje entero de 1 a 100; por defecto `10` (§7.2) |
| `GITHUB_RATE_LIMIT_RESERVE` | No | Entero ≥ 0; por defecto `1000` (§6.5). `0` desactiva la reserva |

Se documentan en `.env.example` sin valores. Un valor fuera de rango o no entero da `RuntimeError` **al primer uso**, como `CODE_HOST_VERIFY_TIMEOUT_SECONDS` en 002.

## 11. API

Mismas reglas que 001 y 002 (prefijo `/v1`, errores `{"code", "message", "fields"?}`, `Cache-Control: no-store` en lo que usa el token). Todos los cambios son **aditivos**.

### 11.1 Perfil verificado del reclutador (`VerifiedProfile`)

```json
{
  "account": {"username": "laura-dev", "ownership_status": "verified",
              "ownership_verified_at": "2026-11-22T10:00:00Z"},
  "detected_skills": [
    {"skill": {"slug": "fastapi", "name": "FastAPI", "category": "framework"},
     "evidence_level": "strong",
     "verified_evidence_level": "strong",
     "repository_count": 3,
     "last_activity_at": "2026-10-02T12:00:00Z",
     "evidence": [
       {"repository_full_name": "laura-dev/api",
        "repository_url": "https://github.com/laura-dev/api",
        "file_path": "pyproject.toml",
        "evidence_url": "https://github.com/laura-dev/api/blob/main/pyproject.toml"}
     ]}
  ],
  "declared_only_skills": [{"slug": "docker", "name": "Docker", "category": "tool"}]
}
```

- `verified_profile` tiene **siempre esta forma**, nunca `null` (H-21). Sin cuenta: `account: null`, `detected_skills: []` y las declaradas. `analysis_status` explica por qué está vacío.
- `detected_skills` ordenadas por categoría y nombre; el frontend las agrupa por categoría (RF-F1-04). Es `[]` mientras el análisis no esté `completed`.
- Sin `provider` (v0.4): siempre sería `github`, y un campo que no aporta nada sobra en el contrato (como H-16 de 002). Si vuelve otro proveedor, se añade.
- `evidence`: **como mucho 5 pruebas por habilidad** (H-33), de los repos más recientes. `repository_count` es el total.
- `declared_only_skills`: las declaradas que **no** se detectaron. Si una se detecta, prevalece la detectada (RF-F1-07) y aparece solo en `detected_skills`.

### 11.2 Lo que ve el candidato (D4; H-16 de 002)

La misma forma, **sin** `username`, **sin** `ownership_verified_at` y **sin** `evidence` (repos y enlaces):

```json
{
  "account": {"ownership_status": "verified"},
  "detected_skills": [
    {"skill": {"slug": "fastapi", "name": "FastAPI", "category": "framework"},
     "evidence_level": "strong", "verified_evidence_level": "strong",
     "repository_count": 3, "last_activity_at": "2026-10-02T12:00:00Z"}
  ],
  "declared_only_skills": [{"slug": "docker", "name": "Docker", "category": "tool"}]
}
```

**Por qué (Q1):** la spec 002 quitó nombre, email y usuarios del seguimiento para que un enlace filtrado no revele quién se postuló (H-16 de 002). Los nombres de repo y los enlaces (`github.com/<usuario>/…`) lo volverían a revelar. El candidato no pierde nada: ya conoce sus repos.

### 11.3 Cambios en endpoints de 002

| Endpoint | Añade |
|---|---|
| `POST /v1/job-openings/{id}/applications` (`201`) | `ownership_challenge_code` (`null` sin cuenta) |
| `GET /v1/applications/tracking` | `analysis_status`, `analysis_error`, `ownership_challenge_code` (`null` sin cuenta) y `verified_profile` del candidato (§11.2) |
| `GET /v1/recruiter/job-openings/{id}/applications` | `analysis_status` en cada elemento |
| `GET /v1/recruiter/applications/{id}`, y `/stage` y `/reject`, que devuelven el detalle | `analysis_status`, `analysis_error`, `analysis_finished_at` y `verified_profile` (§11.1) |

`declared_skills` sigue en el seguimiento y el detalle con su forma de 002 (todas las declaradas), para no romper el contrato.

### 11.4 Endpoints nuevos

| Método y ruta | Acceso | Qué hace | Requisito |
|---|---|---|---|
| `POST /v1/applications/tracking/ownership-verification` | Público, con `X-Tracking-Token` | Comprueba el código en la bio de la cuenta sin verificar (§8.2) | RF-F1-06 |
| `POST /v1/recruiter/applications/{id}/analysis` | Reclutador | Relanza un análisis `failed` (§6.4). `202` con el detalle | RF-F1-01 |

Respuesta `200` de la verificación: el mismo cuerpo que el seguimiento, más el resultado de la comprobación (`null` si no se llamó al proveedor):

```json
{
  "…": "campos del seguimiento",
  "ownership_check": {"result": "code_not_found"}
}
```

## 12. Códigos de error nuevos

| Código | HTTP | Cuándo |
|---|---|---|
| `analysis_not_relaunchable` | 409 | Relanzar un análisis que no está `failed` (§6.4) |
| `application_has_no_accounts` | 409 | Verificar la propiedad de una postulación sin cuenta de GitHub. El nombre se mantiene: sin GitLab, "sin cuentas" equivale a "sin cuenta de GitHub" |
| `too_many_ownership_checks` | 429 | Más de 5 comprobaciones en 10 minutos (§8.2). Su texto dice que espere 10 minutos; `too_many_attempts` sigue siendo del login |

Se reutilizan `application_not_found`, `code_host_unavailable` y `authentication_required`. Los resultados de la comprobación (`verified`, `code_not_found`, `user_not_found`, `unavailable`), los motivos de `analysis_error`, los niveles y los estados de propiedad tienen su texto en español e inglés en el frontend (constitución IX).

## 13. Datos

### 13.1 Migración

Sobre `applications`, compatible con el código de la versión anterior (regla nueva de `data-model.md` §5, H-01):

| Columna | Tipo | Reglas |
|---|---|---|
| `ownership_challenge_code` | varchar(16) | NN. **La genera la base** con un valor por defecto aleatorio calculado en SQL, a partir de `gen_random_uuid()`, como los `id` (`data-model.md` M1). Postgres lo calcula fila a fila al añadir la columna, así que las filas existentes reciben su código sin paso aparte. **Sin `CHECK`**: el código de 002 no conoce la columna y sus inserciones siguen funcionando durante el despliegue y en una vuelta atrás. Las postulaciones sin cuenta también tienen código, pero la API lo devuelve como `null` |
| `github_ownership_verified_at` | timestamptz | Opcional. `CHECK`: solo si existe `github_username`. Sin columna para GitLab (v0.4) |
| `analysis_attempts` | integer | NN, por defecto 0. Veces que ha empezado el análisis desde el último relanzamiento manual (§6.1, §6.2) |

`data-model.md` se actualiza: §3.5, §5 y §6.

### 13.2 Seed de demo (H-19; cambia Q5)

Cuentas reales del equipo, nunca de terceros (RNF-BE-31). No se crean cuentas para la demo: los términos de GitHub no permiten más de una cuenta gratuita por persona, salvo cuentas máquina. El motivo de Q5 (no depender de lo que el equipo suba) lo cubren los repos fijados (§7.1).

| Postulación | Cuenta | Para qué |
|---|---|---|
| En vivo (no la crea el seed) | La de Raúl | Pasos 3 y 4: postularse, ver "no verificada", verificar y ver el perfil |
| Seed | La de Aniel, verificada con el flujo real al preparar la demo | Un candidato con pruebas reales y la etiqueta "verificada" |
| Seed | Ninguna; dos o tres candidatos solo con habilidades declaradas, distintas entre sí | Variedad en la lista ordenada del paso 5. Uno se descarta en el paso 6 y abre su enlace en el paso 7 |

- Ninguna cuenta se repite entre la postulación en vivo y el seed: la reclutadora vería dos candidatos con el mismo perfil. Si otro miembro del equipo acepta, su cuenta se añade sin verificar.
- Una opción `--with-demo-applications` crea las postulaciones del seed en `pending`; el barrido de producción las analiza solo (§6.2).
- El seed muestra el **enlace de seguimiento de cada postulación una sola vez en la pantalla** de quien lo ejecuta, como la confirmación al candidato; nunca en un log. Si se pierden, se borran esas postulaciones y se vuelve a ejecutar.
- El seed **no marca nada como verificado**: sería un dato falso. La verificación se hace con el flujo real.
- Cada persona fija en su perfil los repos que quiere mostrar.

## 14. Privacidad y logs (RNF-BE-29)

- Igual que 002 §12, y además: nunca se registran nombres de repo, rutas, URL de evidencia, la bio ni el código de verificación.
- La bio solo se lee para buscar el código: **no se guarda**.
- Del contenido de los archivos solo se guardan las evidencias (§7.4).
- El seguimiento no devuelve usuarios, repos ni enlaces (§11.2).
- El código de verificación es neutro y el candidato sabe que puede quitarlo en cuanto se verifique (§8.1).

## 15. Demo y trazabilidad (constitución II; H-04 de 002)

Aplicado en `rf.md` (§3, §6, §7 y RF-F1-04) y `producto.md` §3 en este MR de docs:
- **Paso 3:** "Una candidata se postula con su usuario de GitHub, añade a su bio el código que le muestra la confirmación y verifica que la cuenta es suya."
- **Trazabilidad:** paso 3 → RF-B-07, RF-F1-06 y RF-F1-07.
- **D4** decidida con Q1.

**Orden en vivo para enseñar la verificación (H-19):**
1. Raúl se postula con su GitHub.
2. La reclutadora abre la postulación: ve el perfil y "propiedad no verificada". Se explica que, ahora mismo, cualquiera podría haber puesto ese usuario.
3. Raúl pega el código en su bio, espera el tiempo medido en el ensayo y pulsa "verificar".
4. La reclutadora recarga y ve "propiedad verificada".

Se descarta enseñar "no verificada" con la cuenta de un tercero, p. ej. una persona conocida: lo prohíbe RNF-BE-31, obligaría a marcar en falso "esta cuenta es mía" (§8.1) y expone a una persona real sin su permiso.

**Preparación** (`docs/checklist-entrega.md`): comprobar la cuota de GitHub; medir en el ensayo cuánto tarda la bio en reflejarse; tener la postulación del seed ya analizada y verificada como plan B; fijar los repos de las cuentas del equipo y guardar los enlaces del seed.

## 16. Interfaz (contrato mínimo para el frontend)

El detalle va en `specs/003-perfil-verificado/frontend/`.

- **Formulario de postulación**, antes de enviar:
  - aviso de que se analizan primero los repos fijados en el perfil de GitHub (el análisis empieza al crear la postulación);
  - aviso de que solo se analizan los repos de la cuenta personal, no los de organizaciones;
  - la casilla de consentimiento con el texto de §8.1.
- **Confirmación:** si hay cuenta, muestra el código con un botón para copiarlo y explica que se pega en la bio y se verifica desde el seguimiento.
- **Seguimiento:**
  - El estado del análisis: pendiente o en curso, completado o fallido con su motivo.
  - Si está `completed`, el perfil de §11.2 agrupado por categoría, y las declaradas aparte con la etiqueta "declarada, sin verificar".
  - El bloque de verificación muestra:
    - el código y el botón "verificar";
    - el resultado de la comprobación, con un mensaje propio para `code_not_found`, `user_not_found` y `unavailable`;
    - el estado de la cuenta;
    - los avisos: "este código es solo para esta postulación", "si acabas de cambiar tu bio, puede tardar hasta un minuto en verse", y que puede quitar el código antes de verificar y una vez verificado.
  - Ante `429`, explica que espere 10 minutos.
- **Panel:**
  - El listado muestra el estado del análisis.
  - El detalle muestra:
    - el perfil de §11.1, cada habilidad con su nivel, sus pruebas y la marca si depende de la cuenta sin verificar;
    - "propiedad verificada" o "propiedad no verificada" en la cuenta;
    - si el análisis falló, su motivo y el botón "relanzar" (solo con `failed`);
    - mientras esté `pending` o `running`, ese estado en lugar de un perfil vacío (RF-F1-04).
- **Actualización automática** (H-22): mientras el análisis esté `pending` o `running`, el detalle del panel y el seguimiento consultan cada 5 s si terminó y dejan de hacerlo al terminar. A los 2 minutos paran y ofrecen recargar. La verificación de la cuenta no se actualiza sola en el panel: la reclutadora recarga.
- Se dice "sin evidencia", nunca "no sabe" (constitución IV).
- Los enlaces de evidencia se abren en una pestaña nueva con `rel="noopener noreferrer"`.

## 17. Decisiones de producto (21 nov; Q2 y Q5 revisadas el 22 nov)

| # | Pregunta | Decisión |
|---|---|---|
| Q1 | D4: ¿qué ve el candidato de su perfil? | **Habilidades con nivel, sin repos ni enlaces** (§11.2). Mostrarlo todo revela la identidad si el enlace se filtra (H-16 de 002); no mostrar nada le quita al candidato lo que le aporta valor |
| Q2 | ¿Cómo se recuperan los análisis que corta un despliegue o una instancia parada? | **Barrido automático** con reclamo atómico y tope de intentos (§6.2; H-02). La v0.2 decía relanzar a mano y un comando; el motivo para descartar el arranque (duplicados con varias instancias) no se sostiene con el reclamo atómico |
| Q3 | ¿Cómo se protege la cuota de GitHub? | **Reserva de cuota** (§6.5). Un límite por IP o un tope global bloquean a usuarios legítimos |
| Q4 | Si falla una de las dos cuentas, ¿qué se guarda? | **Nada: `failed`** (§6.3). Guardar lo de una cuenta necesita un estado parcial por cuenta |
| Q5 | ¿Qué cuentas usa el seed de demo? | **Las del equipo, con los repos fijados, y candidatos solo con habilidades declaradas** (§13.2; H-19). La v0.2 decía una cuenta creada para la demo, que los términos de GitHub no permiten |
| Q6 | ¿La verificación se pierde si el candidato borra el código? | **No caduca** (§8.3) |

## 18. Criterios de aceptación

Cada criterio tiene al menos un test (constitución VII, RNF-BE-19), con el id en su nombre o en su docstring. La selección, la detección y el nivel se prueban sin red, sin base de datos y sin dobles de red (RNF-BE-20); el análisis, con el doble del `Protocol`; los clientes, con `httpx.MockTransport`.

### RF-F1-01 · Análisis de repositorios públicos · I

**Por qué:** sin análisis no hay perfil verificado ni matching; tiene que funcionar sin hacer esperar al candidato y recuperarse de fallos sin intervención técnica.

- CA-F1-01-01 · Cuando se crea una postulación con cuenta, el sistema debe pedir el análisis al lanzador y la API debe responder `201` sin esperarlo.
- CA-F1-01-02 · Mientras el análisis se ejecuta, la postulación debe estar en `running` con `analysis_started_at` y sin `analysis_error` ni `analysis_finished_at`; al terminar bien, en `completed` con `analysis_finished_at`, y debe llamarse a `on_analysis_saved` antes del commit.
- CA-F1-01-03 · El análisis debe elegir como máximo `ANALYSIS_MAX_REPOSITORIES` repos, propios, que no sean forks ni archivados: primero los fijados y después los de actividad más reciente, sin repetir, desempatando por nombre, solo de la primera página del listado.
- CA-F1-01-04 · Si la cuenta no tiene repos analizables, o no existe, entonces el análisis debe terminar `failed` con `no_public_repos`; si los tiene, `completed`.
- CA-F1-01-05 · Si al pedir el árbol, los lenguajes o un archivo de un repo el proveedor responde `404`, `409` o una redirección, entonces el análisis debe saltar ese repo o archivo y seguir.
- CA-F1-01-06 · Si una petición da `5xx`, timeout o error de red, entonces el sistema debe reintentarla una vez; si vuelve a fallar, el análisis debe terminar `failed` con `network_error` sin guardar evidencias detectadas.
- CA-F1-01-07 · Si falla el listado de repos, el token es rechazado (`401`) o se agota el límite, entonces el análisis debe terminar `failed` enseguida con `unexpected_error` o `rate_limited`, sin guardar evidencias detectadas.
- CA-F1-01-08 · Si a GitHub le quedan menos de `GITHUB_RATE_LIMIT_RESERVE` peticiones antes o durante el análisis, entonces el análisis debe detenerse y terminar `failed` con `rate_limited`.
- CA-F1-01-09 · Si el análisis supera 60 s, entonces el sistema debe cortarlo y dejar el análisis `failed` con `network_error`.
- CA-F1-01-10 · *Eliminado en la v0.4:* con una sola cuenta no hay análisis en paralelo.
- CA-F1-01-11 · Si la consulta de repos fijados falla, entonces el análisis debe seguir con los repos recientes y registrar un aviso.
- CA-F1-01-12 · Cuando el reclutador relanza un análisis `failed`, la API debe responder `202`, `analysis_attempts` debe volver a empezar y al terminar las evidencias `detected` deben ser las nuevas, sin tocar las `declared`.
- CA-F1-01-13 · Si el reclutador relanza un análisis `completed`, `not_applicable`, `pending` o `running`, entonces la API debe responder `409 analysis_not_relaunchable`.
- CA-F1-01-14 · Si dos relanzamientos de la misma postulación llegan a la vez, entonces la API debe responder `202` a uno y `409` al otro, nunca `500`.
- CA-F1-01-15 · Cuando el barrido encuentra un análisis `running` desde hace más de 5 minutos o `pending` creado hace más de 5 minutos que ha empezado menos de 3 veces, debe reclamarlo y relanzarlo; si ha empezado 3 veces, debe dejarlo `failed` con `unexpected_error`.
- CA-F1-01-16 · Si dos instancias hacen el barrido a la vez, entonces cada análisis atascado debe relanzarse una sola vez.
- CA-F1-01-17 · Si al guardar un análisis su `analysis_started_at` ya no coincide con el de la postulación, entonces el sistema debe descartar su resultado y no modificar la postulación.
- CA-F1-01-18 · Mientras haya 3 análisis en curso en un proceso, los siguientes deben esperar en `pending` sin empezar.
- CA-F1-01-19 · Cuando termina un análisis, el sistema debe registrar su duración, el número de peticiones y los repos y archivos saltados, sin datos del candidato.
- CA-F1-01-20 · Cuando se guarda un análisis `completed` o `failed`, el sistema debe llamar a `on_analysis_saved` dentro de la misma transacción, antes del commit. Si `on_analysis_saved` falla, entonces el sistema debe revertir la transacción entera, dejar la postulación en `running` para que la reintente el barrido y registrar el error en el log sin datos del candidato.

### RF-F1-02 · Detección de habilidades con evidencia · I

**Por qué:** es la tesis del producto: cada habilidad tiene que poder comprobarse con un enlace a código real.

- CA-F1-02-01 · Cuando un lenguaje ocupa al menos `EVIDENCE_LANGUAGE_MIN_SHARE` % de los bytes de un repo y su nombre en minúsculas es un alias, la detección debe devolver esa habilidad con `file_path` nulo y el enlace al repo; si ocupa menos, no debe devolverla.
- CA-F1-02-02 · Cuando `requirements.txt`, `pyproject.toml` o `package.json` declaran un paquete cuyo nombre normalizado es un alias, la detección debe devolver esa habilidad con la ruta del archivo y su enlace directo.
- CA-F1-02-03 · Cuando el árbol tiene un archivo que coincide con un alias de forma `nombre`, `*.ext` o `carpeta/`, la detección debe devolver esa habilidad sin leer el archivo.
- CA-F1-02-04 · Cuando un compose (con cualquiera de sus cuatro nombres) declara `image: postgres:17`, la detección debe devolver `postgresql`.
- CA-F1-02-05 · La detección no debe devolver nada por coincidencias parciales (`express-validator`), por tokens fuera del catálogo, por archivos más allá del primer nivel, por líneas de `requirements.txt` que empiezan por `-` o `#`, ni por imágenes con `$`.
- CA-F1-02-06 · El análisis debe leer como máximo 5 archivos por repo, primero los de la raíz, y hacer como máximo 150 peticiones REST a GitHub por análisis.
- CA-F1-02-07 · Si un archivo supera 100 KB o no se puede interpretar, entonces la detección debe ignorarlo sin fallar el análisis.
- CA-F1-02-08 · Si un nombre de repo, una ruta o una URL de evidencia no cabe en su columna, entonces el análisis debe saltar esa prueba y seguir.
- CA-F1-02-09 · La URL de evidencia debe llevar la rama y la ruta codificadas por segmentos (p. ej. una ruta con espacios o una rama con `/`).
- CA-F1-02-10 · La selección de repos y archivos y la detección deben devolver siempre el mismo resultado para la misma entrada.
- CA-F1-02-11 · Con una copia de los datos de los repos fijados de las cuentas de la demo, la detección debe devolver FastAPI y PostgreSQL. Docker no tiene prueba en esos repos (se usó por primera vez en este proyecto, que no es público): el candidato de la demo lo declara y debe aparecer en `declared_only_skills`.

### RF-F1-03 · Nivel de evidencia por habilidad · I

**Por qué:** una dependencia en un repo abandonado no vale lo mismo que en varios proyectos recientes; el nivel resume eso sin opinar.

- CA-F1-03-01 · Cuando una habilidad aparece en al menos 2 repos distintos y alguno tuvo actividad en los últimos 12 meses, su nivel debe ser `strong`; en cualquier otro caso, `weak`.
- CA-F1-03-02 · Varias evidencias del mismo repo deben contar como un solo repo.
- CA-F1-03-03 · Con otros valores de `EVIDENCE_STRONG_MIN_REPOSITORIES` y `EVIDENCE_RECENT_ACTIVITY_MONTHS`, el nivel debe usar esos umbrales.
- CA-F1-03-04 · `verified_evidence_level` debe ser `null` mientras la cuenta no esté verificada, igual a `evidence_level` cuando lo esté, y cambiar al verificar la cuenta sin volver a analizar.

### RF-F1-04 · Vista del perfil verificado · I

**Por qué:** el reclutador tiene que poder abrir la prueba en un clic; el candidato, saber qué se vio de su código.

- CA-F1-04-01 · El detalle del reclutador debe devolver las habilidades detectadas ordenadas por categoría y nombre, cada una con sus dos niveles, su número de repos, su actividad más reciente y como mucho 5 pruebas con enlace, de los repos más recientes.
- CA-F1-04-02 · Mientras el análisis no esté `completed`, el detalle y el seguimiento deben devolver `detected_skills: []` con su `analysis_status`, y la interfaz debe mostrar ese estado en lugar de un perfil vacío.
- CA-F1-04-03 · El listado del reclutador debe incluir `analysis_status` en cada postulación.
- CA-F1-04-04 · El seguimiento debe devolver el perfil de §11.2 y no debe incluir usuarios, nombres de repo, enlaces de evidencia ni fechas de verificación.
- CA-F1-04-05 · `verified_profile` debe tener siempre la misma forma, también en una postulación sin cuenta (`account: null`).
- CA-F1-04-06 · `/stage` y `/reject` deben devolver el detalle con los campos nuevos de §11.3.
- CA-F1-04-07 · Mientras el análisis esté `pending` o `running`, el detalle del panel y el seguimiento deben consultar cada 5 s y dejar de hacerlo al terminar o a los 2 minutos, ofreciendo entonces recargar.
- CA-F1-04-08 · Cuando `evidence_level` y `verified_evidence_level` de una habilidad no coinciden, el panel debe marcar que depende de la cuenta sin verificar.
- CA-F1-04-09 · El panel debe mostrar el botón "relanzar" solo con el análisis `failed`.
- CA-F1-04-10 · Los enlaces de evidencia deben abrirse en una pestaña nueva con `rel="noopener noreferrer"`.

### RF-F1-06 · Verificación de propiedad de la cuenta · I

**Por qué:** sin ella, cualquiera puede postularse con el usuario de otra persona y presentar su código como propio (D1).

- CA-F1-06-01 · Cuando se crea una postulación con cuenta, la respuesta debe incluir su código de verificación, de 10 caracteres hexadecimales en grupos y sin la palabra "nexotech"; sin cuenta, `null`.
- CA-F1-06-02 · Cuando la bio de la cuenta de GitHub contiene el código y el candidato pide verificar, el sistema debe marcar la cuenta como `verified` con su fecha.
- CA-F1-06-03 · Si la bio no tiene el código o la cuenta ya no existe, entonces la API debe responder `200` con el seguimiento y el resultado (`code_not_found` o `user_not_found`), y la cuenta debe seguir `not_verified`.
- CA-F1-06-04 · Si no se pudo leer la bio, entonces la API debe responder `503 code_host_unavailable`.
- CA-F1-06-05 · Si la cuenta ya está verificada, entonces la API debe responder `200` sin llamar al proveedor y sin contar para el límite.
- CA-F1-06-06 · Si se piden más de 5 comprobaciones que llaman al proveedor para la misma postulación en 10 minutos, entonces la API debe responder `429 too_many_ownership_checks`.
- CA-F1-06-07 · Cuando una cuenta se verifica en una postulación, la misma cuenta en otra postulación debe seguir `not_verified`.
- CA-F1-06-08 · Si llegan dos verificaciones a la vez, entonces la fecha de verificación debe ser la de la primera.
- CA-F1-06-09 · Mientras una cuenta no esté verificada, el panel debe mostrar el perfil con la etiqueta "propiedad no verificada".
- CA-F1-06-10 · La bio no debe guardarse ni aparecer en el log.
- CA-F1-06-11 · La confirmación debe mostrar el código con un botón para copiarlo, y el bloque de verificación debe mostrar el resultado y los avisos de §16.
- CA-F1-06-12 · La casilla de consentimiento debe decir que la cuenta es del candidato.

### RF-F1-07 · Habilidades declaradas · I

- CA-F1-07-03 · Si una habilidad está declarada y además se detecta, entonces el perfil debe mostrarla solo entre las detectadas.
- CA-F1-07-04 · Las habilidades declaradas sin detectar deben aparecer en `declared_only_skills`, y `declared_skills` debe seguir con todas las declaradas.

### Criterios de API

Continúan la numeración de 002.

- CA-API-36 · Relanzar una postulación inexistente o con id no UUID → `404 application_not_found`; `POST …/analysis` sin sesión → `401` (se añade al test parametrizado).
- CA-API-37 · Verificar con token ausente, vacío o inexistente → el mismo `404 application_not_found`; postulación sin cuenta → `409 application_has_no_accounts`. Las respuestas llevan `Cache-Control: no-store`.
- CA-API-38 · Respuestas de GitHub con `MockTransport` al listar repos, pedir los fijados (GraphQL), los lenguajes, el árbol y los archivos: `401`, límite agotado, `5xx` (con su reintento), timeout, repo vacío, redirección y respuesta inesperada, cada una con su clase de §6.3.
- CA-API-39 · Con `caplog` en DEBUG, un análisis completo, uno fallido, una verificación con éxito y otra con `code_not_found` no dejan en el log el usuario, nombres de repo, rutas, URL, la bio, el código de verificación ni el token.
- CA-API-40 · La migración pasa `upgrade` → `alembic check` → `downgrade` → `upgrade`; las postulaciones existentes reciben códigos distintos, y una inserción sin `ownership_challenge_code`, como la del código de 002, recibe uno de la base.
- CA-API-41 · Un valor fuera de rango o no entero en las variables de §10.1 da `RuntimeError` al primer uso; `GITHUB_RATE_LIMIT_RESERVE=0` es válido.
- CA-API-42 · *Eliminado en la v0.4:* GitLab sale del MVP.

## 19. Filas de `rf.md` §10

Regla de `docs/AGENTS.md`: cada fila dirigida a F1 se incorpora o se rechaza con su motivo, y después se borra de la tabla.

| Fila | Decisión | Dónde |
|---|---|---|
| RF-B-08 (perfil en el seguimiento; D4) | Incorporada (Q1: sin repos ni enlaces) | §11.2, §11.3 |
| RF-B-09 (`analysis_status` y `analysis_error` en el panel) | Incorporada | §11.3 |
| RF-F1-01 (rellenar `on_application_created`, ampliar el cliente, analizar los pendientes, `analysis_status` en el seguimiento) | Incorporada; los pendientes los recoge el barrido | §4, §6.2, §10, §11.3 |
| RF-F1-06 (implementarla; demo y trazabilidad) | Incorporada | §8, §15 |
| RNF-BE-11, RNF-BE-15 (cuota de GitHub) | Incorporada (Q3: reserva de cuota), con riesgo residual aceptado | §6.5 |
| Postulaciones de demo en el seed | Incorporada (Q5 revisada: cuentas del equipo) | §13.2 |

**Filas nuevas o ampliadas** en `rf.md` §10:
- Para F3: rellenar `on_analysis_completed`; decidir si la puntuación usa `evidence_level` o `verified_evidence_level` y, si usa el verificado, recalcular al verificar; la caché de `fit_score` se queda vieja con el paso del tiempo (H-20). *Resuelto en la spec 004 (24 nov): `evidence_level` (Q-09) y `on_analysis_saved` dentro de la transacción (Q-10); la caché vieja se acepta hasta después del MVP.*
- Para F6: si el análisis estaba fallido al descartar, decidir cómo avisar al reclutador (H-34).
- Después del MVP: volver a analizar un análisis `completed` (H-24), y volver a añadir GitLab (v0.4).

## 20. Dependencias y cambios en código existente

- **Spec 002 (v0.5, sin GitLab):** `CodeHostVerifier`, el cliente de GitHub de `app/integrations/`, el cliente HTTP compartido, `on_application_created`, el seguimiento y el panel. F1 se implementa cuando 002 esté en `main`.
- **Sin dependencias nuevas:** `httpx` ya es de producción (002), también para la consulta GraphQL; `tomllib` y `json` son de la biblioteca estándar.
- **Datos:** una migración (§13.1) y alias del catálogo revisados (§7.3).
- **Docs que cambian en este MR:** `rf.md` (§3, §4.2, §6, §7 y §10), `producto.md` §3, `data-model.md` (§3.5, §5 y §6), `rnf-backend.md` (RNF-BE-30), `docs/decisions.md`, `docs/AGENTS.md` (lista de `docs/`), el nuevo `docs/checklist-entrega.md` y la constitución v0.6 (glosario, en un commit propio).
- **Variables nuevas en `.env.example`:** las de §10.1.

## 21. Rendimiento

- El análisis de 10 repos termina en ≤ 60 s y hace ≤ 150 peticiones a GitHub (RNF-BE-11). Se mide con el log de §6.3 en producción, con las cuentas del seed.
- El detalle del reclutador y el seguimiento siguen en ≤ 300 ms (RNF-BE-09): evidencias y habilidades con `selectinload`, sin N+1, el nivel calculado en memoria y como mucho 5 pruebas por habilidad.
- Crear una postulación sigue en ≤ 2 s (RNF-BE-10): la base genera el código y el análisis no hace esperar a la respuesta.

## 22. Resolución de la revisión QA (ronda 1)

Resumen de los 36 hallazgos de `archive/findings-r1.md`, todos resueltos el 21 y 22 de noviembre.

| ID | Decisión | Dónde |
|---|---|---|
| H-01 | La base genera el código, sin `CHECK`; regla de migraciones compatibles | §13.1 |
| H-02 | Barrido automático con reclamo atómico y tope de intentos (cambia Q2) | §6.2 |
| H-03 | Cada análisis comprueba al guardar que sigue siendo el vigente | §6.1 |
| H-04 | Dos niveles: con todas las cuentas y solo con las verificadas | §9 |
| H-05 | Limitación documentada y umbral para lenguajes | §7.2, §7.6 |
| H-06 | 10 repos por cuenta, primero los fijados; cuentas en paralelo | §7.1, §10 |
| H-07 | Tres clases de fallo y un reintento | §6.3 |
| H-08 | Un repo vacío se salta | §6.3 |
| H-09 | Una redirección se salta | §6.3, §10 |
| H-10 | Una cuenta que ya no existe cuenta como sin repos; `user_not_found` al verificar | §6.3, §8.2 |
| H-11 | Tres formas de alias; nombres de compose; criterio de la demo | §7.2, §7.3 |
| H-12 | Un lanzador, 3 análisis a la vez, la base solo para reclamar y guardar | §6.2 |
| H-13 | Sin comando manual: lo cubre el barrido | §6.2 |
| H-14 | Campos al reclamar y guardado en una transacción | §6.1 |
| H-15 | Texto del consentimiento: la cuenta es del candidato | §8.1 |
| H-16 | Código neutro y aviso para quitarlo | §8.1 |
| H-17 | Un código por postulación, sin compartir la verificación | §8.3 |
| H-18 | Lista de comprobación previa a la demo | §6.5, §15 |
| H-19 | Cuentas del equipo y candidatos sin cuenta (cambia Q5) | §13.2, §15 |
| H-20 | Caché de F3, anotado en `rf.md` §10 | §9, §19 |
| H-21 | `declared_only_skills`, forma fija y versión del candidato | §11.1, §11.2 |
| H-22 | Criterios para todas las reglas; actualización automática | §16, §18 |
| H-23 | Solo repos de la cuenta personal, con aviso | §3, §7.1, §16 |
| H-24 | No se vuelve a analizar un `completed`; anotado para después | §3, §19 |
| H-25 | Verificación con `200` y resultado por cuenta; orden de comprobaciones | §8.2, §11.4 |
| H-26 | Código propio `too_many_ownership_checks` | §12 |
| H-27 | Valores que no caben se saltan; URL codificada | §7.4 |
| H-28 | GitLab solo mira la raíz | §7.2 |
| H-29 | Desempate por nombre y una sola página | §7.1, §7.5 |
| H-30 | Nombres comunes en el catálogo; no detectables documentadas | §7.3 |
| H-31 | Reglas de lectura de `requirements.txt` y compose | §7.3 |
| H-32 | Validación al primer uso; enteros; la reserva admite 0 | §10.1 |
| H-33 | Como mucho 5 pruebas por habilidad | §11.1 |
| H-34 | Sin restricción al relanzar; anotado para F6 | §6.4, §19 |
| H-35 | Glosario (constitución v0.6) y cuatro decisiones en `docs/decisions.md` | §5, §20 |
| H-36 | Textos desfasados corregidos | — |
