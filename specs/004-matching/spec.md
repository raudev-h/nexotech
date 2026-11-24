# Spec 004 · Matching explicable (F3)

Versión 0.3 (borrador con las decisiones de la revisión QA de la ronda 2 aplicadas) · 23 de noviembre de 2026 · Aniel, revisa Raúl
Ruta en el repo: `specs/004-matching/spec.md` (plan y tareas en `specs/004-matching/backend/` y `specs/004-matching/frontend/`)

Estado: **borrador** (pasa a *aprobada* cuando los dos la aprueben en el MR; constitución I). Las 37 decisiones de `archive/findings-r1.md` se aplicaron en la v0.2 y las 34 de `archive/findings-r2.md`, en esta v0.3 (23 nov). La ronda 2 toma como correcta la spec 003 v0.3: donde la 004 v0.2 contradecía a la 003, se ha alineado con la 003. Los cambios que afectan a documentos compartidos (`rf.md`, specs 001, 002 y 003, `docs/decisions.md`) están planteados en §14 y se aplican en el MR de docs.

## 1. Objetivo

La reclutadora abre las postulaciones de una vacante y las ve ordenadas por encaje. En cada una ve, requisito por requisito, si el candidato lo cumple, con qué evidencia (enlaces al código) y qué le falta. Puede filtrar la lista para ver solo a quienes tienen código verificado para todos los obligatorios. La puntuación ordena, pero no decide: la etapa la sigue cambiando ella.

Sin LLM y sin red. `calculate_fit` es una función pura: la misma entrada da siempre la misma salida, sin reloj, base de datos ni red (constitución III). Usa la función del nivel de evidencia de la spec 003 (§9), que también es pura. `recompute_fit`, los puntos de extensión, el recálculo al arrancar y el comando de §7.4 son servicios con sesión: leen y escriben en la base para guardar la caché (M-28).

**Cubre:** RF-F3-01, RF-F3-02, RF-F3-03 y RF-F3-04 de `specs/000-mvp/rf.md`, más la parte de F3 que la spec 002 dejó pendiente en RF-B-09 y las tres filas de `rf.md` §10 que la spec 003 dirigió a F3 (§14).
**Paso de la demo:** 5 (postulaciones ordenadas y explicadas).

### El nivel de evidencia lo define y lo implementa la 003

RF-F1-03 pertenece a F1. La spec 003 (§9) define la función, sus dos niveles (`evidence_level` con todas las cuentas y `verified_evidence_level` solo con las verificadas) y sus variables de entorno, y la implementa. La 004 la **consume** sin redefinirla (Q-03 revisada, Q-10). §6 recoge solo la interpretación precisa que el matching necesita de la 003 y que se añade a la 003 en el MR de docs.

## 2. Alcance

- La función pura `calculate_fit`: puntuación, cobertura de obligatorios y explicación por requisito, a partir del nivel con cuentas verificadas (Q-09).
- `recompute_fit`: guarda la caché de la postulación (`fit_score`, `covers_all_required_skills`, `fit_computed_at`).
- El cálculo al crear la postulación, al terminar un análisis (`on_analysis_completed` de la 003) y al verificar una cuenta (`on_ownership_verified`, nuevo).
- El recálculo al arrancar de las postulaciones sin puntuación y un comando manual para recalcularlas todas.
- En el panel del reclutador: la puntuación en el listado, el orden por encaje, el filtro "cubre los obligatorios", la explicación en el detalle y las marcas de puntuación provisional y de análisis fallido.

## 3. Fuera del alcance

- **RF-F3-05**, la explicación en lenguaje natural con LLM (deseable). Se aplaza (Q-02) y se anota en `rf.md` §10. `LLMProvider` y `TemplateProvider` llegarán con F6, que es la que más los necesita.
- Detectar habilidades, el análisis de repos, relanzarlo, la verificación de cuentas y la función del nivel de evidencia (F1, spec 003). Aquí solo se **leen** las filas `detected`, el estado de las cuentas y el estado del análisis.
- Mostrar `analysis_status` como tal en el panel: es de F1. La 004 solo usa el campo que publica la 003 para decidir sus propias marcas (§10).
- Cualquier dato de F3 en el seguimiento del candidato: RF-B-08 prohíbe mostrarle la puntuación, y la explicación la revela.
- Cambiar pesos o valores desde la interfaz.
- Recalcular de forma periódica: el recálculo al arrancar solo rellena las postulaciones **sin** puntuación, y el refresco completo lo lanza una persona con el comando de §7.4.

## 4. Dependencias de otras specs

| Depende de | Qué necesita | Estado al escribir esta spec |
|---|---|---|
| Spec 002, backend | El listado y el detalle del reclutador (`T-BE-04.*`), `/stage` y `/reject`, y el servicio de crear la postulación (`T-BE-02.05`) | La 004 no empieza hasta que el backend de la 002 esté en `main` |
| Spec 003 (F1), backend | La función del nivel de evidencia (§9), sus variables (§10.1), `analysis_status` en el listado y el detalle (§11.3), el estado de propiedad de cada cuenta (§8) y el punto de extensión `on_analysis_completed` (§4) | v0.3 en revisión. **La 003 se integra antes que la 004** (Q-10) |

Orden: backend de la 002 → backend de la 003 → backend de la 004 → frontend de la 004. El frontend de la 004 empieza cuando el backend de la 004 está en `main`, porque sus tipos se generan del contrato publicado (constitución XI; M-70). Los archivos `backend/plan.md`, `backend/tasks.md`, `frontend/plan.md` y `frontend/tasks.md` se generan al preparar la implementación, después de aprobar esta spec; no son requisito para aprobarla (flujo spec → plan → tareas → código).

## 5. Convenciones

- Mismas convenciones que las specs 001, 002 y 003: prioridad I/D, identificadores en inglés, ningún texto visible en el código y criterios EARS con sujeto explícito y verbo "debe" (M-20).
- Criterios: `CA-F3-01-NN` a `CA-F3-04-NN`. La 004 **no define criterios `CA-F1-03-*`**: son de la 003 (M-42). Los criterios de API continúan después de los de la 003, que llegó hasta `CA-API-42`: la 004 usa **`CA-API-43` en adelante**.
- Valores del glosario (constitución): `EvidenceLevel` = `strong` / `weak` (lo publica la 003); `MatchExplanation` = `met` / `partial` / `declared` / `no_evidence`; `OwnershipStatus` = `verified` / `not_verified` (de la 003).
- Nuevo enum `ApplicationSort` = `newest` / `best_fit`.
- Los nombres de campo del mismo concepto son los de la 003: `last_activity_at`, `repository_count`, `repository_url` (M-60).

## 6. Nivel de evidencia: lo que la 004 necesita de la 003 §9

La función, su firma y su ubicación las fija la spec 003. Recibe las evidencias, las cuentas verificadas, la fecha de referencia y los umbrales, y devuelve los dos niveles. La 004 llama a esa función con `reference_time` (§7.3) y usa `verified_evidence_level` (Q-09).

Variables (spec 003 §10.1, sin cambios): `EVIDENCE_STRONG_MIN_REPOSITORIES` (entero ≥ 1, por defecto `2`) y `EVIDENCE_RECENT_ACTIVITY_MONTHS` (entero ≥ 1, por defecto `12`). Un valor fuera de rango o no entero da `RuntimeError` al primer uso (CA-API-41 de la 003). La 004 no añade variables (M-39).

