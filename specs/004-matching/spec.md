# Spec 004 · Matching explicable (F3)

Versión 0.2 (borrador con las decisiones de la revisión QA aplicadas) · 22 de noviembre de 2026 · Aniel, revisa Raúl
Ruta en el repo: `specs/004-matching/spec.md` (plan y tareas en `specs/004-matching/backend/` y `specs/004-matching/frontend/`)

Estado: **borrador** (pasa a *aprobada* cuando los dos la aprueben en el MR; constitución I). Las 37 decisiones de `specs/004-matching/archive/findings-r1.md` quedan aplicadas el 22 de noviembre. Los cambios que afectan a documentos compartidos (`rf.md`, specs 001 y 002) están planteados en §14 y se aplican en el MR de docs.

## 1. Objetivo

La reclutadora abre las postulaciones de una vacante y las ve ordenadas por encaje. En cada una ve, requisito por requisito, si el candidato lo cumple, con qué evidencia (enlaces al código) y qué le falta. Puede filtrar la lista para ver solo a quienes tienen código detectado para todos los obligatorios. La puntuación ordena, pero no decide: la etapa la sigue cambiando ella.

Sin LLM y sin red. `evidence_level` y `calculate_fit` son funciones puras: la misma entrada da siempre la misma salida, sin reloj, base de datos ni red (constitución III). `recompute_fit` y el comando de §7.4 son servicios con sesión: leen y escriben en la base para guardar la caché (M-28).

**Cubre:** RF-F3-01, RF-F3-02, RF-F3-03 y RF-F3-04 de `specs/000-mvp/rf.md`, más la parte de F3 que la spec 002 dejó pendiente en RF-B-09.
**Paso de la demo:** 5 (postulaciones ordenadas y explicadas).

### Por qué la regla de evidencia fuerte o débil (RF-F1-03) se define aquí

RF-F1-03 pertenece a F1 (spec 003), pero F3 no puede puntuar sin ella. Esta spec fija su firma y su comportamiento (§6) y **la implementa ella** en `app/core/evidence.py` (Q-03, confirmada el 22 nov). La 003 la referencia y no la redefine, para que ninguna de las dos bloquee a la otra.

## 2. Alcance

- La función pura `evidence_level` (RF-F1-03) y la dataclass `EvidenceThresholds`, en `app/core/evidence.py`, con sus umbrales configurables.
- La función pura `calculate_fit`: puntuación, cobertura de obligatorios y explicación por requisito.
- `recompute_fit`: guarda la caché de la postulación (`fit_score`, `covers_all_required_skills`, `fit_computed_at`).
- El cálculo al crear la postulación y un comando manual para recalcular las postulaciones que ya existan.
- En el panel del reclutador: la puntuación en el listado, el orden por encaje, el filtro "cubre los obligatorios", la explicación en el detalle y la marca de puntuación provisional de F3.

## 3. Fuera del alcance

- **RF-F3-05**, la explicación en lenguaje natural con LLM (deseable). Se aplaza (Q-02) y se anota en `rf.md` §10. `LLMProvider` y `TemplateProvider` llegarán con F6, que es la que más los necesita.
- Detectar habilidades, el análisis de repos y relanzarlo (F1, spec 003). Aquí solo se **leen** las filas `detected`.
- Mostrar `analysis_status` en el panel: es de F1 (`rf.md` §10). La 004 solo añade su propia marca de "puntuación provisional" (§10.2), calculada internamente a partir del estado del análisis, sin publicarlo en el contrato.
- Cualquier dato de F3 en el seguimiento del candidato: RF-B-08 prohíbe mostrarle la puntuación, y la explicación la revela.
- Cambiar pesos o valores desde la interfaz.
- Recalcular de forma periódica o automática: el comando de §7.4 lo ejecuta manualmente una persona cuando haga falta.

## 4. Dependencias de otras specs

| Depende de | Qué necesita | Estado al escribir esta spec |
|---|---|---|
| Spec 002, backend | El listado y el detalle del reclutador (`T-BE-04.*`) y el servicio de crear la postulación (`T-BE-02.05`) | Sin código en `main` al 22 nov: no hay postulaciones ni variables de la 002 en `.env.example`. La 004 no empieza hasta que el backend de la 002 esté en `main` |
| Spec 003 (F1) | Que el análisis llame a `recompute_fit` cuando cambian las evidencias (§7.2) | Sin escribir. La 004 implementa `evidence_level` (Q-03) y la 003 la reutiliza |

La implementación de la 004 empieza cuando el backend de la 002 esté en `main`. Los archivos `backend/plan.md`, `backend/tasks.md`, `frontend/plan.md` y `frontend/tasks.md` se generan al preparar la implementación, después de aprobar esta spec; no son requisito para aprobarla (flujo spec → plan → tareas → código).

## 5. Convenciones

- Mismas convenciones que las specs 001 y 002: prioridad I/D, identificadores en inglés, ningún texto visible en el código y criterios EARS con sujeto explícito y verbo "debe". Los criterios de API de §11 se redactan también en EARS (M-20).
- Criterios: `CA-F3-01-NN` a `CA-F3-04-NN` y `CA-F1-03-NN` (solo la función de §6). Los criterios de API **continúan la numeración de 002**: `CA-API-36` en adelante.
- Valores del glosario (constitución): `EvidenceLevel` = `strong` / `weak`; `MatchExplanation` = `met` / `partial` / `declared` / `no_evidence`.
- Nuevo enum `ApplicationSort` = `newest` / `best_fit`.

