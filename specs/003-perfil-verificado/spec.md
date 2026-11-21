# Spec 003 · Perfil verificado desde GitHub/GitLab (F1)

Versión 0.2 · 21 de noviembre de 2026 · Raúl y Aniel
Ruta en el repo: `specs/003-perfil-verificado/spec.md` (plan y tareas en `specs/003-perfil-verificado/backend/` y `specs/003-perfil-verificado/frontend/`)

Estado: **en revisión** (pasa a *aprobada* cuando los dos la aprueben en el MR; constitución I)

La v0.2 recoge las decisiones Q1 a Q6 (21 nov), todas con la opción recomendada en la v0.1 (§17).

Se escribe mientras se implementa el backend de la spec 002. Se apoya en la spec 002 y en lo que su rama ya tiene en commits (el puerto `CodeHostVerifier`, los clientes de GitHub y GitLab y `on_application_created`). Si al cerrar 002 se aplaza algo a F1 (`rf.md` §10), se incorpora aquí antes de aprobarla.

## 1. Objetivo

Tras postularse con su usuario de GitHub o GitLab, el sistema analiza en segundo plano los repos públicos de la candidata, detecta las habilidades del catálogo con un enlace a cada prueba y calcula para cada una un nivel de evidencia (fuerte o débil). La candidata demuestra que la cuenta es suya añadiendo un código a su bio. La reclutadora ve el perfil verificado en la postulación, con el estado del análisis y si la propiedad está verificada, y puede relanzar un análisis fallido.

El núcleo (detección y nivel de evidencia) es determinista: funciones puras, sin red, sin base de datos y sin LLM (constitución III). Esta spec no usa LLM.

**Cubre:** RF-F1-01, RF-F1-02, RF-F1-03, RF-F1-04, RF-F1-06 y RF-F1-07 (la regla "prevalece la detectada" en la vista), de `specs/000-mvp/rf.md`. Completa la parte de F1 de RF-B-08 (perfil en el seguimiento) y de RF-B-09 (estado del análisis en el panel).
**Pasos de la demo:** 3 (la candidata se postula y verifica su cuenta, ver §15) y 4 (perfil verificado).

## 2. Alcance

- Análisis de los repos públicos en segundo plano, con sus estados y motivos de fallo.
- Detección de habilidades con evidencia y nivel de evidencia por habilidad.
- Verificación de la propiedad de la cuenta con un código en la bio.
- Perfil verificado en el detalle del reclutador y en el seguimiento del candidato.
- Estado del análisis en el listado y el detalle del reclutador, y relanzar el análisis.
- Protección de la cuota de GitHub ante abuso.
- Analizar las postulaciones que ya estén en `pending` al desplegar F1.
- Postulaciones de demo en el seed, con cuentas del equipo.

## 3. Fuera del alcance

- **RF-F1-05**, el resumen en lenguaje natural (deseable). Constitución II: primero los imprescindibles de F1, F3 y F6.
- Calcular la puntuación y la explicación del encaje (F3). Esta spec solo deja el punto de extensión `on_analysis_completed` (§4).
- Repos privados, ejecutar el código del candidato y OAuth (`rf.md` §5).
- Leer archivos que no estén en la lista cerrada de §7.2, o leerlos más allá del primer nivel de carpetas.
- Volver a analizar un análisis `completed` (solo se relanza uno fallido o atascado, §6.4).
- Quitar la verificación si el candidato borra después el código de su bio (§8.3).
- Una cola de trabajos o un proceso aparte para los análisis (§6.2).

**Regla de contrato (H-08 de 002):** nada que dependa de F3 o F6 entra en el contrato de esta spec. Todo lo que añade es aditivo.

## 4. Puntos de extensión

| Función | Cuándo se llama | Estado |
|---|---|---|
| `on_application_created(application_id)` | Tras crear una postulación con al menos una cuenta (spec 002 §4) | **Se rellena aquí:** lanza el análisis en segundo plano |
| `on_analysis_completed(application_id)` | **Nuevo.** Tras guardar un análisis `completed` | Vacío. Lo rellena F3 (RF-F3-01: "se recalcula cuando termina o se relanza el análisis") |

Mismo patrón que `on_requirements_changed` en 001 y los dos de 002, que se mantuvieron en la revisión de 002 (H-08). Si `on_analysis_completed` falla, el análisis sigue `completed` y el error va al log, sin datos del candidato.

## 5. Convenciones

- Mismas convenciones que las specs 001 y 002: prioridad I/D, identificadores en inglés, ningún texto visible en el código, criterios EARS con sujeto explícito y verbo "debe".
- Criterios: `CA-F1-01-NN` a `CA-F1-04-NN`, `CA-F1-06-NN` y `CA-F1-07-NN` (continúa en `-03`, porque 002 usó `-01` y `-02`). Los criterios de API continúan la numeración de 002: `CA-API-36` en adelante.
- Valores: `AnalysisStatus` = `pending` / `running` / `completed` / `failed` / `not_applicable`; `AnalysisError` = `no_public_repos` / `rate_limited` / `network_error` / `unexpected_error`; `EvidenceLevel` = `strong` / `weak`; `OwnershipStatus` = `verified` / `not_verified` (nuevo, §8).

## 6. Análisis (RF-F1-01)

### 6.1 Estados