La 004 necesita que la 003 §9 fije estas tres precisiones, compatibles con su texto. Se proponen para la 003 en el MR de docs (§14) y la 004 las prueba a través de `calculate_fit`:

- **Meses de calendario (Q-11):** una fila es reciente si `last_activity_at >= reference_time − N meses de calendario`, con el mismo día y la misma hora, y el límite incluido. Si ese día no existe en el mes de destino (p. ej. 31 de marzo − 1 mes), se usa el último día de ese mes. Se calcula con código propio, sin dependencias nuevas (constitución X).
- **Fechas futuras (Q-20):** un `last_activity_at` posterior a `reference_time` (desfase entre el reloj del proveedor y el de Postgres) **cuenta como reciente**, porque indica actividad actual. "Hay actividad reciente" significa que existe al menos una fila reciente según la regla anterior; `NULL` nunca es reciente. Sustituye la regla de la ronda 1 (M-09) de que una fecha futura no contaba como reciente.
- **Repos distintos (M-62):** se cuentan por `repository_url` normalizada: esquema `https`; host en minúsculas y sin `www.`; sin puerto, query ni fragmento; ruta en minúsculas, sin la barra final ni el sufijo `.git`. Varios archivos del mismo repo cuentan como uno. Un proyecto con cuenta de GitHub y de GitLab cuenta como dos repos, porque son URLs distintas.

## 7. Matching (RF-F3-01, RF-F3-02)

### 7.1 Cálculo: `calculate_fit(requirements, evidence, *, verified_providers, reference_time, thresholds) -> FitResult`

`verified_providers` es el conjunto de proveedores (`github`, `gitlab`) cuyas cuentas están `verified` en esa postulación (spec 003 §8). Una fila `detected` es **verificada** si su `provider` está en ese conjunto.

**Estado de cada requisito** (lo de la detectada prevalece, RF-F1-07; solo cuenta lo verificado, Q-09):

| Evidencia de la habilidad en la postulación | Estado | Valor |
|---|---|---|
| `verified_evidence_level` = `strong` | `met` | 1 |
| `verified_evidence_level` = `weak` | `partial` | 0,5 |
| Sin filas `detected` verificadas, con una fila `declared` | `declared` | 0,25 |
| Ninguna de las anteriores | `no_evidence` | 0 |

Las filas `detected` de cuentas **sin verificar** no cuentan para el estado, la puntuación ni la cobertura. Así, quien se postula con el usuario de otra persona no sube en la lista con código ajeno (D1, RF-F1-06). La explicación sí avisa de que existen (`unverified_evidence_count`, §8.2).

**Peso de cada requisito:** `required` = 3, `preferred` = 1.

**Puntuación:** `fit_score = Σ(peso × valor) / Σ(peso) × 100`, calculada con `Decimal` y redondeada a 2 decimales con `ROUND_HALF_UP`. Siempre está entre 0 y 100. El divisor se toma como `max(Σ(peso), 1)`: si `requirements` está vacío (vacante en `draft`, dato corrupto o llamada directa en un test), `score` es `0,00`, los recuentos son `0/0` y `covers_all_required_skills` es `false` (CA-F3-01-09).

**Cobertura (Q-01, confirmada en M-54):** un requisito está **cubierto** si su estado es `met` o `partial`, es decir, si tiene código detectado en una cuenta verificada. Las habilidades solo declaradas **no** cubren: la puntuación ya las premia con 0,25, pero el filtro separa lo probado de lo afirmado (tesis del producto). Quien solo declara no queda fuera: aparece en la lista con su puntuación y sin filtro; solo el filtro opcional lo excluye. `covers_all_required_skills` es `true` si todos los requisitos `required` están cubiertos y hay al menos uno.

**`FitResult`** contiene:
- `score` (`Decimal`) y `covers_all_required_skills` (`bool`).
- `required_covered` y `required_total`, y `preferred_covered` y `preferred_total`.
- `requirements`: un elemento por requisito con la habilidad, el tipo, el estado, `repository_count`, `last_activity_at`, `evidence_count`, `unverified_evidence_count` y la lista de evidencias verificadas.
- `repository_count`: número de repos distintos (definición de §6) entre las filas detectadas **verificadas** del requisito; cuenta todos los que hay, no solo los 5 enlaces que se devuelven.
- `last_activity_at`: el máximo de `last_activity_at` de las filas detectadas verificadas del requisito; `null` si no hay ninguna o todas son `NULL`.
- `evidence_count`: total de filas detectadas verificadas del requisito; permite avisar cuando se muestran solo 5 enlaces (§8.2, §10.2).
- `unverified_evidence_count`: total de filas detectadas del requisito que vienen de cuentas sin verificar.

**Orden determinista:**
- Requisitos: primero los `required` y después los `preferred`; dentro de cada grupo, por `slug` de la habilidad. `name` es solo el texto visible (M-35).
- Evidencias de un requisito: `last_activity_at` descendente con los `NULL` al final, después `repository_full_name`, después `file_path` con los `NULL` primero, después `provider` y, por último, `id` ascendente (M-11). Este orden es compatible con la regla de la 003 (§11.1, "de los repos más recientes"), así que los dos bloques del detalle eligen las mismas pruebas para una habilidad cuando todas sus cuentas están verificadas.

Las evidencias de habilidades que la vacante no pide se ignoran. El orden de las listas de entrada no cambia el resultado.

**Ejemplo con la vacante de demo** "Backend Python semi-senior" (FastAPI y PostgreSQL obligatorios, Docker deseable; máximo = 3 + 3 + 1 = 7). En A, C y D las cuentas están verificadas:

| Candidato | FastAPI | PostgreSQL | Docker | Cálculo | `fit_score` | Cubre |
|---|---|---|---|---|---|---|
| A | `met` | `partial` | `declared` | (3 + 1,5 + 0,25) / 7 | **67,86** | sí (2 de 2) |
| B | `declared` | `declared` | `declared` | 1,75 / 7 | **25,00** | no (0 de 2) |
| C | `met` | `no_evidence` | `met` | (3 + 0 + 1) / 7 | **57,14** | no (1 de 2) |
| D | `no_evidence` | `no_evidence` | `no_evidence` | 0 / 7 | **0,00** | no (0 de 2) |
| E | `no_evidence` | `no_evidence` | `declared` | 0,25 / 7 | **3,57** | no (0 de 2) |

E tiene el mismo código que A, pero en una cuenta sin verificar y sin declarar FastAPI ni PostgreSQL. Al verificar la cuenta, E pasa a la puntuación de A, sin volver a analizar (CA-F3-01-11).

Los tests usan estos cinco casos y el caso de requisitos vacíos.

### 7.2 Caché: `recompute_fit(session, application_id, *, now)`