## 6. Nivel de evidencia (RF-F1-03)

`evidence_level(detected_evidence, *, reference_time, thresholds: EvidenceThresholds) -> EvidenceLevel | None`

- **Entrada:** las filas `detected` de **una** habilidad en **una** postulación. `reference_time` es la fecha de referencia del cálculo.
- **`EvidenceThresholds`:** dataclass congelada en `app/core/evidence.py`, junto a la función, con `strong_min_repositories` y `recent_activity_days`. Se construye al arrancar desde las dos variables de entorno y valida los rangos de la tabla siguiente; un valor fuera de rango impide arrancar la aplicación (CA-F1-03-05).
- **Repos distintos:** se cuentan por `repository_url` normalizada: esquema `https`, host en minúsculas, ruta sin la barra final ni el sufijo `.git`. Varios archivos del mismo repo cuentan como un solo repo. Un proyecto con cuenta de GitHub y de GitLab cuenta como dos repos, porque son dos URLs distintas.
- **Actividad reciente:** la más reciente de las `last_activity_at` está dentro de los últimos `EVIDENCE_RECENT_ACTIVITY_DAYS` días contando desde `reference_time`, con el límite incluido y precisión de horas (`reference_time - last_activity_at <= timedelta(days=365)`). Si un `last_activity_at` es `NULL` o posterior a `reference_time` (desfase de relojes), ese repo no cuenta como reciente.
- **Resultado:** `strong` si hay al menos `EVIDENCE_STRONG_MIN_REPOSITORIES` repos distintos **y** actividad reciente; `weak` si hay alguna fila pero no se cumple lo anterior; `None` si la lista está vacía.
- Es pura: no lee el reloj, la base de datos ni la red. `reference_time` llega siempre como argumento. Esta es la implementación definitiva de RF-F1-03 para las dos specs (Q-03).

| Variable | Por defecto | Validación |
|---|---|---|
| `EVIDENCE_STRONG_MIN_REPOSITORIES` | `2` | entero de 1 a 20 |
| `EVIDENCE_RECENT_ACTIVITY_DAYS` | `365` | entero de 1 a 3650 |

"12 meses" de RF-F1-03 se cuenta como 365 días para que el cálculo no dependa del calendario. Las dos variables se documentan en `.env.example`.

## 7. Matching (RF-F3-01, RF-F3-02)

### 7.1 Cálculo: `calculate_fit(requirements, evidence, *, reference_time, thresholds) -> FitResult`

**Estado de cada requisito** (lo de la detectada prevalece, RF-F1-07):

| Evidencia de la habilidad en la postulación | Estado | Valor |
|---|---|---|
| Filas `detected` con nivel `strong` | `met` | 1 |
| Filas `detected` con nivel `weak` | `partial` | 0,5 |
| Sin filas `detected`, con una fila `declared` | `declared` | 0,25 |
| Ninguna fila | `no_evidence` | 0 |

**Peso de cada requisito:** `required` = 3, `preferred` = 1.

**Puntuación:** `fit_score = Σ(peso × valor) / Σ(peso) × 100`, calculada con `Decimal` y redondeada a 2 decimales con `ROUND_HALF_UP`. Siempre está entre 0 y 100. El divisor se toma como `max(Σ(peso), 1)`: si `requirements` está vacío (vacante en `draft`, dato corrupto o llamada directa en un test), `score` es `0,00`, los recuentos son `0/0` y `covers_all_required_skills` es `false` (CA-F3-01-09).

**Cobertura (Q-01):** un requisito está **cubierto** si su estado es `met` o `partial`, es decir, si tiene código detectado. Las habilidades solo declaradas **no** cubren: la puntuación ya las premia con 0,25, pero el filtro separa lo probado de lo afirmado (tesis del producto). `covers_all_required_skills` es `true` si todos los requisitos `required` están cubiertos y hay al menos uno.

**`FitResult`** contiene:
- `score` (`Decimal`) y `covers_all_required_skills` (`bool`).
- `required_covered` y `required_total`, y `preferred_covered` y `preferred_total`.
- `requirements`: un elemento por requisito con la habilidad, el tipo, el estado, `repository_count`, `latest_activity_at`, `evidence_count` y la lista de evidencias detectadas.
- `repository_count`: número de repos distintos por `repository_url` normalizada (la definición de §6); cuenta todos los que hay, no solo los 5 enlaces que se devuelven.
- `latest_activity_at`: el máximo de `last_activity_at` de las filas detectadas del requisito; `null` si todas son `NULL`.
- `evidence_count`: total de filas detectadas del requisito; permite avisar cuando se muestran solo 5 enlaces (§8.2, §10.2).