```
pending ──→ running ──→ completed
               │
               └──────→ failed ──(relanzar)──→ running
not_applicable   (sin cuentas; nunca cambia)
```

| Estado | Cuándo |
|---|---|
| `pending` | Postulación creada con alguna cuenta; el análisis aún no empezó |
| `running` | El análisis empezó (`analysis_started_at` fijado) |
| `completed` | Terminó bien en todas las cuentas. Puede no haber detectado ninguna habilidad |
| `failed` | Falló con un motivo (§6.3). `analysis_error` presente (lo exige el `CHECK`) |
| `not_applicable` | Sin cuentas (spec 002) |

- Se guardan `analysis_started_at` y `analysis_finished_at` (miden RNF-BE-11).
- Un análisis se ejecuta **una sola vez a la vez** por postulación: pasar a `running` se hace con la fila bloqueada (`SELECT … FOR UPDATE`, mismo patrón que las etapas en 002 §8) y comprobando el estado leído.
- Con dos cuentas, se analizan las dos dentro del mismo análisis. El resultado es uno solo (§6.3).

### 6.2 Ejecución en segundo plano

- `on_application_created` lanza el análisis **en el mismo proceso de la API**, después de responder `201`, sin cola ni dependencias nuevas (constitución X). La respuesta al candidato no espera (RNF-BE-10).
- **Riesgo que esto implica:** cada merge a `main` despliega (RNF-BE-26) y reinicia el proceso, y FastAPI Cloud puede parar o pausar una instancia inactiva. Un análisis en curso se pierde y la postulación se queda en `pending` o `running`. Se cubre con dos mecanismos:
  1. **Análisis atascado:** `pending` o `running` desde hace más de 5 minutos (un análisis dura como máximo 60 s, RNF-BE-11) cuenta como atascado, y el reclutador lo puede relanzar como uno fallido (§6.4).
  2. **Comando de pendientes:** `python -m app.scripts.analyze_pending` analiza, uno a uno, todas las postulaciones en `pending` y las atascadas. Se ejecuta a mano tras desplegar F1 (cubre las creadas antes de F1 y las que dejó así un fallo del punto de extensión, `rf.md` §10) y tras cargar el seed de demo.
- Se descarta analizar los pendientes al arrancar la API: con varias instancias (`docs/decisions.md`, 20 nov), cada una lanzaría los mismos análisis.

### 6.3 Resultado y motivos de fallo

| Situación | Resultado | `analysis_error` |
|---|---|---|
| Todas las cuentas analizadas, con o sin habilidades detectadas | `completed` | — |
| Ninguna cuenta tiene repos que cumplan §7.1 (todos son forks, archivados o no hay) | `failed` | `no_public_repos` |
| Una cuenta tiene repos y la otra no | `completed` (con lo de la primera) | — |
| Límite de la API alcanzado o reserva de cuota (§6.5) | `failed` | `rate_limited` |
| Timeout, error de red o `5xx` del proveedor | `failed` | `network_error` |
| Cualquier otra respuesta no prevista, o un error interno | `failed` | `unexpected_error` |

- Si falla cualquier cuenta, el análisis entero es `failed` y **no se guarda ninguna evidencia detectada**: un perfil a medias sin aviso haría creer al reclutador que falta una habilidad que estaba en la otra cuenta. Relanzar analiza las dos.
- Mismo criterio de logs que 002 §6.3: proveedor, código HTTP y motivo; nunca el usuario, los nombres de repo ni las URL.
- Al terminar, un log INFO por análisis con la duración y el número de peticiones por proveedor (RNF-BE-11), sin datos del candidato.

### 6.4 Relanzar (RF-F1-01)

- El reclutador puede relanzar un análisis `failed` o atascado (§6.2). Responde `202` con el detalle y `analysis_status = running`, y el análisis sigue en segundo plano.
- `completed`, `not_applicable`, o `pending`/`running` no atascado → `409 analysis_not_relaunchable`.
- Dos relanzamientos a la vez: uno `202`, el otro `409` (fila bloqueada, §6.1).
- Al guardar, en **una sola transacción**, se borran las evidencias `detected` de la postulación y se insertan las nuevas (`data-model.md` §3.6). Las `declared` no se tocan.

### 6.5 Cuota de GitHub (RNF-BE-11, RNF-BE-15; H-03 de 002)

**Problema:** el formulario es público y cada análisis gasta hasta 150 peticiones, así que unas 33 postulaciones con usuarios reales agotan las 5000/h del `GITHUB_TOKEN`. A partir de ahí, toda postulación con GitHub recibe `503` (la comprobación de cuenta de 002 también gasta cuota), la de la demo incluida.

**Decisión (Q3):** una **reserva de cuota**.
- Antes de empezar, el análisis consulta `GET /rate_limit` (GitHub no lo descuenta de la cuota). Si quedan menos de `GITHUB_RATE_LIMIT_RESERVE` peticiones (por defecto 1000), el análisis termina `failed` con `rate_limited` sin gastar nada.
- Durante el análisis, cada respuesta trae `x-ratelimit-remaining`. Si baja de la reserva, el análisis se detiene y termina igual.
- La reserva queda para las comprobaciones de cuenta de 002 y la verificación de propiedad (§8), que cuestan una petición cada una: 1000 peticiones son unas 1000 postulaciones.
- **Riesgo residual aceptado:** un atacante puede seguir agotando la cuota de análisis durante una hora. Las postulaciones siguen funcionando, los análisis fallan con `rate_limited` y el reclutador los relanza después. La postulación de la demo se analiza con antelación (seed, §13).
- Se descartan un límite por IP (en Cuba muchos usuarios comparten IP pública, CGNAT; H-03 de 002) y un tope global de análisis por hora (bloquea igual a los legítimos y es otro contador en memoria por instancia).