- Carga los requisitos de la vacante, las evidencias de la postulación y el estado de sus cuentas; llama a `calculate_fit` con `reference_time = now` y guarda `fit_score`, `covers_all_required_skills` y `fit_computed_at = now`.
- **`now` es siempre un argumento** (Q-19). En producción, quien llama lo obtiene con un único helper que ejecuta `SELECT CURRENT_TIMESTAMP` en la misma transacción, para que todas las instancias compartan el reloj de Postgres (M-24). Los tests pasan una fecha fija, así que el paso del tiempo se prueba sin esperar ni tocar el reloj de la base.
- **No hace commit:** el commit lo hace quien la llama (tabla siguiente).
- No toca `stage`, `rejection_reasons` ni ninguna otra columna de decisión (RF-F3-04). Tampoco toca `updated_at` a mano: `TimestampMixin` lo actualiza con `onupdate=func.now()` al escribir la caché. Ese cambio no significa que el reclutador haya hecho nada (CA-F3-04-02).

Se llama en estos casos:

| Cuándo | Quién lo llama | Transacción |
|---|---|---|
| Al crear una postulación | Spec 002, servicio `create` | En la transacción de la creación, después de guardar las habilidades declaradas y antes del commit, **dentro de un `SAVEPOINT`**. Si `recompute_fit` falla, se deshace solo el savepoint: la postulación se guarda con `fit_score` a `NULL`, se registra el error con el id de la postulación (sin datos del candidato) y la API responde `201` igualmente (Q-17, CA-F3-01-15). El recálculo al arrancar o el comando la rellenan después |
| Al terminar un análisis `completed` | `on_analysis_completed` de la spec 003 (§4), que **rellena la 004** | Después del commit del análisis, en una transacción propia: `SELECT … FOR UPDATE` de la postulación, `recompute_fit` y commit. Si falla, el análisis sigue `completed` y el error va al log sin datos del candidato, como dice la 003 §4. La caché queda con el valor anterior hasta el siguiente comando de §7.4 |
| Al verificar una cuenta | `on_ownership_verified(application_id)`, **punto de extensión nuevo** que el servicio de verificación de la 003 invoca tras guardar una cuenta como `verified` (§15) | Igual que la fila anterior: transacción propia tras el commit de la verificación, con bloqueo corto. Si falla, la verificación sigue guardada y el error va al log |
| Al arrancar la aplicación, para las postulaciones con `fit_score` a `NULL` | El recálculo al arrancar (§7.5) | Una transacción por postulación |
| Al ejecutar el comando de §7.4 | El comando | Una transacción por postulación |
| Al terminar un análisis `failed` o al relanzarlo | — | **No hace falta:** la 003 no guarda evidencias detectadas al fallar (§6.3) y solo se relanzan los análisis `failed`, que no tienen filas `detected`; las evidencias no cambian |
| Al cambiar los requisitos de la vacante | — | **No hace falta.** Los requisitos solo se editan en `draft` (spec 001, G-10) y una vacante en `draft` no tiene postulaciones. El punto de extensión `on_requirements_changed` que invoca la 001 sigue vacío y sin efecto (Q-04) |

Ninguna de estas transacciones incluye llamadas a GitHub o GitLab: las de la 003 ocurren antes, fuera de cualquier bloqueo (spec 003 §6.2). Por eso `/stage` y `/reject` solo esperan milisegundos (CA-F3-04-03).

### 7.3 La fecha de referencia y el paso del tiempo

El nivel de evidencia depende de la fecha: un repo que hoy es "reciente" deja de serlo dentro de un año. Reglas:

- El bloque **`fit`** del detalle vuelve a calcular la explicación con `reference_time = fit_computed_at`, no con la hora actual. Así la explicación y la puntuación del listado coinciden mientras los umbrales no cambien. El detalle muestra cuándo se calculó (`fit.computed_at`, §10.2).
- El **perfil verificado** de la 003 calcula los niveles con la fecha actual (spec 003 §9; la 004 retira la petición de la v0.2 de que usara `fit_computed_at`). En el límite de los 12 meses, una habilidad puede verse `strong` en el perfil y `partial` en el encaje de la misma pantalla. **Se acepta como limitación del MVP** (Q-12): la demo y la evaluación duran días, la fecha de cálculo visible explica la diferencia y el comando de §7.4 la corrige.
- Si `EVIDENCE_STRONG_MIN_REPOSITORIES` o `EVIDENCE_RECENT_ACTIVITY_MONTHS` cambian (o un despliegue usa valores distintos), las reglas cambian con el mismo `reference_time` guardado. **Regla operativa** (no es un criterio del sistema; M-51): quien cambie esas variables ejecuta el comando de §7.4 antes de volver a usar el panel. Se registra en `docs/decisions.md` en el MR de docs.
- La caché no se refresca sola con el tiempo. El comando de §7.4 la refresca cuando haga falta; es manual, sin programación (§3).
- Si al calcular el detalle la puntuación recalculada no coincide con la de la caché (umbrales cambiados, un punto de extensión que falló o el paso del tiempo no aplica porque se usa `fit_computed_at`), la API sigue devolviendo la de la caché y registra un **WARNING** solo con el id de la postulación (M-61, CA-F3-02-15). Lo repara el comando.

### 7.4 Comando de recálculo

`uv run --env-file ../.env python -m app.scripts.recompute_fit_scores` (ejecutar desde `backend/`, como el resto de comandos de `AGENTS.md`; `../.env` solo existe desde esa carpeta).

- Recalcula **todas** las postulaciones, incluidas las descartadas y las de vacantes cerradas (M-67), con **una transacción por postulación** (Q-13): `SELECT … FOR UPDATE` de la fila, lectura de las evidencias y de las cuentas, `recompute_fit` y commit. El bloqueo dura milisegundos, `/stage` y `/reject` esperan como mucho eso, y un análisis o una verificación que se guarde a la vez no se pierde: quien llega segundo lee los datos ya confirmados (M-45). Sustituye la transacción por vacante de la ronda 1 (M-15).
- Si falla una postulación, se registra su id y el error sin datos de candidato, se continúa con las demás y al terminar se informa en el log del número de **postulaciones** recalculadas y fallidas. El comando sale con **código 1** si alguna falló y con 0 si no (M-63, CA-F3-01-10). No hay marcador de reanudación: volver a ejecutarlo es seguro.
- Es idempotente: ejecutarlo dos veces seguidas **sin que ninguna evidencia cruce el límite de los N meses** deja las mismas puntuaciones. Si una cruza ese límite entre ejecuciones, el nivel, `fit_score` y `covers_all_required_skills` cambian legítimamente (CA-F3-01-07).
- Lo ejecuta manualmente una persona del equipo cuando cambian los umbrales (§7.3) o cuando haga falta refrescar la caché por el paso del tiempo. No entra en CI ni en `smoke-prod` (Q-08). Las postulaciones anteriores a la 004 ya no dependen de él: las rellena el recálculo al arrancar (§7.5).

### 7.5 Recálculo al arrancar (Q-16)

- Al arrancar, cada instancia lanza en segundo plano (sin retrasar el arranque) el recálculo de las postulaciones con `fit_score` a `NULL`: anteriores a la 004, creadas cuando `recompute_fit` falló (§7.2) o insertadas por el seed.
- Las procesa **una a una**, cada una en su transacción, con `SELECT … FOR UPDATE SKIP LOCKED` y comprobando que sigue en `NULL`. Con varias instancias, cada postulación se recalcula una sola vez (CA-F3-01-16).
- Solo mira las que están en `NULL`; no refresca las que ya tienen puntuación. No es un recálculo periódico (§3).
- Al terminar, un log INFO con el número de recalculadas y fallidas, sin datos del candidato.
- Así, tras el despliegue automático de la 004 (constitución XII), el paso 5 de la demo funciona sin que nadie ejecute nada (M-52). El seed de la 003 (§13.2) también llama a `recompute_fit` al crear sus postulaciones de demo, así que una base recién creada con `docker compose up` sale con puntuaciones.