**Orden determinista:**
- Requisitos: primero los `required` y después los `preferred`; dentro de cada grupo, por `slug` de la habilidad (minúsculas y guiones, sin ambigüedad de tildes ni colación). `name` es solo el texto visible. Se elimina el desempate por `slug`, que era inalcanzable porque `skills.name` es único (M-35).
- Evidencias de un requisito: `last_activity_at` descendente con los `NULL` al final, después `repository_full_name`, después `file_path` con los `NULL` primero, después `provider` y, por último, `id` ascendente. Con estos criterios el orden es total; se retira la afirmación de que la fila de lenguaje siempre va antes que los archivos, que solo se cumple si comparten fecha (M-11).

Las evidencias de habilidades que la vacante no pide se ignoran. El orden de las listas de entrada no cambia el resultado.

**Ejemplo con la vacante de demo** "Backend Python semi-senior" (FastAPI y PostgreSQL obligatorios, Docker deseable; máximo = 3 + 3 + 1 = 7):

| Candidato | FastAPI | PostgreSQL | Docker | Cálculo | `fit_score` | Cubre |
|---|---|---|---|---|---|---|
| A | `met` | `partial` | `declared` | (3 + 1,5 + 0,25) / 7 | **67,86** | sí (2 de 2) |
| B | `declared` | `declared` | `declared` | 1,75 / 7 | **25,00** | no (0 de 2) |
| C | `met` | `no_evidence` | `met` | (3 + 0 + 1) / 7 | **57,14** | no (1 de 2) |
| D | `no_evidence` | `no_evidence` | `no_evidence` | 0 / 7 | **0,00** | no (0 de 2) |

Los tests usan estos cuatro casos y el caso de requisitos vacíos.

### 7.2 Caché: `recompute_fit(session, application_id, *, now)`

- Carga los requisitos de la vacante y las evidencias de la postulación, llama a `calculate_fit` con `reference_time = now` y guarda `fit_score`, `covers_all_required_skills` y `fit_computed_at = now`.
- `now` es `CURRENT_TIMESTAMP` de Postgres leído en la misma transacción (M-24). Así todas las instancias comparten reloj y `fit_computed_at` no puede quedar antes o después que `analysis_finished_at` por desfase entre instancias.
- **No hace commit:** se ejecuta dentro de la transacción de quien cambió las evidencias, para que la caché y las evidencias nunca queden desalineadas.
- No toca `stage`, `rejection_reasons` ni ninguna otra columna de decisión (RF-F3-04). Tampoco toca `updated_at` a mano: `TimestampMixin` lo actualiza con `onupdate=func.now()` al escribir la caché. Ese cambio no significa que el reclutador haya hecho nada (CA-F3-04-02).

Se llama en estos casos:

| Cuándo | Quién lo llama | Dónde |
|---|---|---|
| Al crear una postulación | Spec 002, servicio `create` | En la misma transacción, después de guardar las habilidades declaradas y antes del commit. Así una postulación sin cuentas ya tiene su puntuación definitiva y una con cuentas tiene la provisional, calculada solo con lo declarado |
| Al terminar un análisis, completado o fallido, y al relanzarlo | Spec 003 (F1) | En la transacción que escribe las filas `detected` y el estado del análisis; la fila se bloquea con `FOR UPDATE` solo mientras se escribe (§13.2) |
| Al cambiar los requisitos de la vacante | — | **No hace falta.** Los requisitos solo se editan en `draft` (spec 001, G-10) y una vacante en `draft` no tiene postulaciones. El punto de extensión `on_requirements_changed` que invoca la 001 sigue vacío y sin efecto; la tabla de 002 §4 deja de decir que lo rellena F3 (Q-04, pendiente en MR de docs) |

### 7.3 La fecha de referencia y el paso del tiempo

El nivel de evidencia depende de la fecha: un repo que hoy es "reciente" deja de serlo dentro de un año. Para que el listado y el detalle digan siempre lo mismo:

- El **detalle** vuelve a calcular la explicación con `reference_time = fit_computed_at`, no con la hora actual. Así el detalle y la puntuación del listado coinciden mientras los umbrales no cambien.
- Si `EVIDENCE_STRONG_MIN_REPOSITORIES` o `EVIDENCE_RECENT_ACTIVITY_DAYS` cambian (o un despliegue usa valores distintos), las reglas de §6 cambian con el mismo `reference_time` guardado: antes de abrir el panel se ejecuta el comando de §7.4 (M-05, CA-F3-02-06). Sin ese paso, el detalle puede diferir de la caché.
- La caché no se refresca sola con el tiempo. Se acepta como limitación del MVP, porque la demo y la evaluación duran días, no meses. El comando de §7.4 la refresca cuando haga falta; es manual, sin programación automática (§3).

### 7.4 Comando de recálculo

`uv run --env-file ../.env python -m app.scripts.recompute_fit_scores` (ejecutar desde `backend/`, como el resto de comandos de `AGENTS.md`; `../.env` solo existe desde esa carpeta).

- Recalcula todas las postulaciones, con **una transacción y un commit por vacante**. Si falla una vacante, se registra su id y el error sin datos de candidato, se continúa con las demás y al terminar se informa en el log de cuántas se recalcularon y cuántas fallaron (CA-F3-01-10). No hay marcador de reanudación.
- Es idempotente: ejecutarlo dos veces seguidas **sin que cruce el límite de 365 días** deja las mismas puntuaciones. Si una evidencia cruza ese límite entre ejecuciones, `evidence_level`, `fit_score` y `covers_all_required_skills` cambian legítimamente (CA-F3-01-07).
- Lo ejecuta manualmente una persona del equipo tras desplegar la 004 y antes de la demo, para las postulaciones creadas antes (con `fit_score` a `NULL`), y cuando haga falta refrescar la caché. No entra en CI ni en `smoke-prod` (M-16); queda registrado en `docs/decisions.md` en el MR de docs.