GitLab se llama sin token (spec 002). Su límite sin autenticar es por IP de la plataforma; un `429` cuenta como `rate_limited`.

## 7. Detección de habilidades (RF-F1-02)

### 7.1 Qué repos se analizan

- Solo repos propios y públicos del usuario: se excluyen forks y repos archivados.
- Como máximo `ANALYSIS_MAX_REPOSITORIES` (por defecto 20) **por cuenta**, los de actividad más reciente (`pushed_at` en GitHub, `last_activity_at` en GitLab).
- Un repo vacío no da evidencia y no es un error.

### 7.2 Qué se lee de cada repo

| Fuente | Qué se busca | Petición |
|---|---|---|
| Lenguajes que informa la API | Cada lenguaje, en minúsculas, frente a los alias (`Python` → `python`, `C#` → `c#`, `Dockerfile` → `dockerfile`) | 1 por repo |
| Árbol de archivos | Rutas en la raíz o en una carpeta de primer nivel (p. ej. `backend/pyproject.toml`), más `.github/workflows/` | 1 por repo |
| Presencia de un archivo | El nombre del archivo frente a los alias: `Dockerfile`, `docker-compose.yml`, `compose.yaml`, `.gitlab-ci.yml`, `.github/workflows/`, `tsconfig.json`, `go.mod`, `pom.xml`, `build.gradle`, `*.csproj`, `conftest.py`, `nginx.conf`, `package.json` | 0 (sale del árbol) |
| Contenido de `requirements.txt` | Nombres de paquete | 1 por archivo |
| Contenido de `pyproject.toml` | Nombres de paquete de `[project] dependencies`, `optional-dependencies`, `[dependency-groups]` y `[tool.poetry.*dependencies]` | 1 por archivo |
| Contenido de `package.json` | Claves de `dependencies`, `devDependencies` y `peerDependencies` | 1 por archivo |
| Contenido de `docker-compose.yml` / `compose.yaml` | El nombre de cada `image:` (`postgres:17` → `postgres`, `bitnami/redis` → `redis`) | 1 por archivo |

- **Como máximo 5 archivos leídos por repo**, primero los de la raíz y después por orden alfabético de ruta. Presupuesto en GitHub: 1 petición para listar los repos + 20 × (1 + 1 + 5) = 141 ≤ 150 (RNF-BE-11).
- Se ignora un archivo de más de 100 KB o que no se pueda interpretar (TOML o JSON inválido): no da evidencia y no falla el análisis.
- Interpretar con la biblioteca estándar (`tomllib`, `json`); `requirements.txt` y el `image:` del compose, línea a línea. **Sin dependencias nuevas**: no se usa un parser de YAML.
- El contenido nunca se ejecuta ni se guarda; solo se guardan las evidencias.

### 7.3 Coincidencia con el catálogo

- Un token coincide con una habilidad si, en minúsculas, es **exactamente igual** a uno de sus `detection_aliases`. Sin subcadenas: `express-validator` no es `express`.
- Normalización de nombres de paquete: se quita lo que va desde el primer `[`, `<`, `>`, `=`, `!`, `~`, `;`, `@` (salvo el `@` inicial de un paquete con ámbito) o espacio, y `_` pasa a `-` (`fastapi[standard]>=0.1` → `fastapi`).
- Lo que no está en el catálogo se ignora.
- **El plan revisa los alias del catálogo** (`app/seed/skills.json`) para que los nombres de archivo estén completos (hoy está `docker-compose`, no `docker-compose.yml`). Es un cambio de datos semilla, sin migración.

### 7.4 Evidencia

Cada coincidencia es una fila de `skill_evidence` con `source = detected`:

| Columna | Valor |
|---|---|
| `provider` | `github` o `gitlab` |
| `repository_full_name`, `repository_url` | Los del repo |
| `file_path` | La ruta del archivo; `NULL` si la prueba es un lenguaje |
| `evidence_url` | Enlace directo: al archivo en la rama por defecto (`…/blob/<rama>/<ruta>` en GitHub, `…/-/blob/<rama>/<ruta>` en GitLab) o, para un lenguaje, al repo |
| `last_activity_at` | La actividad del repo (§7.1) |

- El mismo archivo del mismo repo prueba una habilidad una sola vez (índice único parcial de `data-model.md` §3.6).
- Los enlaces se construyen con los datos de la API, nunca se inventan.

### 7.5 Determinismo (RNF-BE-20)

La detección es una función pura: recibe lo que se descargó de cada repo (lenguajes, rutas y contenido de los archivos leídos) y el catálogo, y devuelve las evidencias. La misma entrada da siempre la misma salida. La descarga queda fuera, detrás del `Protocol` (§10).

## 8. Propiedad de la cuenta (RF-F1-06; D1)

### 8.1 Flujo