## 8. API

Mismas reglas que las specs 001, 002 y 003 (prefijo `/v1`, errores `{"code", "message", "fields"?}`, paginación `{items, total, page, page_size}`). **Todos los cambios son aditivos** (constitución XI): no se quita ni se renombra nada. **No hay rutas nuevas.**

### 8.1 `GET /v1/recruiter/job-openings/{id}/applications`

Campos nuevos en cada elemento (además de `analysis_status`, que añade la 003):

| Campo | Tipo | Notas |
|---|---|---|
| `fit_score` | número (2 decimales) o `null` | En el JSON es un número, no una cadena: `25,00` se serializa como `25.0`. `null` solo mientras no se ha calculado (§7.5). El test compara por valor, no por la representación textual (CA-API-43) |
| `covers_all_required_skills` | `bool` o `null` | `null` en el mismo caso |

Parámetros de consulta nuevos:

| Parámetro | Valores | Por defecto | Efecto |
|---|---|---|---|
| `sort` | `newest`, `best_fit` | `newest` | `newest`: `created_at DESC, id DESC` (el orden de la 002 con desempate estable). `best_fit`: `fit_score DESC NULLS LAST`, luego `created_at DESC` y luego `id DESC` |
| `only_covering_required_skills` | `true`, `false` | `false` | `true`: solo las postulaciones con `covers_all_required_skills = true`. Las que lo tienen a `NULL` (sin calcular) **quedan fuera** (M-69) |

- Se combinan con el filtro `stage` de la 002. `total` cuenta las postulaciones después de aplicar todos los filtros.
- Se aceptan solo los literales `true` y `false`. Los valores que Pydantic/FastAPI aceptan por defecto (`1`, `0`, `yes`, `no`, `on`, `off`) y cualquier otro se rechazan con `422 validation_error` y `fields.only_covering_required_skills = ['validation_error']` (CA-API-49). Un `sort` desconocido responde `422 validation_error` con `fields.sort = ['validation_error']` (CA-API-44).
- El panel pide `sort=best_fit` al abrir la lista (§10), pero el valor por defecto de la API sigue siendo `newest`, para no cambiar el comportamiento de la 002. CA-B-09-01 y 002 §13.4 se acotan al orden por defecto de la API, no al panel (pendiente en MR de docs).

### 8.2 Detalle: `GET /v1/recruiter/applications/{id}`, `POST …/stage` y `POST …/reject`

Las tres rutas devuelven el mismo esquema de detalle, así que las tres incluyen el campo nuevo `fit` (Q-15, M-48). `fit` es `null` cuando `fit_score` es `NULL`:

```json
{
  "fit": {
    "score": 67.86,
    "covers_all_required_skills": true,
    "computed_at": "2026-11-25T10:00:00Z",
    "required": {"covered": 2, "total": 2},
    "preferred": {"covered": 0, "total": 1},
    "requirements": [
      {
        "skill": {"slug": "fastapi", "name": "FastAPI", "category": "framework"},
        "requirement_type": "required",
        "status": "met",
        "repository_count": 3,
        "last_activity_at": "2026-10-02T08:00:00Z",
        "evidence_count": 7,
        "unverified_evidence_count": 0,
        "evidence": [
          {
            "provider": "github",
            "repository_full_name": "laura-dev/tasks-api",
            "repository_url": "https://github.com/laura-dev/tasks-api",
            "file_path": "pyproject.toml",
            "evidence_url": "https://github.com/laura-dev/tasks-api/blob/main/pyproject.toml"
          }
        ]
      },
      {
        "skill": {"slug": "docker", "name": "Docker", "category": "tool"},
        "requirement_type": "preferred",
        "status": "declared",
        "repository_count": 0,
        "last_activity_at": null,
        "evidence_count": 0,
        "unverified_evidence_count": 2,
        "evidence": []
      }
    ]
  }
}
```

- `score` y `covers_all_required_skills` son los de la caché. El resto se calcula en cada petición con `reference_time = fit_computed_at` (§7.3) y las evidencias y cuentas actuales. La explicación no se guarda (data-model M8).
- `evidence` lleva como máximo **5** enlaces por requisito, solo de cuentas verificadas, en el orden de §7.1. `evidence_count` dice cuántas filas detectadas verificadas hay en total y `repository_count` cuántos repos distintos; la interfaz muestra "5 de N" cuando se han recortado (CA-F3-02-08, CA-API-48). El tope de 5 es una constante del código, no una variable de entorno.
- `unverified_evidence_count` dice cuántas filas detectadas vienen de cuentas sin verificar. Esas filas no se enlazan en `fit` (siguen visibles, con su etiqueta, en el perfil verificado de la 003) y no cuentan para el estado (§7.1).
- `repository_count` y `last_activity_at` siguen las definiciones de §7.1 y permiten que la interfaz describa un `partial` con hechos (p. ej. "1 repo, última actividad en marzo de 2025"). **Los umbrales no se publican en el contrato** (M-65): la interfaz no deduce cuál de las dos condiciones falló.
- En el estado `declared`, `evidence` está vacía y `evidence_count` es 0: lo declarado no tiene prueba verificada que enlazar.

### 8.3 Lo que no cambia

- `GET /v1/applications/tracking` **no** incluye `fit_score`, `covers_all_required_skills` ni `fit` (RF-B-08, CA-B-08-02). El seguimiento sí muestra al candidato los niveles por habilidad del perfil verificado (spec 003 §11.2). **Se acepta** que, con los requisitos públicos de la vacante, el candidato pueda deducir de forma aproximada su encaje: son sus propios datos, y nunca ve la puntuación ni la explicación por requisito (M-56).
- No hay códigos de error nuevos.

## 9. Privacidad y logs

- Los enlaces de evidencia contienen el usuario de GitHub o GitLab y solo salen en endpoints de reclutador, que ya ven ese usuario en la 002.
- Ni `recompute_fit`, ni los puntos de extensión, ni el recálculo al arrancar, ni el comando escriben en el log nombres, emails, usuarios ni URLs: solo ids y recuentos (RNF-BE-29).

## 10. Interfaz (contrato mínimo para el frontend)

El detalle va en `specs/004-matching/frontend/`.

### 10.1 Listado de postulaciones