## 8. API

Mismas reglas que las specs 001 y 002 (prefijo `/v1`, errores `{"code", "message", "fields"?}`, paginación `{items, total, page, page_size}`). **Todos los cambios son aditivos** (constitución XI): no se quita ni se renombra nada. **No hay rutas nuevas.**

### 8.1 `GET /v1/recruiter/job-openings/{id}/applications`

Campos nuevos en cada elemento:

| Campo | Tipo | Notas |
|---|---|---|
| `fit_score` | número (2 decimales) o `null` | En el JSON es un número, no una cadena: `25,00` se serializa como `25.0`. `null` solo en postulaciones anteriores a la 004 que el comando aún no ha recalculado. El test compara por valor, no por la representación textual (CA-API-36) |
| `covers_all_required_skills` | `bool` o `null` | `null` en el mismo caso |

Parámetros de consulta nuevos:

| Parámetro | Valores | Por defecto | Efecto |
|---|---|---|---|
| `sort` | `newest`, `best_fit` | `newest` | `newest`: `created_at DESC, id DESC` (el orden de la 002 con desempate estable). `best_fit`: `fit_score DESC NULLS LAST`, luego `created_at DESC` y luego `id DESC` |
| `only_covering_required_skills` | `true`, `false` | `false` | `true`: solo las postulaciones con `covers_all_required_skills = true` |

- Se combinan con el filtro `stage` de la 002. `total` cuenta las postulaciones después de aplicar todos los filtros.
- Se aceptan solo los literales `true` y `false`. Los valores que Pydantic/FastAPI aceptan por defecto (`1`, `0`, `yes`, `no`, `on`, `off`) y cualquier otro se rechazan con `422 validation_error` y `fields.only_covering_required_skills = ['validation_error']` (CA-API-42). Un `sort` desconocido responde `422 validation_error` con `fields.sort = ['validation_error']`.
- El panel pide `sort=best_fit` al abrir la lista (§10), pero el valor por defecto de la API sigue siendo `newest`, para no cambiar el comportamiento de la 002. CA-B-09-01 y 002 §13.4 se acotan al orden por defecto de la API, no al panel (pendiente en MR de docs).

### 8.2 `GET /v1/recruiter/applications/{id}`