1. Al crear la postulación con alguna cuenta, el sistema genera un **código de verificación** por postulación (p. ej. `nexotech-7f3k9qzm`: prefijo fijo y 8 caracteres aleatorios en minúsculas, unos 40 bits). La respuesta `201` y el seguimiento lo muestran.
2. El candidato lo pega en la bio de su cuenta de GitHub y/o GitLab.
3. Desde su seguimiento pulsa "verificar". El sistema lee la bio de cada cuenta aún no verificada y comprueba que contiene el código.
4. Cada cuenta encontrada queda `verified` con su fecha. Desde ahí el candidato puede borrar el código de la bio.

- El código no es secreto: va a una bio pública. Lo que impide la suplantación es que solo el dueño puede editar esa bio.
- El análisis no espera a la verificación: el perfil se muestra igual, con la etiqueta "propiedad no verificada" (RF-F1-06).
- Las postulaciones creadas antes de F1 reciben su código en la migración.

### 8.2 Comprobación

- GitHub: el campo `bio` de `GET /users/{login}`, la misma llamada de 002.
- GitLab: el campo `bio` del perfil público. **El plan comprueba** si `GET /api/v4/users?username=` lo devuelve o hace falta `GET /api/v4/users/{id}`.
- Coincidencia: la bio contiene el código exacto (distingue mayúsculas, pero el código solo tiene minúsculas).
- Resultado combinado, como 002 §6.4:

| Cuentas sin verificar | Respuesta |
|---|---|
| Todas tienen el código | `200` con el seguimiento actualizado |
| Alguna no lo tiene | `422 ownership_code_not_found` con los motivos por cuenta (`code_not_found`, o `unavailable` si no se pudo leer). **Las que sí lo tienen quedan verificadas** |
| Ninguna sin código y alguna `unavailable` | `503 code_host_unavailable` |
| No queda ninguna cuenta sin verificar | `200` sin llamar a la API |

- Límite: 5 comprobaciones por postulación cada 10 minutos → `429 too_many_attempts` (el código de 001). En memoria y por proceso, como el límite del login (`app/core/rate_limit.py`; riesgo de varias instancias ya aceptado el 17 nov). Cada comprobación gasta una petición por cuenta.

### 8.3 Reglas

- La verificación no caduca: si el candidato borra el código después, la cuenta sigue `verified`. Comprobarla de nuevo gastaría cuota y no añade nada a la demo.
- El reclutador ve el estado de cada cuenta. **Si la propiedad pesa en el matching lo decide F3** (se anota en `rf.md` §10).

## 9. Nivel de evidencia (RF-F1-03)

- Para cada habilidad detectada: número de **repos distintos** donde aparece (sumando las dos cuentas) y fecha de la actividad más reciente entre ellos.
- **Fuerte** si aparece en al menos `EVIDENCE_STRONG_MIN_REPOSITORIES` repos (por defecto 2) y alguno tuvo actividad en los últimos `EVIDENCE_RECENT_ACTIVITY_MONTHS` meses (por defecto 12). **Débil** en cualquier otro caso.
- Función pura que recibe las evidencias, la fecha actual y los umbrales. **No se guarda** (`data-model.md` M8): se calcula al leer.

## 10. Integración con GitHub y GitLab

- Se amplía el patrón de 002 §6.1 (H-28): un `Protocol` nuevo en `app/core/ports.py` para leer los repos de una cuenta y la bio, con las implementaciones en `app/integrations/github.py` y `app/integrations/gitlab.py`, el doble en `tests/fakes.py` y la dependencia sustituible con `app.dependency_overrides`. **Los tests nunca llaman a la red**; los clientes reales se prueban con `httpx.MockTransport`.
- Timeout de 10 s por petición (RNF-BE-15) y 60 s por análisis completo (RNF-BE-11). Al vencer el total, `failed` con `network_error`.
- Mismo cliente HTTP compartido que 002. El token de GitHub solo viaja en las peticiones a GitHub (como en 002).
- No se siguen redirecciones (un repo renombrado redirige; se trata como respuesta no prevista de ese repo y se ignora).

### 10.1 Configuración

| Variable | Obligatoria | Uso |
|---|---|---|
| `GITHUB_TOKEN` | Sí | El de 002 |
| `ANALYSIS_MAX_REPOSITORIES` | No | Por defecto `20` (§7.1) |
| `EVIDENCE_STRONG_MIN_REPOSITORIES` | No | Por defecto `2` (§9) |
| `EVIDENCE_RECENT_ACTIVITY_MONTHS` | No | Por defecto `12` (§9) |
| `GITHUB_RATE_LIMIT_RESERVE` | No | Por defecto `1000` (§6.5) |

Se documentan en `.env.example` sin valores. Un valor no numérico o no positivo da `RuntimeError` al arrancar, como `CODE_HOST_VERIFY_TIMEOUT_SECONDS`.

## 11. API

Mismas reglas que 001 y 002 (prefijo `/v1`, errores `{"code", "message", "fields"?}`, `Cache-Control: no-store` en lo que usa el token). Todos los cambios son **aditivos**.

### 11.1 Perfil verificado (`VerifiedProfile`)

Lo que ve el reclutador:
```json
{
  "accounts": [
    {"provider": "github", "username": "laura-dev", "ownership_status": "verified",
     "ownership_verified_at": "2026-11-22T10:00:00Z"}
  ],
  "detected_skills": [
    {"skill": {"slug": "fastapi", "name": "FastAPI", "category": "framework"},
     "evidence_level": "strong",
     "repository_count": 3,
     "last_activity_at": "2026-10-02T12:00:00Z",
     "evidence": [
       {"provider": "github", "repository_full_name": "laura-dev/api",
        "repository_url": "https://github.com/laura-dev/api",
        "file_path": "pyproject.toml",
        "evidence_url": "https://github.com/laura-dev/api/blob/main/pyproject.toml"}
     ]}
  ],
  "declared_skills": [{"slug": "docker", "name": "Docker", "category": "tool"}]
}
```