- Una columna de encaje con la puntuación y una marca "Cubre los obligatorios" cuando `covers_all_required_skills` es `true`. Si `fit_score` es `null`, se muestra "—" con el texto accesible `fit.notComputed`.
- **Formato (Q-18):** `Intl.NumberFormat(locale, {maximumFractionDigits: 0, roundingMode: 'trunc'})` según el idioma activo, el mismo en el listado y en el detalle: 99,50 se ve "99" y solo un 100,00 se ve "100" (CA-F3-03-07).
- **Marcas junto a la puntuación (Q-14), según el `analysis_status` que publica la 003:** `pending` o `running` → `fit.provisionalScoreNotice`; `failed` → `fit.analysisFailedScoreNotice`; `completed` o `not_applicable` → ninguna.
- Un selector de orden: "Mejor encaje" (`best_fit`) y "Más recientes" (`newest`).
- Una casilla "Solo quienes cubren los obligatorios", que se combina con el filtro por etapa.
- **Parámetros de URL:** `sort`, `only_covering_required_skills`, `stage` y `page`. Si la URL trae `sort`, se respeta; si no, la lista abre con `best_fit`. Los cuatro se conservan al volver del detalle (CA-F3-03-04). Un valor no válido en la URL (p. ej. `sort=foo` u `only_covering_required_skills=1`) se ignora, se usa el valor por defecto y la URL se reescribe sin él, sin llamar a la API con ese valor (M-58). Cambiar el orden, el filtro o la etapa vuelve a la página 1.
- Estados de carga, vacío y error con reintento cuando falla la API (CA-F3-03-06). Vacío sin filtros → `fit.emptyState`; vacío con algún filtro activo → `fit.emptyFilteredState` (M-66).

### 10.2 Detalle de la postulación

- La puntuación, con el formato de §10.1, y la fecha de cálculo con `fit.computedAt` ("Calculada el {{date}}"), con la fecha formateada con `Intl` según el idioma activo (M-71, CA-F3-02-13).
- Las mismas marcas de §10.1 junto a la puntuación (`fit.provisionalScoreNotice` y `fit.analysisFailedScoreNotice`), decididas con el `analysis_status` del detalle (CA-F3-02-06).
- Un resumen: "Obligatorios cubiertos: 2 de 2 · Deseables: 0 de 1", construido con los recuentos del `fit`, sin texto del backend. Los segmentos van siempre en ese orden y las claves `fit.requiredSummary` y `fit.preferredSummary` definen los plurales en cada idioma. Si la vacante no tiene deseables (`preferred.total = 0`), se omite ese segmento (CA-F3-02-11).
- Una fila por requisito con su tipo, su estado y sus enlaces:
  - `met` → "Cumple" (`fit.statusMet`);
  - `partial` → "Parcial" (`fit.statusPartial`), con el número de repos y la fecha de la última actividad, sin deducir el motivo (M-65);
  - `declared` → "Declarada, sin verificar" (`fit.statusDeclared`);
  - `no_evidence` → "Sin evidencia" (`fit.statusNoEvidence`).
- Cuando `unverified_evidence_count > 0`, el requisito muestra `fit.unverifiedEvidenceNotice` ("Hay código en una cuenta sin verificar; no cuenta para el encaje") (CA-F3-02-07).
- Cuando un requisito tiene más de 5 filas detectadas verificadas, se muestra `fit.evidenceTruncated` ("Mostrando 5 de {{count}} enlaces") con el `evidence_count` del JSON (CA-F3-02-08).
- Si `fit` es `null`, el bloque de encaje muestra `fit.notComputed` y el resto de la postulación se ve con normalidad (CA-F3-02-05).
- **Nunca** "no sabe" ni "no tiene" (constitución IV): que no haya código público no prueba que el candidato no tenga la habilidad. El test de paridad ES/EN comprueba que todas las claves `fit.*` existan en `es.json` y `en.json` y aplica una regex sin distinguir mayúsculas sobre **todos** sus valores, que prohíbe: en español, "no sabe", "no tiene", "no conoce" y "no domina"; en inglés, "doesn't know", "does not know", "doesn't have", "does not have" y "lacks" (M-64, CA-F3-02-10). Ningún texto `fit.*` puede usarlas, tampoco los estados vacíos o de error.
- Si falla la API al cargar el detalle, se muestra un estado de error con reintento; no se presenta un `fit` ausente como si la postulación no tuviera encaje (CA-F3-02-09).
- Tras `/stage` o `/reject`, el detalle se sustituye por la respuesta, que incluye `fit` (§8.2).
- Los enlaces de evidencia abren en una pestaña nueva con `rel="noopener noreferrer"`.
- Los botones de etapa de la 002 no cambian. Nada en la pantalla avanza o descarta por sí solo.
- Todas las claves nuevas (`fit.scoreColumn`, `fit.coversRequired`, `fit.sortBestFit`, `fit.sortNewest`, `fit.onlyCovering`, `fit.requiredSummary`, `fit.preferredSummary`, `fit.statusMet`, `fit.statusPartial`, `fit.statusDeclared`, `fit.statusNoEvidence`, `fit.provisionalScoreNotice`, `fit.analysisFailedScoreNotice`, `fit.unverifiedEvidenceNotice`, `fit.evidenceTruncated`, `fit.computedAt`, `fit.notComputed`, `fit.emptyState`, `fit.emptyFilteredState`, `fit.errorState` y `fit.retry`) existen redactadas en `es` y en `en` (constitución IX).

## 11. Criterios de aceptación

Cada criterio tiene al menos un test con su id en el nombre o en el docstring (constitución VII, RNF-BE-19). Los tests de la función pura no usan la base de datos, la red ni mocks de red (RNF-BE-20). Los criterios del nivel de evidencia en sí (`CA-F1-03-*`) son de la spec 003; los de esta spec comprueban cómo los usa el matching.

### RF-F3-01 · Puntuación de encaje · I

**Por qué:** es lo que ordena la lista del paso 5; tiene que ser explicable y reproducible para que la reclutadora confíe en ella.

- CA-F3-01-01 · Con los candidatos A, B, C, D y E de §7.1, `calculate_fit` debe devolver 67,86, 25,00, 57,14, 0,00 y 3,57, con la cobertura de la tabla.
- CA-F3-01-02 · La función `calculate_fit` debe devolver el mismo resultado con la misma entrada, sea cual sea el orden de las listas de entrada, incluidos los empates de evidencias.
- CA-F3-01-03 · Si una habilidad está declarada y también detectada en una cuenta verificada, entonces `calculate_fit` debe usar el estado de la detectada.
- CA-F3-01-04 · Las evidencias de habilidades que la vacante no pide no deben cambiar la puntuación.
- CA-F3-01-05 · Cuando se crea una postulación, el sistema debe guardar `fit_score`, `covers_all_required_skills` y `fit_computed_at` en la misma transacción: 25,00 para el candidato B postulándose solo con declaradas y 0,00 sin declaradas.
- CA-F3-01-06 · Cuando un análisis termina `completed`, `on_analysis_completed` debe recalcular la caché en una transacción propia con la fila bloqueada; si falla, el análisis debe seguir `completed` y el error debe ir al log solo con el id de la postulación.
- CA-F3-01-07 · El comando de §7.4, ejecutado dos veces seguidas con el mismo `now` o sin que ninguna evidencia cruce el límite de los N meses, debe dejar las mismas puntuaciones; si entre dos ejecuciones una evidencia cruza el límite, debe recalcularla.
- CA-F3-01-08 · Calcular la puntuación y la explicación de una postulación con 20 requisitos y 300 evidencias debe tardar como máximo 100 ms (RNF-BE-12).
- CA-F3-01-09 · Cuando `calculate_fit` recibe una lista de requisitos vacía, debe devolver `score = 0,00`, recuentos `0/0` y `covers_all_required_skills = false`, sin dividir por cero.
- CA-F3-01-10 · Cuando falla una postulación durante el comando de §7.4, el sistema debe registrar su id y el error sin datos de candidato, continuar con las demás, informar al final del número de postulaciones recalculadas y fallidas y salir con código 1; sin fallos, con código 0.
- CA-F3-01-11 · Las filas `detected` de una cuenta `not_verified` no deben contar para el estado, la puntuación ni la cobertura (candidato E); cuando esa cuenta se verifica, `on_ownership_verified` debe recalcular la caché y la puntuación debe pasar a la de A, sin volver a analizar.
- CA-F3-01-12 · Cuando la única fila de un repo tiene `last_activity_at` exactamente N meses de calendario antes de `reference_time`, `calculate_fit` debe contarla como reciente; un minuto antes de ese límite, no. Con `reference_time` el 31 de marzo y N = 1, el límite debe ser el último día de febrero a la misma hora.
- CA-F3-01-13 · Cuando un `last_activity_at` es posterior a `reference_time`, `calculate_fit` debe contarlo como actividad reciente.
- CA-F3-01-14 · Cuando dos filas tienen URLs de repo que solo difieren en mayúsculas, `www.`, puerto, query, fragmento, barra final o `.git`, `calculate_fit` debe contarlas como un solo repo.
- CA-F3-01-15 · Si `recompute_fit` falla al crear una postulación, entonces la API debe responder `201`, guardar la postulación y sus declaradas con `fit_score` a `NULL` y registrar el error solo con el id de la postulación.
- CA-F3-01-16 · Al arrancar, el sistema debe recalcular las postulaciones con `fit_score` a `NULL` sin retrasar el arranque; con dos instancias arrancando a la vez, cada postulación debe recalcularse una sola vez.