Campo nuevo `fit`, que es `null` cuando `fit_score` es `NULL`:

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
        "latest_activity_at": "2026-10-02T08:00:00Z",
        "evidence_count": 7,
        "evidence": [
          {
            "provider": "github",
            "repository_full_name": "laura-dev/tasks-api",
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
        "latest_activity_at": null,
        "evidence_count": 0,
        "evidence": []
      }
    ]
  }
}
```

- `score` y `covers_all_required_skills` son los de la caché. El resto se calcula en cada petición con `reference_time = fit_computed_at` (§7.3) y coincide con la puntuación guardada siempre que los umbrales no hayan cambiado; si cambian, se ejecuta el comando de §7.4 antes de abrir el panel (CA-F3-02-06). La explicación no se guarda (data-model M8).
- `evidence` lleva como máximo **5** enlaces por requisito, en el orden de §7.1. `evidence_count` dice cuántas filas detectadas hay en total y `repository_count` cuántos repos distintos; la interfaz muestra "5 de N" cuando se han recortado (CA-F3-02-08, CA-API-41). El tope de 5 es una constante del código, no una variable de entorno.
- `repository_count` y `latest_activity_at` siguen las definiciones de §7.1 y permiten que la interfaz explique un `partial` (p. ej. "1 repo, última actividad en marzo de 2025").
- En el estado `declared`, `evidence` está vacía y `evidence_count` es 0: lo declarado no tiene prueba que enlazar.

### 8.3 Lo que no cambia

- `GET /v1/applications/tracking` **no** incluye nada de F3 (RF-B-08, CA-B-08-02).
- No hay códigos de error nuevos.

## 9. Privacidad y logs

- Los enlaces de evidencia contienen el usuario de GitHub o GitLab y solo salen en endpoints de reclutador, que ya ven ese usuario en la 002.
- Ni `recompute_fit` ni el comando escriben en el log nombres, emails, usuarios ni URLs: solo ids y recuentos (RNF-BE-29).

## 10. Interfaz (contrato mínimo para el frontend)

El detalle va en `specs/004-matching/frontend/`.

### 10.1 Listado de postulaciones

- Una columna de encaje con la puntuación formateada con `Intl.NumberFormat(locale, {maximumFractionDigits: 0})` según el idioma activo (CA-F3-03-07), y una marca "Cubre los obligatorios" cuando `covers_all_required_skills` es `true`. Si `fit_score` es `null`, se muestra "—".
- Un selector de orden: "Mejor encaje" (`best_fit`) y "Más recientes" (`newest`).
- Una casilla "Solo quienes cubren los obligatorios", que se combina con el filtro por etapa.
- Los parámetros de URL son `sort`, `only_covering_required_skills` y `stage`. Si la URL trae `sort`, se respeta ese valor; si no, la lista abre con `best_fit`. Los tres parámetros se conservan al volver del detalle (CA-F3-03-05).
- El listado tiene estados de carga, vacío y error con reintento cuando falla la API (CA-F3-03-06).

### 10.2 Detalle de la postulación

- Un resumen: "Obligatorios cubiertos: 2 de 2 · Deseables: 0 de 1", construido con los recuentos del `fit`, sin texto del backend. Los segmentos van siempre en ese orden y las claves `fit.requiredSummary` y `fit.preferredSummary` definen los plurales en cada idioma (CA-F3-02-11).
- Una fila por requisito con su tipo, su estado y sus enlaces:
  - `met` → "Cumple" (`fit.statusMet`);
  - `partial` → "Parcial" (`fit.statusPartial`), con el número de repos y la fecha de la última actividad;
  - `declared` → "Declarada, sin verificar" (`fit.statusDeclared`);
  - `no_evidence` → "Sin evidencia" (`fit.statusNoEvidence`).
- Cuando la postulación tiene cuentas y el análisis aún no ha terminado, el panel muestra junto a la puntuación la marca `fit.provisionalScoreNotice` ("Puntuación provisional hasta que termine el análisis"). El panel la decide internamente desde el estado del análisis, sin publicar `analysis_status` en el contrato de la 004 (CA-F3-02-07).
- Cuando un requisito tiene más de 5 filas detectadas, se muestra `fit.evidenceTruncated` ("Mostrando 5 de {{count}} enlaces") con el `evidence_count` del JSON (CA-F3-02-08).
- **Nunca** "no sabe" ni "no tiene" (constitución IV): que no haya código público no prueba que el candidato no tenga la habilidad. El test de paridad ES/EN comprueba que las claves `fit.*` de esta sección existan en `es.json` y `en.json` y aplica una regex sobre sus valores para prohibir esas frases y sus equivalentes en inglés (CA-F3-02-10).
- Si falla la API al cargar el detalle, se muestra un estado de error con reintento; no se presenta un `fit` ausente como si la postulación no tuviera encaje (CA-F3-02-09).
- Los enlaces de evidencia abren en una pestaña nueva con `rel="noopener noreferrer"`.
- Los botones de etapa de la 002 no cambian. Nada en la pantalla avanza o descarta por sí solo.
- Todas las claves nuevas (`fit.scoreColumn`, `fit.coversRequired`, `fit.sortBestFit`, `fit.sortNewest`, `fit.onlyCovering`, `fit.requiredSummary`, `fit.preferredSummary`, `fit.statusMet`, `fit.statusPartial`, `fit.statusDeclared`, `fit.statusNoEvidence`, `fit.provisionalScoreNotice`, `fit.evidenceTruncated`, `fit.emptyState`, `fit.errorState` y `fit.retry`) existen redactadas en `es` y en `en` (constitución IX).

## 11. Criterios de aceptación

Cada criterio tiene al menos un test con su id en el nombre o en el docstring (constitución VII, RNF-BE-19). Los tests de las funciones puras no usan la base de datos, la red ni mocks de red (RNF-BE-20).

### RF-F1-03 · Nivel de evidencia por habilidad · I (solo la función)

**Por qué:** sin distinguir fuerte de débil, un repo abandonado de hace cinco años pesaría igual que tres proyectos actuales.

- CA-F1-03-01 · Cuando hay al menos 2 repos distintos y alguno tuvo actividad en los últimos 365 días, `evidence_level` debe devolver `strong`.
- CA-F1-03-02 · Si hay un solo repo, aunque tenga varios archivos con la habilidad, o ningún repo tiene actividad reciente, entonces `evidence_level` debe devolver `weak`.
- CA-F1-03-03 · Cuando `reference_time - last_activity_at` es exactamente `timedelta(days=365)`, `evidence_level` debe contarlo como reciente; con 366 días o con `NULL`, no debe contarlo.
- CA-F1-03-04 · Con la lista vacía, `evidence_level` debe devolver `None`.
- CA-F1-03-05 · El sistema debe construir `EvidenceThresholds` desde las dos variables de entorno al arrancar, validar los rangos de §6 e impedir el arranque si un valor está fuera de rango.
- CA-F1-03-06 · Cuando un `last_activity_at` es posterior a `reference_time`, `evidence_level` no debe contarlo como reciente.

### RF-F3-01 · Puntuación de encaje · I

**Por qué:** es lo que ordena la lista del paso 5; tiene que ser explicable y reproducible para que la reclutadora confíe en ella.

- CA-F3-01-01 · Con los candidatos A, B, C y D de §7.1, `calculate_fit` debe devolver 67,86, 25,00, 57,14 y 0,00, con la cobertura de la tabla.
- CA-F3-01-02 · La función `calculate_fit` debe devolver el mismo resultado con la misma entrada, sea cual sea el orden de las listas de entrada, incluidos los empates de evidencias.
- CA-F3-01-03 · Si una habilidad está declarada y también detectada, entonces `calculate_fit` debe usar el estado de la detectada.
- CA-F3-01-04 · Las evidencias de habilidades que la vacante no pide no deben cambiar la puntuación.
- CA-F3-01-05 · Cuando se crea una postulación, el sistema debe guardar `fit_score`, `covers_all_required_skills` y `fit_computed_at` en la misma transacción: 25,00 para el candidato B postulándose solo con declaradas y 0,00 sin declaradas.
- CA-F3-01-06 · Cuando cambian las filas `detected` de una postulación y se llama a `recompute_fit`, el sistema debe actualizar la caché en esa transacción, sin hacer commit por su cuenta.
- CA-F3-01-07 · El comando de §7.4 debe rellenar las postulaciones con `fit_score` a `NULL` y, ejecutado dos veces seguidas sin cruzar el límite de 365 días, debe dejar las mismas puntuaciones; si una evidencia cruza el límite, debe recalcularla.
- CA-F3-01-08 · Calcular la puntuación y la explicación de una postulación con 20 requisitos y 300 evidencias debe tardar como máximo 100 ms (RNF-BE-12).
- CA-F3-01-09 · Cuando `calculate_fit` recibe una lista de requisitos vacía, debe devolver `score = 0,00`, recuentos `0/0` y `covers_all_required_skills = false`, sin dividir por cero.
- CA-F3-01-10 · Cuando falla una vacante durante el comando de §7.4, el sistema debe registrar su id y el error sin datos de candidato, continuar con las demás e informar al final del número de recalculadas y de fallidas.

### RF-F3-02 · Explicación por requisito · I

**Por qué:** un número solo no dice nada; la tesis es que la reclutadora vea qué está probado, dónde y qué falta.

- CA-F3-02-01 · La función `calculate_fit` debe asignar `met`, `partial`, `declared` o `no_evidence` a cada requisito según la tabla de §7.1, y los recuentos de obligatorios y deseables cubiertos según la regla de cobertura.
- CA-F3-02-02 · El detalle de la postulación debe incluir `fit` con los requisitos ordenados por `slug` (§7.1), las evidencias ordenadas por `last_activity_at`, `repository_full_name`, `file_path`, `provider` e `id`, con `evidence_count` por requisito y como máximo 5 enlaces.
- CA-F3-02-03 · Con los mismos umbrales, el `fit` del detalle debe calcularse con `reference_time = fit_computed_at`: aunque pase el tiempo, sus estados deben corresponder a la puntuación guardada.
- CA-F3-02-04 · La interfaz debe mostrar "Sin evidencia" para `no_evidence` y "Declarada, sin verificar" para `declared`, en los dos idiomas, y ningún texto de la interfaz debe decir que el candidato "no sabe" o "no tiene" una habilidad.
- CA-F3-02-05 · Si `fit` es `null`, entonces el detalle debe mostrar el resto de la postulación sin error.
- CA-F3-02-06 · Cuando cambien los umbrales de evidencia, el sistema debe ejecutar el comando de §7.4 antes de abrir el panel, porque la explicación calculada con `fit_computed_at` puede dejar de coincidir con la caché.
- CA-F3-02-07 · Cuando la postulación tenga cuentas y el análisis no haya terminado, el panel debe mostrar la marca `fit.provisionalScoreNotice` de §10.2 sin publicar `analysis_status` en el contrato de la 004.
- CA-F3-02-08 · Cuando un requisito tenga más de 5 filas detectadas, la API debe incluir `evidence_count` con el total y la interfaz debe mostrar "5 de N" en los dos idiomas.
- CA-F3-02-09 · Cuando falle la API al abrir el detalle, la interfaz debe mostrar un estado de error con reintento y no debe presentar un `fit` ausente como si la postulación no tuviera encaje.
- CA-F3-02-10 · El test de paridad ES/EN debe encontrar en ambos idiomas las claves `fit.*` de §10.2 y ningún valor debe contener "no sabe", "no tiene" ni sus equivalentes en inglés.
- CA-F3-02-11 · La interfaz debe mostrar el resumen con los segmentos obligatorios y deseables en ese orden y con plurales correctos en español y en inglés.
- CA-F3-02-12 · El sistema debe resolver el detalle en como máximo 300 ms cargando requisitos, habilidades y evidencias con `selectinload`, sin consultas N+1.

### RF-F3-03 · Ordenar y filtrar por encaje · I

**Por qué:** con decenas de postulaciones, la reclutadora empieza por quien mejor encaja.

- CA-F3-03-01 · Cuando el reclutador pide `sort=best_fit`, la API debe ordenar por `fit_score` descendente con los `null` al final, después por `created_at` descendente y después por `id` descendente.
- CA-F3-03-02 · Cuando el reclutador pide `only_covering_required_skills=true`, la API debe devolver solo las postulaciones con `covers_all_required_skills = true`, también combinado con `stage`, y `total` debe contar solo esas.
- CA-F3-03-03 · Si no se envía `sort`, la API debe mantener el orden `newest` de la spec 002 (`created_at DESC, id DESC`).
- CA-F3-03-04 · La interfaz debe abrir la lista con "Mejor encaje" solo si la URL no trae `sort`, y debe conservar `sort`, `only_covering_required_skills` y `stage` al volver del detalle.
- CA-F3-03-05 · Cuando la URL trae `sort`, `only_covering_required_skills` o `stage`, la interfaz debe aplicar esos valores por encima de la regla de apertura por defecto.
- CA-F3-03-06 · Cuando falla la API al cargar el listado, la interfaz debe mostrar un estado de error con reintento, y debe distinguir los estados de carga y vacío.
- CA-F3-03-07 · La interfaz debe formatear la puntuación con `Intl.NumberFormat(locale, {maximumFractionDigits: 0})` en el idioma activo.
- CA-F3-03-08 · El sistema debe responder el listado en 300 ms o menos incluso con `only_covering_required_skills=true`, `stage` y paginación, usando el índice compuesto de §15.

### RF-F3-04 · La decisión es humana · I

**Por qué:** constitución IV; el jurado lo va a preguntar.

- CA-F3-04-01 · `recompute_fit` y el comando de §7.4 no deben cambiar `stage`, `rejection_reasons`, `rejection_internal_note` ni la retroalimentación de ninguna postulación, sea cual sea la puntuación.
- CA-F3-04-02 · Cuando `recompute_fit` o el comando escriben la caché, el sistema debe actualizar `updated_at` por `onupdate` y no debe presentar ese cambio como una acción del reclutador.
- CA-F3-04-03 · Cuando F1 relanza el análisis con la fila bloqueada solo durante la escritura, una petición simultánea de `/stage` o `/reject` debe esperar y aplicar su cambio sin perderlo, sin mantener el bloqueo durante las llamadas externas.

### Criterios de API

Continúan la numeración de 002 y se redactan en EARS, con sujeto explícito y verbo "debe".

- CA-API-36 · Cuando el reclutador consulta el listado, la API debe incluir en cada elemento `fit_score` como número en el JSON (no como cadena) y `covers_all_required_skills`.
- CA-API-37 · Cuando el reclutador envía un `sort` desconocido o un valor de `only_covering_required_skills` distinto de `true` o `false`, la API debe responder `422 validation_error` con el motivo bajo `fields.sort` o `fields.only_covering_required_skills`.
- CA-API-38 · Cuando el candidato consulta `GET /v1/applications/tracking`, la API no debe incluir `fit_score`, `covers_all_required_skills` ni `fit`.
- CA-API-39 · Cuando se ejecutan `recompute_fit` o el comando con `caplog` en DEBUG, el sistema no debe escribir en el log nombres, emails, usuarios ni URLs de evidencia.
- CA-API-40 · Cuando se publica `/openapi.json`, la API debe declarar `ApplicationSort`, `EvidenceLevel`, `MatchExplanation`, el campo `fit` y sus modelos, y el job `frontend-contract` debe pasar con los tipos regenerados.
- CA-API-41 · Cuando el reclutador consulta el detalle, la API debe incluir `evidence_count` en cada requisito de `fit` con el total de filas detectadas.
- CA-API-42 · Cuando el reclutador envía `1`, `0`, `yes`, `no`, `on` u `off` como booleano, la API debe responder `422 validation_error` con `validation_error` bajo la clave del parámetro correspondiente.

## 12. Decisiones

| # | Pregunta | Decisión |
|---|---|---|
| Q-01 | ¿Qué cuenta como requisito cubierto en el filtro y en el resumen? | Solo con código detectado (`met` o `partial`). Lo declarado puntúa pero no cubre (22 nov) |
| Q-02 | ¿RF-F3-05 (explicación con LLM) entra en la 004? | No. Se aplaza a después de F6, que creará `LLMProvider` (22 nov) |
| Q-03 | ¿Quién implementa `evidence_level` (RF-F1-03)? | La 004, con firma definitiva en §6 y código en `app/core/evidence.py`; la 003 la referencia. Confirmada el 22 nov |
| Q-04 | ¿Se recalcula al cambiar los requisitos? | No hace falta: solo se editan en `draft`, sin postulaciones. `on_requirements_changed` sigue vacío y la 001 lo invoca sin efecto; la 002 deja de decir que lo rellena F3 (22 nov, pendiente en MR de docs) |
| Q-05 | ¿El orden por defecto de la API pasa a ser `best_fit`? | No: la API sigue con `newest` y el panel pide `best_fit`. CA-B-09-01 y 002 §13.4 se acotan a la API (22 nov, pendiente en MR de docs) |
| Q-06 | ¿El detalle calcula con la hora actual? | No: con `fit_computed_at`, para que coincida con la caché mientras los umbrales no cambien (§7.3) |
| Q-07 | ¿Cómo se distingue la puntuación provisional si la 004 se integra antes que la 003? | Con una marca propia de F3 (`fit.provisionalScoreNotice`), calculada desde el estado del análisis sin publicar `analysis_status` en el contrato de la 004 (22 nov) |
| Q-08 | ¿Quién ejecuta el recálculo tras desplegar la 004? | Una persona del equipo, manualmente tras el merge y antes de la demo; no entra en CI ni en `smoke-prod` (22 nov) |

## 13. Coordinación con la spec 003 (Raúl)

1. **`evidence_level`** (Q-03): la firma y el comportamiento de §6 son definitivos y la función vive en `app/core/evidence.py`, implementada por la 004. F1 la reutiliza sin redefinirla. El perfil verificado de F1 (RF-F1-04) debe usar `reference_time = fit_computed_at` de la postulación, no `analysis_finished_at`, para que la misma habilidad no se vea `strong` en una pantalla y `weak` en otra (22 nov).
2. **`recompute_fit`**: F1 la llama en la transacción que escribe las evidencias (§7.2) y bloquea la fila con `FOR UPDATE` solo mientras escribe las evidencias y la caché, nunca durante las llamadas a GitHub/GitLab (hasta 60 s, RNF-BE-11). Así `/stage` y `/reject` no quedan esperando.
3. **Mismos endpoints:** las dos specs añaden campos al listado y al detalle del reclutador (F1 añade `analysis_status` y `analysis_error`; F3, lo de §8). Cada spec regenera `openapi.json` y `types.gen.ts` en su propio MR cuando cambia endpoints; la que se integre segunda lo regenera sobre `main` antes del merge. El job `frontend-contract` se ejecuta en todos los MRs que cambian endpoints (22 nov).
4. **Puntuación provisional:** una postulación con cuentas tiene, hasta que termina el análisis, una puntuación calculada solo con lo declarado. El panel la distingue con la marca propia de F3 de §10.2, sin depender de que F1 ya esté integrada.
5. **Orden de integración:** no hay requisito de orden entre 003 y 004; la marca de §10.2 cubre el caso de que la 004 se integre primero.

## 14. Cambios en documentos compartidos (MR de docs)

La 004 entra por tres MRs (M-33): uno de docs (esta spec, el informe de hallazgos y los cambios planteados aquí), uno de backend y uno de frontend. Los cambios en `specs/000-mvp/rf.md` ya están presentes como modificación sin confirmar en el árbol de trabajo; los demás quedan planteados aquí y se aplican en el MR de docs de la 004, sin mezclarlos con código (constitución XII).

- §10, fila RF-B-09: se quita la parte de F3, que pasa a esta spec, y queda solo la de F1.
- §10, fila RF-F3-03: se borra, porque la cubre esta spec.
- §10, filas nuevas: RF-F3-05 aplazado (Q-02) y el refresco de la caché con el paso del tiempo (§7.3).
- §4.3, RF-F3-01: se aclara que no se recalcula al cambiar los requisitos, porque solo se editan en borrador (Q-04).
- **Pendiente en `rf.md` §10:** la fila RF-F1-01 debe decir que `evidence_level` la implementa la 004 (Q-03).
- **Pendiente en la spec 002:** la tabla de §4 debe dejar de decir que F3 rellena `on_requirements_changed` (Q-04), y §13.4 y CA-B-09-01 deben acotarse al comportamiento por defecto de la API (Q-05).
- **Pendiente en la spec 002:** los criterios CA-API-21 a CA-API-35 deben redactarse en EARS con sujeto y verbo "debe", como los de §11 (M-20).
- **Pendiente en la spec 001:** §7.2 (G-10) debe aclarar que `on_requirements_changed` se invoca sin efecto en `draft` (Q-04).
- **`docs/decisions.md`:** registrar la ejecución manual del comando de §7.4 (Q-08).

## 15. Cambios en código existente

- **Datos:** **no hace falta ninguna migración** para las columnas de caché: `fit_score`, `covers_all_required_skills`, `fit_computed_at` y el índice `(job_opening_id, fit_score DESC NULLS LAST)` ya existen (`app/models/application.py`). Se añade una migración aditiva con el índice compuesto `(job_opening_id, covers_all_required_skills, fit_score DESC NULLS LAST)` para el filtro combinado (M-37, CA-F3-03-08).
- **Módulo nuevo:** `app/core/evidence.py` con `evidence_level` y la dataclass `EvidenceThresholds` (Q-03, M-08).
- **Spec 002:** el servicio `create` llama a `recompute_fit` antes del commit; los esquemas del listado y del detalle reciben los campos de §8; el repositorio del listado recibe `sort` y `only_covering_required_skills`.
- **Configuración:** `EVIDENCE_STRONG_MIN_REPOSITORIES` y `EVIDENCE_RECENT_ACTIVITY_DAYS` se leen con `os.getenv` en `app/core/evidence.py` y se validan al arrancar; se documentan en `.env.example`. No se crea `app/core/config.py` (M-26).
- **Enums:** `ApplicationSort`, `EvidenceLevel` y `MatchExplanation` como `StrEnum` en `app/models/enums.py`, usados por los esquemas Pydantic para que `/openapi.json` los publique (M-32).
- **Contrato:** regenerar `frontend/openapi/openapi.json` y ejecutar `npm run generate:api` en el MR que cambie endpoints; si la 003 se integra después, regenerar de nuevo sobre `main` (M-18).
- **Dependencias nuevas:** ninguna.

## 16. Rendimiento

- `calculate_fit` ≤ 100 ms (RNF-BE-12, CA-F3-01-08). En la práctica son microsegundos: unas decenas de requisitos y unos cientos de filas.
- El listado sigue ≤ 300 ms (RNF-BE-09, CA-F3-03-08): `best_fit` usa el índice existente, el filtro de cobertura usa el índice compuesto de §15 y no se cargan evidencias.
- El detalle carga requisitos, habilidades y evidencias con `selectinload`, sin consultas N+1, y responde en ≤ 300 ms (CA-F3-02-12).