- `detected_skills` ordenadas por categoría y nombre; el frontend las agrupa por categoría (RF-F1-04).
- `declared_skills` solo lleva las declaradas que **no** se detectaron: si una se detecta, prevalece la detectada (RF-F1-07) y aparece solo arriba.
- `detected_skills` es `[]` mientras el análisis no esté `completed`.

### 11.2 Cambios en endpoints de 002

| Endpoint | Añade |
|---|---|
| `POST /v1/job-openings/{id}/applications` (`201`) | `ownership_challenge_code` (`null` sin cuentas) |
| `GET /v1/applications/tracking` | `analysis_status`, `analysis_error`, `ownership_challenge_code` y `verified_profile` en su versión de candidato (§11.4) |
| `GET /v1/recruiter/job-openings/{id}/applications` | `analysis_status` en cada elemento |
| `GET /v1/recruiter/applications/{id}` (y `/stage`, `/reject`, que devuelven el detalle) | `analysis_status`, `analysis_error`, `analysis_finished_at` y `verified_profile` (§11.1) |

`declared_skills` sigue en el seguimiento y el detalle con su forma de 002, para no romper el contrato.

### 11.3 Endpoints nuevos

| Método y ruta | Acceso | Qué hace | Requisito |
|---|---|---|---|
| `POST /v1/applications/tracking/ownership-verification` | Público, con `X-Tracking-Token` | Comprueba el código en la bio de las cuentas sin verificar (§8.2). Devuelve el seguimiento | RF-F1-06 |
| `POST /v1/recruiter/applications/{id}/analysis` | Reclutador | Relanza el análisis (§6.4). `202` con el detalle | RF-F1-01 |

Token inválido en la verificación → el mismo `404 application_not_found` que el seguimiento (RNF-BE-05). Postulación sin cuentas → `409 application_has_no_accounts`.

### 11.4 Lo que ve el candidato (D4, H-16 de 002)

**Decisión (Q1, D4):** el candidato ve su perfil **sin repos ni enlaces**: cada habilidad con su categoría, nivel de evidencia, número de repos y fecha de actividad más reciente, más el estado de propiedad de cada cuenta **sin el usuario** (`{"provider": "github", "ownership_status": "verified"}`).

- **Por qué:** la spec 002 quitó nombre, email y usuarios del seguimiento para que un enlace filtrado no revele quién se postuló (H-16). Los nombres de repo y los enlaces (`github.com/<usuario>/…`) lo volverían a revelar. El candidato no pierde nada: ya conoce sus repos.
- **Coste:** RF-F1-04 dice que el candidato ve "los enlaces a sus pruebas". Hay que ajustar `rf.md` (RF-F1-04) y cerrar D4 en `rf.md` §6.

## 12. Códigos de error nuevos

| Código | HTTP | Cuándo |
|---|---|---|
| `ownership_code_not_found` | 422 | Alguna cuenta no tiene el código en la bio (§8.2) |
| `analysis_not_relaunchable` | 409 | Relanzar un análisis que no está fallido ni atascado (§6.4) |
| `application_has_no_accounts` | 409 | Verificar la propiedad de una postulación sin cuentas |

Se reutilizan `application_not_found`, `code_host_unavailable`, `too_many_attempts` y `authentication_required`. Motivos de `fields` nuevos: `code_not_found` (y `unavailable` de 002). Cada código y motivo tiene su texto en español e inglés en el frontend (constitución IX).

## 13. Datos

- **Migración** sobre `applications` (`data-model.md` §6 ya lo anunciaba):
  - `ownership_challenge_code` varchar(32), presente si y solo si hay alguna cuenta (`CHECK`). Rellena las filas existentes con cuenta.
  - `github_ownership_verified_at` y `gitlab_ownership_verified_at` timestamptz, cada una solo si existe su usuario (`CHECK`). Dos columnas en lugar de la única `ownership_verified_at` que anunciaba `data-model.md`, porque con dos cuentas cada una se verifica por separado.
  - Compatible con la versión anterior (constitución VII): solo añade columnas; la de código se rellena antes de su `CHECK`.
- `data-model.md` se actualiza: §3.5, §5 y §6.
- **Seed de demo** (`rf.md` §10, RNF-BE-31): una opción `--with-demo-applications` crea postulaciones a las vacantes de demo con **una cuenta creada para la demo** (Q5), con 2 o 3 repos pequeños que cubran FastAPI, PostgreSQL y Docker, en `pending`. Así el resultado de la demo no depende de lo que el equipo suba a sus repos esos días. El usuario de esa cuenta lo fija el plan. Después se ejecuta el comando de pendientes (§6.2) para analizarlas con datos reales. Sin cuentas de terceros.

## 14. Privacidad y logs (RNF-BE-29)

- Igual que 002 §12, y además: nunca se registran nombres de repo, rutas, URL de evidencia, la bio ni el código de verificación.
- La bio solo se lee para buscar el código: **no se guarda**.
- Del contenido de los archivos solo se guardan las evidencias (§7.4).
- El seguimiento no devuelve usuarios, repos ni enlaces (§11.4).