### RF-F3-02 · Explicación por requisito · I

**Por qué:** un número solo no dice nada; la tesis es que la reclutadora vea qué está probado, dónde y qué falta.

- CA-F3-02-01 · La función `calculate_fit` debe asignar `met`, `partial`, `declared` o `no_evidence` a cada requisito según la tabla de §7.1, y los recuentos de obligatorios y deseables cubiertos según la regla de cobertura.
- CA-F3-02-02 · El detalle de la postulación debe incluir `fit` con los requisitos ordenados como en §7.1, las evidencias verificadas ordenadas por `last_activity_at`, `repository_full_name`, `file_path`, `provider` e `id`, con `evidence_count` y `unverified_evidence_count` por requisito y como máximo 5 enlaces.
- CA-F3-02-03 · Con los mismos umbrales, el `fit` del detalle debe calcularse con `reference_time = fit_computed_at`: aunque pase el tiempo, sus estados deben corresponder a la puntuación guardada.
- CA-F3-02-04 · La interfaz debe mostrar "Sin evidencia" para `no_evidence` y "Declarada, sin verificar" para `declared`, en los dos idiomas.
- CA-F3-02-05 · Si `fit` es `null`, entonces el detalle debe mostrar `fit.notComputed` en el bloque de encaje y el resto de la postulación sin error.
- CA-F3-02-06 · Cuando `analysis_status` es `pending` o `running`, la interfaz debe mostrar `fit.provisionalScoreNotice` junto a la puntuación en el listado y en el detalle; cuando es `failed`, `fit.analysisFailedScoreNotice`; con `completed` o `not_applicable`, ninguna marca.
- CA-F3-02-07 · Cuando un requisito tiene `unverified_evidence_count > 0`, la interfaz debe mostrar `fit.unverifiedEvidenceNotice` en ese requisito y no debe enlazar esas evidencias en el bloque de encaje.
- CA-F3-02-08 · Cuando un requisito tenga más de 5 filas detectadas verificadas, la API debe incluir `evidence_count` con el total y la interfaz debe mostrar "5 de N" en los dos idiomas.
- CA-F3-02-09 · Cuando falle la API al abrir el detalle, la interfaz debe mostrar un estado de error con reintento y no debe presentar un `fit` ausente como si la postulación no tuviera encaje.
- CA-F3-02-10 · El test de paridad ES/EN debe encontrar en ambos idiomas las claves `fit.*` de §10.2, y ningún valor `fit.*` debe coincidir con la regex de §10.2.
- CA-F3-02-11 · La interfaz debe mostrar el resumen con los segmentos obligatorios y deseables en ese orden, con plurales correctos en español y en inglés, y omitir el de deseables cuando la vacante no tiene ninguno.
- CA-F3-02-12 · El detalle debe responder en ≤ 300 ms medido como RNF-BE-09 (`Server-Timing`, p95 de 50 peticiones seguidas) y con un número de consultas a la base que no dependa del número de requisitos ni de evidencias (`selectinload`, sin N+1). Si en producción supera los 300 ms por la latencia a Supabase, se registra como la desviación aceptada de RNF-BE-09 del 19 nov (M-59).
- CA-F3-02-13 · El detalle debe mostrar la fecha de `fit.computed_at` con `fit.computedAt`, formateada con `Intl` según el idioma activo.
- CA-F3-02-14 · Cuando el reclutador cambia la etapa con `/stage` o descarta con `/reject`, la API debe devolver el detalle con `fit`, y la interfaz debe seguir mostrando el bloque de encaje sin volver a pedirlo.
- CA-F3-02-15 · Cuando la puntuación recalculada en el detalle no coincide con la de la caché, la API debe devolver la de la caché y registrar un WARNING solo con el id de la postulación.

### RF-F3-03 · Ordenar y filtrar por encaje · I

**Por qué:** con decenas de postulaciones, la reclutadora empieza por quien mejor encaja.

- CA-F3-03-01 · Cuando el reclutador pide `sort=best_fit`, la API debe ordenar por `fit_score` descendente con los `null` al final, después por `created_at` descendente y después por `id` descendente.
- CA-F3-03-02 · Cuando el reclutador pide `only_covering_required_skills=true`, la API debe devolver solo las postulaciones con `covers_all_required_skills = true` (las de `NULL` quedan fuera), también combinado con `stage`, y `total` debe contar solo esas.
- CA-F3-03-03 · Si no se envía `sort`, la API debe mantener el orden `newest` de la spec 002 (`created_at DESC, id DESC`).
- CA-F3-03-04 · La interfaz debe abrir la lista con "Mejor encaje" solo si la URL no trae `sort`, y debe conservar `sort`, `only_covering_required_skills`, `stage` y `page` al volver del detalle.
- CA-F3-03-05 · Cuando la URL trae valores válidos, la interfaz debe aplicarlos por encima de la regla de apertura por defecto; cuando trae uno no válido, debe ignorarlo, usar el valor por defecto y reescribir la URL sin llamar a la API con ese valor; al cambiar el orden, el filtro o la etapa, debe volver a la página 1.
- CA-F3-03-06 · Cuando falla la API al cargar el listado, la interfaz debe mostrar un estado de error con reintento, y debe distinguir el estado de carga, el vacío sin filtros (`fit.emptyState`) y el vacío con filtros (`fit.emptyFilteredState`).
- CA-F3-03-07 · La interfaz debe formatear la puntuación con `Intl.NumberFormat(locale, {maximumFractionDigits: 0, roundingMode: 'trunc'})` en el idioma activo, igual en el listado y en el detalle (99,50 → "99").
- CA-F3-03-08 · El listado debe responder en ≤ 300 ms medido como RNF-BE-09, también con `only_covering_required_skills=true`, `stage` y paginación.

### RF-F3-04 · La decisión es humana · I