## 15. Cambios en la demo y la trazabilidad (constitución II; H-04 de 002)

RF-F1-06 es imprescindible desde el 19 nov, pero no aparece en la demo. Se proponen estos cambios, en este mismo MR de docs:

- **Paso 3** (`rf.md` §3 y `producto.md` §3): "Una candidata se postula con su usuario de GitHub, **añade a su bio el código que le muestra la confirmación y verifica que la cuenta es suya**."
- **Trazabilidad** (`rf.md` §7): paso 3 → RF-B-07, RF-F1-06 y RF-F1-07.
- **D4** (`rf.md` §6) pasa a decididas, con la opción de Q1.
- **RF-F1-04** (`rf.md` §4.2): el candidato ve sus habilidades con su nivel, sin repos ni enlaces (Q1).

## 16. Interfaz (contrato mínimo para el frontend)

El detalle va en `specs/003-perfil-verificado/frontend/`.

- **Confirmación de la postulación:** si hay cuenta, muestra el código con un botón para copiarlo y explica que se pega en la bio y se verifica desde el seguimiento.
- **Seguimiento:** el estado del análisis (pendiente o en curso, completado, fallido con su motivo) y, si está `completed`, el perfil de §11.4 agrupado por categoría y las declaradas aparte con la etiqueta "declarada, sin verificar". El bloque de verificación muestra el código, el botón "verificar" y el estado de cada cuenta. Ante `422`, explica qué cuenta no tiene el código; ante `429`, que espere unos minutos.
- **Panel:** el listado muestra el estado del análisis. El detalle muestra el perfil de §11.1, cada habilidad con su nivel y sus enlaces, la etiqueta "propiedad verificada" o "propiedad no verificada" por cuenta y, si el análisis falló o está atascado, el motivo y el botón "relanzar". Mientras esté `pending` o `running`, muestra ese estado en lugar de un perfil vacío (RF-F1-04).
- Se dice "sin evidencia", nunca "no sabe" (constitución IV).
- Los enlaces de evidencia se abren en una pestaña nueva con `rel="noopener noreferrer"`.

## 17. Decisiones (21 nov)

Todas se tomaron con la opción recomendada en la v0.1.

| # | Pregunta | Opciones | Decisión |
|---|---|---|---|
| Q1 | D4: ¿qué ve el candidato de su perfil? | (a) Todo, con repos y enlaces · (b) Habilidades con nivel, sin repos ni enlaces · (c) Nada, solo el estado | **(b)** (§11.4). (a) revela la identidad si el enlace se filtra (H-16); (c) le quita al candidato lo que le aporta valor |
| Q2 | ¿Cómo se recuperan los análisis que corta un despliegue o una instancia parada? | (a) Atascado tras 5 min → relanzable, más un comando de pendientes · (b) Analizar los pendientes al arrancar · (c) Una cola con un proceso aparte | **(a)** (§6.2). (b) duplica análisis con varias instancias; (c) es infraestructura y dependencias nuevas |
| Q3 | ¿Cómo se protege la cuota de GitHub? | (a) Reserva de cuota · (b) Límite por IP · (c) Tope global de análisis por hora · (d) Aceptar el riesgo otra vez | **(a)** (§6.5). La reserva protege las postulaciones y la demo; (b) y (c) bloquean a usuarios legítimos |
| Q4 | Si falla una de las dos cuentas, ¿qué se guarda? | (a) Nada: `failed` · (b) Lo de la cuenta que funcionó, con aviso | **(a)** (§6.3). (b) necesita un estado parcial por cuenta, con columnas nuevas |
| Q5 | ¿Qué cuentas usa el seed de demo? | (a) Las del equipo · (b) Una creada para la demo | **(b)** (§13), con 2 o 3 repos pequeños que cubran FastAPI, PostgreSQL y Docker: el resultado de la demo no depende de lo que el equipo suba a sus repos esos días |
| Q6 | ¿La verificación se puede perder si el candidato borra el código? | (a) No caduca · (b) Se vuelve a comprobar en cada análisis | **(a)** (§8.3) |

## 18. Criterios de aceptación

Cada criterio tiene al menos un test (constitución VII, RNF-BE-19), con el id en su nombre o en su docstring. La detección y el nivel de evidencia se prueban sin red, sin base de datos y sin dobles de red (RNF-BE-20); el análisis, con el doble del `Protocol`.

### RF-F1-01 · Análisis de repositorios públicos · I

**Por qué:** sin análisis no hay perfil verificado ni matching; tiene que funcionar sin hacer esperar al candidato y recuperarse de fallos sin intervención técnica.

- CA-F1-01-01 · Cuando se crea una postulación con alguna cuenta, el sistema debe lanzar el análisis en segundo plano y la API debe responder `201` sin esperarlo.
- CA-F1-01-02 · Mientras el análisis se ejecuta, la postulación debe estar en `running` con `analysis_started_at`; al terminar bien, en `completed` con `analysis_finished_at`, y después debe llamarse a `on_analysis_completed`.
- CA-F1-01-03 · El análisis debe excluir forks y repos archivados y analizar como máximo `ANALYSIS_MAX_REPOSITORIES` repos por cuenta, los de actividad más reciente.
- CA-F1-01-04 · Si ninguna cuenta tiene repos analizables, entonces el análisis debe terminar `failed` con `no_public_repos`; si solo una los tiene, `completed`.
- CA-F1-01-05 · Si el proveedor responde con el límite agotado, un error de red, un `5xx` o algo no previsto, entonces el análisis debe terminar `failed` con `rate_limited`, `network_error` o `unexpected_error`, sin guardar evidencias detectadas.
- CA-F1-01-06 · Si a GitHub le quedan menos de `GITHUB_RATE_LIMIT_RESERVE` peticiones antes o durante el análisis, entonces el análisis debe detenerse y terminar `failed` con `rate_limited`.
- CA-F1-01-07 · Si el análisis completo supera 60 s, entonces el sistema debe cortarlo y dejarlo `failed` con `network_error`.
- CA-F1-01-08 · Cuando el reclutador relanza un análisis `failed`, o uno `pending`/`running` desde hace más de 5 minutos, la API debe responder `202`, y al terminar las evidencias `detected` anteriores deben sustituirse por las nuevas sin tocar las `declared`.
- CA-F1-01-09 · Si el reclutador relanza un análisis `completed`, `not_applicable` o en curso no atascado, entonces la API debe responder `409 analysis_not_relaunchable`.
- CA-F1-01-10 · Si dos relanzamientos de la misma postulación llegan a la vez, entonces la API debe responder `202` a uno y `409` al otro, nunca `500`.
- CA-F1-01-11 · Cuando se ejecuta el comando de pendientes, el sistema debe analizar todas las postulaciones en `pending` y las atascadas, y ninguna otra.
- CA-F1-01-12 · Cuando termina un análisis, el sistema debe registrar su duración y el número de peticiones por proveedor, sin datos del candidato.
- CA-F1-01-13 · Si `on_analysis_completed` falla, entonces el análisis debe quedar `completed` y el error debe ir al log sin datos del candidato.

### RF-F1-02 · Detección de habilidades con evidencia · I

**Por qué:** es la tesis del producto: cada habilidad tiene que poder comprobarse con un enlace a código real.

- CA-F1-02-01 · Cuando un repo informa un lenguaje cuyo nombre en minúsculas es un alias, la detección debe devolver esa habilidad con `file_path` nulo y el enlace al repo.
- CA-F1-02-02 · Cuando `requirements.txt`, `pyproject.toml` o `package.json` declaran un paquete cuyo nombre normalizado es un alias, la detección debe devolver esa habilidad con la ruta del archivo y su enlace directo.
- CA-F1-02-03 · Cuando el árbol contiene un archivo cuyo nombre es un alias (p. ej. `Dockerfile`, `.gitlab-ci.yml`) o la carpeta `.github/workflows/`, la detección debe devolver esa habilidad sin leer el archivo.
- CA-F1-02-04 · Cuando un compose declara `image: postgres:17`, la detección debe devolver `postgresql`.
- CA-F1-02-05 · La detección no debe devolver nada por coincidencias parciales (`express-validator`), por tokens fuera del catálogo ni por archivos a más de un nivel de profundidad.
- CA-F1-02-06 · El análisis debe leer como máximo 5 archivos por repo y hacer como máximo 150 peticiones a GitHub en un análisis de 20 repos.
- CA-F1-02-07 · Si un archivo supera 100 KB o no se puede interpretar, entonces la detección debe ignorarlo sin fallar el análisis.
- CA-F1-02-08 · La detección debe devolver siempre el mismo resultado para la misma entrada.

### RF-F1-03 · Nivel de evidencia por habilidad · I

**Por qué:** una dependencia en un repo abandonado no vale lo mismo que en varios proyectos recientes; el nivel resume eso sin opinar.

- CA-F1-03-01 · Cuando una habilidad aparece en al menos 2 repos distintos y alguno tuvo actividad en los últimos 12 meses, su nivel debe ser `strong`; en cualquier otro caso, `weak`.
- CA-F1-03-02 · Varias evidencias del mismo repo deben contar como un solo repo, y los repos de las dos cuentas deben sumarse.
- CA-F1-03-03 · Con otros valores de `EVIDENCE_STRONG_MIN_REPOSITORIES` y `EVIDENCE_RECENT_ACTIVITY_MONTHS`, el nivel debe usar esos umbrales.

### RF-F1-04 · Vista del perfil verificado · I

**Por qué:** el reclutador tiene que poder abrir la prueba en un clic; el candidato, saber qué se vio de su código.

- CA-F1-04-01 · El detalle del reclutador debe devolver las habilidades detectadas ordenadas por categoría y nombre, cada una con su nivel, su número de repos, su actividad más reciente y sus evidencias con enlace.
- CA-F1-04-02 · Mientras el análisis no esté `completed`, el detalle y el seguimiento deben devolver `detected_skills: []` con su `analysis_status`, y la interfaz debe mostrar ese estado en lugar de un perfil vacío.
- CA-F1-04-03 · El listado del reclutador debe incluir `analysis_status` en cada postulación.
- CA-F1-04-04 · El seguimiento debe devolver el perfil de §11.4 y no debe incluir usuarios, nombres de repo ni enlaces de evidencia.

### RF-F1-06 · Verificación de propiedad de la cuenta · I

**Por qué:** sin ella, cualquiera puede postularse con el usuario de otra persona y presentar su código como propio (D1).