**Por qué:** constitución IV; el jurado lo va a preguntar.

- CA-F3-04-01 · `recompute_fit`, los puntos de extensión, el recálculo al arrancar y el comando de §7.4 no deben cambiar `stage`, `rejection_reasons`, `rejection_internal_note` ni la retroalimentación de ninguna postulación, sea cual sea la puntuación.
- CA-F3-04-02 · Cuando se escribe la caché, el sistema debe actualizar `updated_at` por `onupdate` y no debe presentar ese cambio como una acción del reclutador.
- CA-F3-04-03 · Cuando una transacción de F3 (punto de extensión, recálculo al arrancar o comando) tiene la fila bloqueada, una petición simultánea de `/stage` o `/reject` debe esperar y aplicar su cambio sin perderlo, y el recálculo no debe perder un análisis o una verificación confirmados a la vez.

### Criterios de API

Continúan la numeración después de la spec 003 (`CA-API-42`) y se redactan en EARS, con sujeto explícito y verbo "debe".

- CA-API-43 · Cuando el reclutador consulta el listado, la API debe incluir en cada elemento `fit_score` como número en el JSON (no como cadena) y `covers_all_required_skills`.
- CA-API-44 · Cuando el reclutador envía un `sort` desconocido, la API debe responder `422 validation_error` con el motivo bajo `fields.sort`.
- CA-API-45 · Cuando el candidato consulta `GET /v1/applications/tracking`, la API no debe incluir `fit_score`, `covers_all_required_skills` ni `fit`.
- CA-API-46 · Cuando se ejecutan `recompute_fit`, los puntos de extensión, el recálculo al arrancar o el comando con `caplog` en DEBUG, el sistema no debe escribir en el log nombres, emails, usuarios ni URLs de evidencia.
- CA-API-47 · Cuando se publica `/openapi.json`, la API debe declarar `ApplicationSort`, `MatchExplanation`, el campo `fit` y sus modelos en el detalle, `/stage` y `/reject`, y el job `frontend-contract` debe pasar con los tipos regenerados.
- CA-API-48 · Cuando el reclutador consulta el detalle, la API debe incluir en cada requisito de `fit` `evidence_count` con el total de filas detectadas verificadas y `unverified_evidence_count` con el de cuentas sin verificar.
- CA-API-49 · Cuando el reclutador envía `1`, `0`, `yes`, `no`, `on`, `off` o cualquier valor distinto de `true` y `false` en `only_covering_required_skills`, la API debe responder `422 validation_error` con `validation_error` bajo `fields.only_covering_required_skills`.

## 12. Decisiones

| # | Pregunta | Decisión |
|---|---|---|
| Q-01 | ¿Qué cuenta como requisito cubierto en el filtro y en el resumen? | Solo con código detectado (`met` o `partial`), y desde la v0.3 en una cuenta verificada. Lo declarado puntúa pero no cubre. Se confirma el 23 nov ante M-54: el filtro es opcional y separa lo probado de lo afirmado; quien solo declara sigue en la lista con su puntuación (22 nov; 23 nov) |
| Q-02 | ¿RF-F3-05 (explicación con LLM) entra en la 004? | No. Se aplaza a después de F6, que creará `LLMProvider` (22 nov) |
| Q-03 | ¿Quién implementa el nivel de evidencia (RF-F1-03)? | **Revisada el 23 nov:** la 003, con la firma y las variables de su §9 y §10.1. La 004 la consume. Sustituye la decisión del 22 nov (la implementaba la 004) |
| Q-04 | ¿Se recalcula al cambiar los requisitos? | No hace falta: solo se editan en `draft`, sin postulaciones. `on_requirements_changed` sigue vacío y la 001 lo invoca sin efecto; la 002 deja de decir que lo rellena F3 (22 nov, pendiente en MR de docs) |
| Q-05 | ¿El orden por defecto de la API pasa a ser `best_fit`? | No: la API sigue con `newest` y el panel pide `best_fit`. CA-B-09-01 y 002 §13.4 se acotan a la API (22 nov, pendiente en MR de docs) |
| Q-06 | ¿El detalle calcula con la hora actual? | No: con `fit_computed_at`, para que coincida con la caché mientras los umbrales no cambien (§7.3) |
| Q-07 | ¿Cómo se distingue la puntuación provisional? | **Revisada el 23 nov:** con `analysis_status` del contrato de la 003, que se integra antes (Q-10). Sustituye la marca "sin publicar `analysis_status`" del 22 nov |
| Q-08 | ¿Quién ejecuta el comando de recálculo? | Una persona del equipo, manualmente, cuando cambian los umbrales o hay que refrescar la caché; no entra en CI ni en `smoke-prod`. Las postulaciones sin puntuación las rellena el recálculo al arrancar (Q-16) (22 nov; 23 nov) |
| Q-09 | ¿El matching usa `evidence_level` o `verified_evidence_level`? | `verified_evidence_level`: solo cuenta el código de cuentas verificadas. Verificar una cuenta recalcula la caché con `on_ownership_verified` (23 nov) |
| Q-10 | ¿Orden de integración entre 003 y 004? | La 003 primero; la 004 consume su función, su `analysis_status` y su estado de propiedad (23 nov) |
| Q-11 | ¿Cómo se cuentan los meses de "actividad reciente"? | Meses de calendario, con el mismo día y la misma hora, el límite incluido y el último día del mes si el día no existe; código propio (23 nov) |
| Q-12 | ¿Qué pasa si el perfil (fecha actual) y el encaje (`fit_computed_at`) difieren? | Se acepta como limitación del MVP; el detalle muestra la fecha de cálculo y el comando lo corrige (23 nov) |
| Q-13 | ¿Cómo evita el comando pisar datos o bloquear el panel? | Una transacción por postulación con `FOR UPDATE` (23 nov) |
| Q-14 | ¿Dónde se marca que la puntuación no refleja el código? | En el listado y en el detalle: `pending`/`running` → provisional; `failed` → aviso propio (23 nov) |
| Q-15 | ¿`/stage` y `/reject` incluyen `fit`? | Sí, devuelven el mismo esquema de detalle (23 nov) |
| Q-16 | ¿Cómo se rellenan las postulaciones sin puntuación tras desplegar? | Al arrancar, una a una con `FOR UPDATE SKIP LOCKED`, solo las de `NULL`; el seed también llama a `recompute_fit` (23 nov) |
| Q-17 | ¿Qué pasa si `recompute_fit` falla al crear la postulación? | Se deshace solo un `SAVEPOINT`: la postulación se crea con `fit_score` a `NULL` y se registra el error (23 nov) |
| Q-18 | ¿Cómo se formatea la puntuación? | Entero truncado (`roundingMode: 'trunc'`) en el listado y en el detalle (23 nov) |
| Q-19 | ¿De dónde sale `now`? | Siempre es un argumento; en producción lo da un helper con `SELECT CURRENT_TIMESTAMP` y los tests pasan una fecha fija (23 nov) |
| Q-20 | ¿Una `last_activity_at` futura es reciente? | Sí: indica actividad actual. Sustituye la regla de M-09 (23 nov) |

## 13. Coordinación con la spec 003 (Raúl)

La 004 toma la 003 v0.3 como correcta. Lo que la 004 necesita de ella:

1. **Nivel de evidencia** (Q-03, Q-10): la función de la 003 §9, con sus dos niveles y sus variables de §10.1. La 004 usa `verified_evidence_level`. Las tres precisiones de §6 (meses de calendario, fechas futuras, normalización de URL) se proponen para la 003 §9 en el MR de docs; son compatibles con su texto actual.
2. **`on_analysis_completed`**: la 004 lo rellena tal como lo define la 003 §4: se llama tras guardar un análisis `completed` y, si falla, el análisis sigue `completed`.
3. **`on_ownership_verified`** (nuevo): el servicio de verificación de la 003 lo invoca tras guardar una cuenta como `verified`, con el mismo patrón que `on_analysis_completed`. Es la opción que `rf.md` §10 dejaba abierta para recalcular al verificar. La 004 añade la llamada en el código de la 003 (§15) y se anota en la 003 §4 en el MR de docs.
4. **`analysis_status`**: la 004 lo lee del listado y del detalle que publica la 003 (§11.3) para sus marcas (Q-07, Q-14). No lo muestra como tal.
5. **Mismos endpoints:** la 003 añade sus campos al listado y al detalle, y la 004 añade los de §8 sobre el contrato que ya está en `main`. La 004 regenera `openapi.json` y `types.gen.ts` en su MR de backend, y el job `frontend-contract` se ejecuta en todos los MRs que cambian endpoints (M-18).
6. **Numeración de criterios:** la 003 conserva `CA-F1-03-*` y `CA-API-36` a `42`; la 004 usa `CA-API-43` en adelante (M-42).

## 14. Cambios en documentos compartidos (MR de docs)

La 004 entra por tres MRs (M-33): uno de docs (esta spec, los informes de hallazgos y los cambios planteados aquí), uno de backend y uno de frontend. Los cambios de `rf.md` que ya se hicieron están confirmados en el commit `009b18c` (RF-F3-01 sin recálculo al cambiar requisitos, Q-04). Los siguientes quedan pendientes y se aplican en el MR de docs de la 004, sin mezclarlos con código (constitución XII):

- **`rf.md` §10, filas que se borran por quedar incorporadas** (regla de `docs/AGENTS.md`; M-55):
  - RF-B-09 (parte de F3: `fit_score`, `covers_all_required_skills` y el orden) → §8.1.
  - RF-F3-01, rellenar `on_analysis_completed` → §7.2.
  - RF-F3-01, `evidence_level` o `verified_evidence_level` → Q-09 y `on_ownership_verified`.
  - RF-F3-01, la caché que envejece → §7.3 y §7.4 (se acepta el desfase y se refresca con el comando).
  - RF-F3-03, el filtro "cubre todos los obligatorios" → §8.1 y §10.1.
- **`rf.md` §10, filas nuevas:** RF-F3-05 aplazado (Q-02) y, para F6, que el comando recalcula también las postulaciones descartadas con retroalimentación publicada: F6 decide si su texto debe congelarse con la explicación de aquel momento (M-67).
- **`rf.md` §4.3, RF-F3-03:** aclarar que "cubrir" un obligatorio significa tener código detectado en una cuenta verificada (`met` o `partial`), y que lo declarado puntúa pero no cubre (Q-01, M-54).
- **Spec 003:** §9, añadir las tres precisiones de §6 (meses de calendario, fechas futuras, normalización de URL); §4, añadir `on_ownership_verified` como punto de extensión que se llama tras verificar una cuenta y que rellena F3 (Q-09).
- **Spec 002:** la tabla de §4 debe dejar de decir que F3 rellena `on_requirements_changed` (Q-04), §13.4 y CA-B-09-01 deben acotarse al comportamiento por defecto de la API (Q-05), y CA-API-21 a CA-API-35 deben redactarse en EARS (M-20).
- **Spec 001:** §7.2 (G-10) debe aclarar que `on_requirements_changed` se invoca sin efecto en `draft` (Q-04).
- **`docs/decisions.md`:** registrar el orden de integración 003 → 004 (Q-10), el recálculo al arrancar (Q-16), la ejecución manual del comando y la regla operativa de ejecutarlo al cambiar los umbrales (Q-08, §7.3).
- Se retira el pendiente de la v0.2 de que la fila RF-F1-01 de `rf.md` §10 dijera que `evidence_level` la implementaba la 004 (Q-03 revisada).

## 15. Cambios en código existente

- **Datos:** **no hace falta ninguna migración** para las columnas de caché: `fit_score`, `covers_all_required_skills`, `fit_computed_at` y el índice `(job_opening_id, fit_score DESC NULLS LAST)` ya existen (`app/models/application.py`). En el MR de backend se añade una migración aditiva con el índice `(job_opening_id, covers_all_required_skills, fit_score DESC NULLS LAST)` para el filtro de cobertura (M-37). Si CA-F3-03-08 no se cumple con la combinación de `stage`, el plan decide el índice a partir de la medición (M-68).
- **Nivel de evidencia:** ningún módulo nuevo; se importa la función de la 003 (Q-03).
- **Spec 002:** el servicio `create` llama a `recompute_fit` antes del commit, dentro de un `SAVEPOINT` (Q-17); los esquemas del listado y del detalle (también los de `/stage` y `/reject`) reciben los campos de §8; el repositorio del listado recibe `sort` y `only_covering_required_skills`.
- **Spec 003:** se rellena `on_analysis_completed`; el servicio de verificación de propiedad llama al nuevo punto de extensión `on_ownership_verified` tras guardar una cuenta `verified`; el seed de demo llama a `recompute_fit` al crear sus postulaciones.
- **Arranque:** una tarea en segundo plano al arrancar recalcula las postulaciones con `fit_score` a `NULL` (§7.5), con el mismo patrón que el barrido de la 003.
- **Reloj:** un helper único que devuelve `SELECT CURRENT_TIMESTAMP` en la transacción en curso, usado por todos los llamadores de `recompute_fit` en producción (Q-19).
- **Configuración:** ninguna variable nueva (las del nivel son de la 003).
- **Enums:** `ApplicationSort` y `MatchExplanation` como `StrEnum` en `app/models/enums.py`, usados por los esquemas Pydantic para que `/openapi.json` los publique (M-32). `EvidenceLevel` y `OwnershipStatus` los define la 003.
- **Contrato:** regenerar `frontend/openapi/openapi.json` y ejecutar `npm run generate:api` en el MR de backend de la 004, sobre `main` con la 003 ya integrada (M-18).
- **Dependencias nuevas:** ninguna.

## 16. Rendimiento

- `calculate_fit` ≤ 100 ms (RNF-BE-12, CA-F3-01-08). En la práctica son microsegundos: unas decenas de requisitos y unos cientos de filas.
- El listado sigue ≤ 300 ms (RNF-BE-09, CA-F3-03-08), medido como dice RNF-BE-09. No se cargan evidencias. El índice existente sirve para `best_fit` y el nuevo, para el filtro de cobertura; la combinación con `stage` y los desempates se mide, sin darla por resuelta (M-68).
- El detalle carga requisitos, habilidades, evidencias y cuentas con `selectinload`, con un número de consultas fijo, y responde en ≤ 300 ms (CA-F3-02-12). Si la latencia a Supabase lo impide en producción, se registra como la desviación aceptada de RNF-BE-09 (M-59).