- CA-F1-06-01 · Cuando se crea una postulación con alguna cuenta, la respuesta debe incluir un código de verificación propio de esa postulación; sin cuentas, `null`.
- CA-F1-06-02 · Cuando la bio de una cuenta contiene el código y el candidato pide verificar, el sistema debe marcar esa cuenta como `verified` con su fecha.
- CA-F1-06-03 · Si alguna cuenta no tiene el código, entonces la API debe responder `422 ownership_code_not_found` con los motivos por cuenta y debe dejar verificadas las que sí lo tienen.
- CA-F1-06-04 · Si no se pudo leer ninguna cuenta sin código, entonces la API debe responder `503 code_host_unavailable`.
- CA-F1-06-05 · Si todas las cuentas ya están verificadas, entonces la API debe responder `200` sin llamar al proveedor.
- CA-F1-06-06 · Si se piden más de 5 comprobaciones de la misma postulación en 10 minutos, entonces la API debe responder `429 too_many_attempts`.
- CA-F1-06-07 · Mientras una cuenta no esté verificada, el panel debe mostrar el perfil con la etiqueta "propiedad no verificada".
- CA-F1-06-08 · La bio no debe guardarse ni aparecer en el log.

### RF-F1-07 · Habilidades declaradas · I

- CA-F1-07-03 · Si una habilidad está declarada y además se detecta, entonces el perfil debe mostrarla solo entre las detectadas.
- CA-F1-07-04 · Las habilidades declaradas sin detectar deben aparecer en `declared_skills`, aparte de las detectadas.

### Criterios de API

Continúan la numeración de 002.

- CA-API-36 · Relanzar o ver el detalle de una postulación inexistente o con id no UUID → `404 application_not_found`; `POST …/analysis` sin sesión → `401` (se añade al test parametrizado).
- CA-API-37 · Verificar con token ausente, vacío o inexistente → el mismo `404 application_not_found`; postulación sin cuentas → `409 application_has_no_accounts`. La respuesta lleva `Cache-Control: no-store`.
- CA-API-38 · Respuestas de GitHub y GitLab al listar repos, lenguajes, árbol y archivos, con `MockTransport`: `401`, límite agotado, `5xx`, timeout, repo vacío y respuesta inesperada, cada una con su resultado de §6.3.
- CA-API-39 · Con `caplog` en DEBUG, un análisis completo, uno fallido, una verificación con éxito y otra con `422` no dejan en el log el usuario, nombres de repo, rutas, URL, la bio, el código de verificación ni el token.
- CA-API-40 · La migración pasa `upgrade` → `alembic check` → `downgrade` → `upgrade`, y las postulaciones con cuenta existentes reciben un código.
- CA-API-41 · Un valor no numérico o no positivo en las variables de §10.1 da `RuntimeError`.

## 19. Filas de `rf.md` §10 dirigidas a F1

Regla de `docs/AGENTS.md`: cada fila se incorpora o se rechaza con su motivo, y después se borra de la tabla.

| Fila | Decisión | Dónde |
|---|---|---|
| RF-B-08 (perfil en el seguimiento; D4) | Incorporada (Q1: sin repos ni enlaces) | §11.2, §11.4 |
| RF-B-09 (`analysis_status` y `analysis_error` en el panel) | Incorporada | §11.2 |
| RF-F1-01 (rellenar `on_application_created`, ampliar el cliente, analizar los pendientes, `analysis_status` en el seguimiento) | Incorporada | §4, §6.2, §10, §11.2 |
| RF-F1-06 (implementarla; demo y trazabilidad) | Incorporada | §8, §15 |
| RNF-BE-11, RNF-BE-15 (cuota de GitHub) | Incorporada (Q3: reserva de cuota), con riesgo residual aceptado | §6.5 |
| Postulaciones de demo en el seed | Incorporada (Q5: cuenta creada para la demo) | §13 |

**Filas nuevas para F3**, ya añadidas a `rf.md` §10: rellenar `on_analysis_completed`; decidir si la propiedad no verificada pesa en la puntuación (§8.3). Si al cerrar esta spec se aplaza algo más, se añade entonces.

## 20. Dependencias y cambios en código existente

- **Spec 002:** `CodeHostVerifier`, los clientes de `app/integrations/`, el cliente HTTP compartido, `on_application_created`, el seguimiento y el panel. F1 se implementa cuando 002 esté en `main`.
- **Sin dependencias nuevas:** `httpx` ya es de producción (002); `tomllib` y `json` son de la biblioteca estándar.
- **Datos:** una migración (§13) y alias del catálogo revisados (§7.3).
- **Docs que cambian en este MR:** `rf.md` (§3, §6, §7, §10 y RF-F1-04), `producto.md` §3 y `data-model.md` (§3.5, §5, §6).
- **Variables nuevas en `.env.example`:** las de §10.1.

## 21. Rendimiento

- Un análisis de 20 repos termina en ≤ 60 s y hace ≤ 150 peticiones a GitHub (RNF-BE-11). Se mide con el log de §6.3 en producción, con las cuentas del seed.
- El detalle del reclutador y el seguimiento siguen en ≤ 300 ms (RNF-BE-09): evidencias y habilidades con `selectinload`, sin N+1, y el nivel calculado en memoria.
- Crear una postulación sigue en ≤ 2 s (RNF-BE-10): generar el código no añade llamadas externas, y el análisis va después de responder.
