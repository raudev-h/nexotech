# Spec 004 · Matching explicable (F3)

Versión 0.3 (borrador alineado con el código de la spec 003) · 24 de noviembre de 2026 · Aniel, revisa Raúl
Ruta en el repo: `specs/004-matching/spec.md` (plan y tareas en `specs/004-matching/backend/` y `specs/004-matching/frontend/`)

Estado: **borrador** (pasa a *aprobada* cuando los dos la aprueben en el MR; constitución I). Las 37 decisiones de `specs/004-matching/archive/findings-r1.md` quedan aplicadas el 22 de noviembre. Los cambios que afectan a documentos compartidos (`rf.md`, specs 001, 002 y 003) están planteados en §14 y se aplican en el MR de docs.

> Pendiente: `specs/004-matching/archive/findings-r2.md` (ronda 2 de QA, 23 nov, decisiones Q-09 a Q-20) se escribió sobre una v0.3 paralela de la rama `feat/003-frontend-implementation`. Al fusionar con `main` se tomó esta versión; las decisiones de la ronda 2 que no recoja quedan por reconciliar.

La v0.3 (24 nov, Raúl) alinea la spec con la 003, que ya tiene código en el MR !36: la 004 reutiliza el `evidence_level` de la 003 en lugar de implementar el suyo (Q-03 revisada, §6); la puntuación usa `evidence_level` y no `verified_evidence_level` (Q-09); `recompute_fit` se llama dentro de la transacción que guarda el análisis, también cuando falla (Q-10, §7.2); la marca de puntuación provisional usa el `analysis_status` que publica la 003 y la 004 se integra después de ella (Q-07 revisada); los criterios de API pasan a `CA-API-43` en adelante, porque la 003 usa del 36 al 42; se quita GitLab, que salió del MVP el 23 nov, y el campo `provider` de las evidencias, como en la 003; y se retira la exigencia de que el perfil de la 003 use `fit_computed_at` (§13).

Ajuste del 24 nov tras la revisión final del backend (T-BE-06.04): el último desempate de las evidencias es `repository_url` y `evidence_url`, no `id`, porque la evidencia del perfil de la 003 no lo expone (plan P-04, §7.1, CA-F3-02-02). El orden visible no cambia.

## 1. Objetivo

La reclutadora abre las postulaciones de una vacante y las ve ordenadas por encaje. En cada una ve, requisito por requisito, si el candidato lo cumple, con qué evidencia (enlaces al código) y qué le falta. Puede filtrar la lista para ver solo a quienes tienen código detectado para todos los obligatorios. La puntuación ordena, pero no decide: la etapa la sigue cambiando ella.

Sin LLM y sin red. `evidence_level` y `calculate_fit` son funciones puras: la misma entrada da siempre la misma salida, sin reloj, base de datos ni red (constitución III). `recompute_fit` y el comando de §7.4 son servicios con sesión: leen y escriben en la base para guardar la caché (M-28).

**Cubre:** RF-F3-01, RF-F3-02, RF-F3-03 y RF-F3-04 de `specs/000-mvp/rf.md`, más la parte de F3 que la spec 002 dejó pendiente en RF-B-09.
**Paso de la demo:** 5 (postulaciones ordenadas y explicadas).

### La regla de evidencia fuerte o débil (RF-F1-03) es de la 003

F3 no puede puntuar sin RF-F1-03, que pertenece a F1. La 003 ya la implementa en `app/services/verified_profile.py` (spec 003 §9), así que la 004 la **reutiliza** sin redefinirla (Q-03, revisada el 24 nov). §6 resume lo que la 004 necesita saber de ella.

## 2. Alcance

- La función pura `calculate_fit`: puntuación, cobertura de obligatorios y explicación por requisito.
- `recompute_fit`: guarda la caché de la postulación (`fit_score`, `covers_all_required_skills`, `fit_computed_at`).
- El cálculo al crear la postulación y un comando manual para recalcular las postulaciones que ya existan.
- En el panel del reclutador: la puntuación en el listado, el orden por encaje, el filtro "cubre los obligatorios", la explicación en el detalle y la marca de puntuación provisional de F3.

## 3. Fuera del alcance

- **RF-F3-05**, la explicación en lenguaje natural con LLM (deseable). Se aplaza (Q-02) y se anota en `rf.md` §10. `LLMProvider` y `TemplateProvider` llegarán con F6, que es la que más los necesita.
- Detectar habilidades, el análisis de repos y relanzarlo (F1, spec 003). Aquí solo se **leen** las filas `detected`.
- La regla de evidencia fuerte o débil (RF-F1-03) y sus umbrales: son de la 003 (§6).
- Publicar `analysis_status` en el panel: lo hace la 003 (spec 003 §11.3). La 004 lo lee para su marca de "puntuación provisional" (§10.2).
- Cualquier dato de F3 en el seguimiento del candidato: RF-B-08 prohíbe mostrarle la puntuación, y la explicación la revela.
- Cambiar pesos o valores desde la interfaz.
- Recalcular de forma periódica o automática: el comando de §7.4 lo ejecuta manualmente una persona cuando haga falta.

## 4. Dependencias de otras specs

| Depende de | Qué necesita | Estado al escribir esta spec |
|---|---|---|
| Spec 002 | El listado y el detalle del reclutador y el servicio de crear la postulación | Backend y frontend en `main` (24 nov) |
| Spec 003 (F1) | `evidence_level` y sus umbrales (§6); el guardado del análisis, que llamará a `recompute_fit` (§7.2); `analysis_status` en el listado y el detalle del reclutador (§10.2) | Backend en curso en el MR !36 (24 nov) |

La 004 se integra **después** de la 003 (Q-07): su backend usa `evidence_level` y el guardado del análisis de la 003, y su frontend lee `analysis_status`. El backend de la 004 puede empezar en una rama que parta de la de la 003, pero no se integra antes que ella. Los archivos `backend/plan.md`, `backend/tasks.md`, `frontend/plan.md` y `frontend/tasks.md` se generan al preparar la implementación, después de aprobar esta spec; no son requisito para aprobarla (flujo spec → plan → tareas → código).

## 5. Convenciones

- Mismas convenciones que las specs 001 y 002: prioridad I/D, identificadores en inglés, ningún texto visible en el código y criterios EARS con sujeto explícito y verbo "debe". Los criterios de API de §11 se redactan también en EARS (M-20).
- Criterios: `CA-F3-01-NN` a `CA-F3-04-NN`. Los de `evidence_level` son los de la 003 (`CA-F1-03-NN`). Los criterios de API **continúan la numeración de 003**, que llegó a `CA-API-42`: `CA-API-43` en adelante.
- Valores del glosario (constitución): `EvidenceLevel` = `strong` / `weak` (ya existe, de la 003); `MatchExplanation` = `met` / `partial` / `declared` / `no_evidence`.
- Nuevo enum `ApplicationSort` = `newest` / `best_fit`.

## 6. Nivel de evidencia (RF-F1-03)

La 004 usa `evidence_level` de la spec 003 (§9), en `app/services/verified_profile.py`, con los umbrales de `app/services/analysis_settings.py`: `EVIDENCE_STRONG_MIN_REPOSITORIES` (por defecto 2) y `EVIDENCE_RECENT_ACTIVITY_MONTHS` (por defecto 12). No añade variables de entorno. Lo que la 004 necesita saber:

- Recibe las evidencias de **una** habilidad, la fecha de referencia y los dos umbrales. Es pura: no lee el reloj, la base de datos ni la red.
- Cuenta los repos distintos por `repository_full_name` sin distinguir mayúsculas, y la actividad reciente en meses de calendario, con el límite incluido.
- Devuelve `strong` o `weak`. Con la lista vacía devuelve `weak`, así que `calculate_fit` solo la llama cuando hay filas `detected` (§7.1).
- **La puntuación usa `evidence_level`**, calculado con la cuenta esté verificada o no, y no `verified_evidence_level` (Q-09). Verificar la cuenta no cambia la puntuación ni obliga a recalcularla. El panel ya marca cuando un nivel depende de una cuenta sin verificar (spec 003, CA-F1-04-08).
- Sus criterios son los de la 003 (`CA-F1-03-NN`); la 004 no añade otros.

## 7. Matching (RF-F3-01, RF-F3-02)

### 7.1 Cálculo: `calculate_fit(requirements, evidence, *, reference_time, thresholds) -> FitResult`

`thresholds` son los dos umbrales de §6, que `calculate_fit` pasa tal cual a `evidence_level`.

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
- `repository_count`: número de repos distintos, contados como en `evidence_level` (§6); cuenta todos los que hay, no solo los 5 enlaces que se devuelven.
- `latest_activity_at`: el máximo de `last_activity_at` de las filas detectadas del requisito; `null` si todas son `NULL`.
- `evidence_count`: total de filas detectadas del requisito; permite avisar cuando se muestran solo 5 enlaces (§8.2, §10.2).

**Orden determinista:**
- Requisitos: primero los `required` y después los `preferred`; dentro de cada grupo, por `slug` de la habilidad (minúsculas y guiones, sin ambigüedad de tildes ni colación). `name` es solo el texto visible. Se elimina el desempate por `slug`, que era inalcanzable porque `skills.name` es único (M-35).
- Evidencias de un requisito: `last_activity_at` descendente con los `NULL` al final, después `repository_full_name`, después `file_path` con los `NULL` primero y, por último, `repository_url` y `evidence_url` ascendentes (la evidencia del perfil verificado de la 003 no expone `id`; dentro de un requisito, `repository_url` con `file_path` es única, así que el resultado es el mismo). Con estos criterios el orden es total; se retira la afirmación de que la fila de lenguaje siempre va antes que los archivos, que solo se cumple si comparten fecha (M-11).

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
| Al crear una postulación | Spec 002, servicio `create` | En la misma transacción, después de guardar las habilidades declaradas y antes del commit. Así una postulación sin cuenta ya tiene su puntuación definitiva y una con cuenta tiene la provisional, calculada solo con lo declarado |
| Al guardar el resultado de un análisis, `completed` o `failed` | Spec 003 (F1), desde `on_analysis_saved` (spec 003 §4 y §6.1) | En la misma transacción que escribe las filas `detected` y el estado del análisis, antes del commit, con la fila ya bloqueada con `FOR UPDATE` (Q-10, §13.2). También con `failed`: un análisis relanzado que falla borra las filas `detected` del anterior, y sin recalcular la puntuación se quedaría con las evidencias borradas. Si `recompute_fit` falla, se revierte la transacción entera y el análisis sigue `running`, así que el barrido de la 003 lo reintenta |
| Al relanzar un análisis | — | **No hace falta.** Relanzar solo reclama el análisis y no cambia las evidencias; la puntuación se recalcula cuando se guarda su resultado |
| Al cambiar los requisitos de la vacante | — | **No hace falta.** Los requisitos solo se editan en `draft` (spec 001, G-10) y una vacante en `draft` no tiene postulaciones. El punto de extensión `on_requirements_changed` que invoca la 001 sigue vacío y sin efecto; la tabla de 002 §4 deja de decir que lo rellena F3 (Q-04, pendiente en MR de docs) |

### 7.3 La fecha de referencia y el paso del tiempo

El nivel de evidencia depende de la fecha: un repo que hoy es "reciente" deja de serlo dentro de un año. Para que el listado y el detalle digan siempre lo mismo:

- El **detalle** vuelve a calcular la explicación con `reference_time = fit_computed_at`, no con la hora actual. Así el detalle y la puntuación del listado coinciden mientras los umbrales no cambien.
- Si `EVIDENCE_STRONG_MIN_REPOSITORIES` o `EVIDENCE_RECENT_ACTIVITY_MONTHS` cambian (o un despliegue usa valores distintos), las reglas de §6 cambian con el mismo `reference_time` guardado: antes de abrir el panel se ejecuta el comando de §7.4 (M-05, CA-F3-02-06). Sin ese paso, el detalle puede diferir de la caché.
- La caché no se refresca sola con el tiempo. Se acepta como limitación del MVP, porque la demo y la evaluación duran días, no meses. El comando de §7.4 la refresca cuando haga falta; es manual, sin programación automática (§3).

### 7.4 Comando de recálculo

`uv run --env-file ../.env python -m app.scripts.recompute_fit_scores` (ejecutar desde `backend/`, como el resto de comandos de `AGENTS.md`; `../.env` solo existe desde esa carpeta).

- Recalcula todas las postulaciones, con **una transacción y un commit por vacante**. Si falla una vacante, se registra su id y el error sin datos de candidato, se continúa con las demás y al terminar se informa en el log de cuántas se recalcularon y cuántas fallaron (CA-F3-01-10). No hay marcador de reanudación.
- Es idempotente: ejecutarlo dos veces seguidas **sin que cruce el límite de actividad reciente** deja las mismas puntuaciones. Si una evidencia cruza ese límite entre ejecuciones, `evidence_level`, `fit_score` y `covers_all_required_skills` cambian legítimamente (CA-F3-01-07).
- Lo ejecuta manualmente una persona del equipo tras desplegar la 004 y antes de la demo, para las postulaciones creadas antes (con `fit_score` a `NULL`), y cuando haga falta refrescar la caché. No entra en CI ni en `smoke-prod` (M-16); queda registrado en `docs/decisions.md` en el MR de docs.

## 8. API

Mismas reglas que las specs 001 y 002 (prefijo `/v1`, errores `{"code", "message", "fields"?}`, paginación `{items, total, page, page_size}`). **Todos los cambios son aditivos** (constitución XI): no se quita ni se renombra nada. **No hay rutas nuevas.**

### 8.1 `GET /v1/recruiter/job-openings/{id}/applications`

Campos nuevos en cada elemento:

| Campo | Tipo | Notas |
|---|---|---|
| `fit_score` | número (2 decimales) o `null` | En el JSON es un número, no una cadena: `25,00` se serializa como `25.0`. `null` solo en postulaciones anteriores a la 004 que el comando aún no ha recalculado. El test compara por valor, no por la representación textual (CA-API-43) |
| `covers_all_required_skills` | `bool` o `null` | `null` en el mismo caso |

Parámetros de consulta nuevos:

| Parámetro | Valores | Por defecto | Efecto |
|---|---|---|---|
| `sort` | `newest`, `best_fit` | `newest` | `newest`: `created_at DESC, id DESC` (el orden de la 002 con desempate estable). `best_fit`: `fit_score DESC NULLS LAST`, luego `created_at DESC` y luego `id DESC` |
| `only_covering_required_skills` | `true`, `false` | `false` | `true`: solo las postulaciones con `covers_all_required_skills = true` |

- Se combinan con el filtro `stage` de la 002. `total` cuenta las postulaciones después de aplicar todos los filtros.
- Se aceptan solo los literales `true` y `false`. Los valores que Pydantic/FastAPI aceptan por defecto (`1`, `0`, `yes`, `no`, `on`, `off`) y cualquier otro se rechazan con `422 validation_error` y `fields.only_covering_required_skills = ['literal_error']` (CA-API-49). Un `sort` desconocido responde `422 validation_error` con `fields.sort = ['enum']`. El motivo es el tipo de error de Pydantic, como en el resto de la API (manejador global de la 001; `fields.stage = ['enum']` en la 002).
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
- `evidence` lleva como máximo **5** enlaces por requisito, en el orden de §7.1. `evidence_count` dice cuántas filas detectadas hay en total y `repository_count` cuántos repos distintos; la interfaz muestra "5 de N" cuando se han recortado (CA-F3-02-08, CA-API-48). El tope de 5 es una constante del código, no una variable de entorno.
- `repository_count` y `latest_activity_at` siguen las definiciones de §7.1 y permiten que la interfaz explique un `partial` (p. ej. "1 repo, última actividad en marzo de 2025").
- En el estado `declared`, `evidence` está vacía y `evidence_count` es 0: lo declarado no tiene prueba que enlazar.

### 8.3 Lo que no cambia

- `GET /v1/applications/tracking` **no** incluye nada de F3 (RF-B-08, CA-B-08-02).
- No hay códigos de error nuevos.

## 9. Privacidad y logs

- Los enlaces de evidencia contienen el usuario de GitHub y solo salen en endpoints de reclutador, que ya ven ese usuario en la 002.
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
- Cuando `analysis_status` es `pending` o `running` (campo de la 003, en el listado y en el detalle), el panel muestra junto a la puntuación la marca `fit.provisionalScoreNotice` ("Puntuación provisional hasta que termine el análisis"). Con `completed`, `failed` o `not_applicable` no la muestra: la puntuación ya no cambiará hasta un nuevo análisis (CA-F3-02-07).
- Cuando un requisito tiene más de 5 filas detectadas, se muestra `fit.evidenceTruncated` ("Mostrando 5 de {{count}} enlaces") con el `evidence_count` del JSON (CA-F3-02-08).
- **Nunca** "no sabe" ni "no tiene" (constitución IV): que no haya código público no prueba que el candidato no tenga la habilidad. El test de paridad ES/EN comprueba que las claves `fit.*` de esta sección existan en `es.json` y `en.json` y aplica una regex sobre sus valores para prohibir esas frases y sus equivalentes en inglés (CA-F3-02-10).
- Si falla la API al cargar el detalle, se muestra un estado de error con reintento; no se presenta un `fit` ausente como si la postulación no tuviera encaje (CA-F3-02-09).
- Los enlaces de evidencia abren en una pestaña nueva con `rel="noopener noreferrer"`.
- Los botones de etapa de la 002 no cambian. Nada en la pantalla avanza o descarta por sí solo.
- Todas las claves nuevas (`fit.scoreColumn`, `fit.coversRequired`, `fit.sortBestFit`, `fit.sortNewest`, `fit.onlyCovering`, `fit.requiredSummary`, `fit.preferredSummary`, `fit.statusMet`, `fit.statusPartial`, `fit.statusDeclared`, `fit.statusNoEvidence`, `fit.provisionalScoreNotice`, `fit.evidenceTruncated`, `fit.emptyState`, `fit.errorState` y `fit.retry`) existen redactadas en `es` y en `en` (constitución IX).

## 11. Criterios de aceptación

Cada criterio tiene al menos un test con su id en el nombre o en el docstring (constitución VII, RNF-BE-19). Los tests de las funciones puras no usan la base de datos, la red ni mocks de red (RNF-BE-20).

### RF-F3-01 · Puntuación de encaje · I

**Por qué:** es lo que ordena la lista del paso 5; tiene que ser explicable y reproducible para que la reclutadora confíe en ella.

- CA-F3-01-01 · Con los candidatos A, B, C y D de §7.1, `calculate_fit` debe devolver 67,86, 25,00, 57,14 y 0,00, con la cobertura de la tabla.
- CA-F3-01-02 · La función `calculate_fit` debe devolver el mismo resultado con la misma entrada, sea cual sea el orden de las listas de entrada, incluidos los empates de evidencias.
- CA-F3-01-03 · Si una habilidad está declarada y también detectada, entonces `calculate_fit` debe usar el estado de la detectada.
- CA-F3-01-04 · Las evidencias de habilidades que la vacante no pide no deben cambiar la puntuación.
- CA-F3-01-05 · Cuando se crea una postulación, el sistema debe guardar `fit_score`, `covers_all_required_skills` y `fit_computed_at` en la misma transacción: 25,00 para el candidato B postulándose solo con declaradas y 0,00 sin declaradas.
- CA-F3-01-06 · Cuando cambian las filas `detected` de una postulación y se llama a `recompute_fit`, el sistema debe actualizar la caché en esa transacción, sin hacer commit por su cuenta.
- CA-F3-01-07 · El comando de §7.4 debe rellenar las postulaciones con `fit_score` a `NULL` y, ejecutado dos veces seguidas sin cruzar el límite de actividad reciente, debe dejar las mismas puntuaciones; si una evidencia cruza el límite, debe recalcularla.
- CA-F3-01-08 · Calcular la puntuación y la explicación de una postulación con 20 requisitos y 300 evidencias debe tardar como máximo 100 ms (RNF-BE-12).
- CA-F3-01-09 · Cuando `calculate_fit` recibe una lista de requisitos vacía, debe devolver `score = 0,00`, recuentos `0/0` y `covers_all_required_skills = false`, sin dividir por cero.
- CA-F3-01-10 · Cuando falla una vacante durante el comando de §7.4, el sistema debe registrar su id y el error sin datos de candidato, continuar con las demás e informar al final del número de recalculadas y de fallidas.
- CA-F3-01-11 · Cuando se guarda el resultado de un análisis, `completed` o `failed`, el sistema debe recalcular la caché en la misma transacción; con `failed` tras un análisis `completed`, la puntuación debe dejar de contar las evidencias borradas.
- CA-F3-01-12 · Si `recompute_fit` falla al guardar un análisis, entonces el sistema debe revertir la transacción entera: ni las evidencias, ni el estado del análisis, ni la caché deben cambiar.
- CA-F3-01-13 · Cuando el candidato verifica su cuenta, `fit_score` y `covers_all_required_skills` no deben cambiar (Q-09).

### RF-F3-02 · Explicación por requisito · I

**Por qué:** un número solo no dice nada; la tesis es que la reclutadora vea qué está probado, dónde y qué falta.

- CA-F3-02-01 · La función `calculate_fit` debe asignar `met`, `partial`, `declared` o `no_evidence` a cada requisito según la tabla de §7.1, y los recuentos de obligatorios y deseables cubiertos según la regla de cobertura.
- CA-F3-02-02 · El detalle de la postulación debe incluir `fit` con los requisitos ordenados por `slug` (§7.1), las evidencias ordenadas por `last_activity_at`, `repository_full_name`, `file_path`, `repository_url` y `evidence_url`, con `evidence_count` por requisito y como máximo 5 enlaces.
- CA-F3-02-03 · Con los mismos umbrales, el `fit` del detalle debe calcularse con `reference_time = fit_computed_at`: aunque pase el tiempo, sus estados deben corresponder a la puntuación guardada.
- CA-F3-02-04 · La interfaz debe mostrar "Sin evidencia" para `no_evidence` y "Declarada, sin verificar" para `declared`, en los dos idiomas, y ningún texto de la interfaz debe decir que el candidato "no sabe" o "no tiene" una habilidad.
- CA-F3-02-05 · Si `fit` es `null`, entonces el detalle debe mostrar el resto de la postulación sin error.
- CA-F3-02-06 · Cuando cambien los umbrales de evidencia, el sistema debe ejecutar el comando de §7.4 antes de abrir el panel, porque la explicación calculada con `fit_computed_at` puede dejar de coincidir con la caché.
- CA-F3-02-07 · Cuando `analysis_status` sea `pending` o `running`, el panel debe mostrar la marca `fit.provisionalScoreNotice` de §10.2; con cualquier otro estado, no debe mostrarla.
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
- CA-F3-03-08 · El sistema debe responder el listado con `only_covering_required_skills=true`, `stage` y paginación sin consultas adicionales y usando el índice compuesto de §15. El objetivo de 300 ms (RNF-BE-09) no se exige en producción: el 23 nov se aceptó que el listado de la 002 lo supere (p95 329 ms, por la latencia de red hasta Supabase; `docs/decisions.md`), y la 004 no debe empeorarlo de forma apreciable.

### RF-F3-04 · La decisión es humana · I

**Por qué:** constitución IV; el jurado lo va a preguntar.

- CA-F3-04-01 · `recompute_fit` y el comando de §7.4 no deben cambiar `stage`, `rejection_reasons`, `rejection_internal_note` ni la retroalimentación de ninguna postulación, sea cual sea la puntuación.
- CA-F3-04-02 · Cuando `recompute_fit` o el comando escriben la caché, el sistema debe actualizar `updated_at` por `onupdate` y no debe presentar ese cambio como una acción del reclutador.
- CA-F3-04-03 · Cuando F1 guarda un análisis con la fila bloqueada solo durante la escritura, una petición simultánea de `/stage` o `/reject` debe esperar y aplicar su cambio sin perderlo, sin mantener el bloqueo durante las llamadas externas.

### Criterios de API

Continúan la numeración de 003 y se redactan en EARS, con sujeto explícito y verbo "debe".

- CA-API-43 · Cuando el reclutador consulta el listado, la API debe incluir en cada elemento `fit_score` como número en el JSON (no como cadena) y `covers_all_required_skills`.
- CA-API-44 · Cuando el reclutador envía un `sort` desconocido o un valor de `only_covering_required_skills` distinto de `true` o `false`, la API debe responder `422 validation_error` con el motivo bajo `fields.sort` o `fields.only_covering_required_skills`.
- CA-API-45 · Cuando el candidato consulta `GET /v1/applications/tracking`, la API no debe incluir `fit_score`, `covers_all_required_skills` ni `fit`.
- CA-API-46 · Cuando se ejecutan `recompute_fit` o el comando con `caplog` en DEBUG, el sistema no debe escribir en el log nombres, emails, usuarios ni URLs de evidencia.
- CA-API-47 · Cuando se publica `/openapi.json`, la API debe declarar `ApplicationSort`, `EvidenceLevel`, `MatchExplanation`, el campo `fit` y sus modelos, y el job `frontend-contract` debe pasar con los tipos regenerados.
- CA-API-48 · Cuando el reclutador consulta el detalle, la API debe incluir `evidence_count` en cada requisito de `fit` con el total de filas detectadas.
- CA-API-49 · Cuando el reclutador envía `1`, `0`, `yes`, `no`, `on` u `off` como booleano, la API debe responder `422 validation_error` con `literal_error` bajo la clave `only_covering_required_skills` (y `enum` bajo `sort` para un orden desconocido).

## 12. Decisiones

| # | Pregunta | Decisión |
|---|---|---|
| Q-01 | ¿Qué cuenta como requisito cubierto en el filtro y en el resumen? | Solo con código detectado (`met` o `partial`). Lo declarado puntúa pero no cubre (22 nov) |
| Q-02 | ¿RF-F3-05 (explicación con LLM) entra en la 004? | No. Se aplaza a después de F6, que creará `LLMProvider` (22 nov) |
| Q-03 | ¿Quién implementa `evidence_level` (RF-F1-03)? | La 003, que ya la tiene en `app/services/verified_profile.py`; la 004 la reutiliza con sus umbrales (§6). El 22 nov se decidió lo contrario, cuando la 003 no tenía código; se revisa el 24 nov para no tener dos funciones ni dos variables de entorno para la misma regla |
| Q-04 | ¿Se recalcula al cambiar los requisitos? | No hace falta: solo se editan en `draft`, sin postulaciones. `on_requirements_changed` sigue vacío y la 001 lo invoca sin efecto; la 002 deja de decir que lo rellena F3 (22 nov, pendiente en MR de docs) |
| Q-05 | ¿El orden por defecto de la API pasa a ser `best_fit`? | No: la API sigue con `newest` y el panel pide `best_fit`. CA-B-09-01 y 002 §13.4 se acotan a la API (22 nov, pendiente en MR de docs) |
| Q-06 | ¿El detalle calcula con la hora actual? | No: con `fit_computed_at`, para que coincida con la caché mientras los umbrales no cambien (§7.3) |
| Q-07 | ¿Cómo se distingue la puntuación provisional? | Con la marca `fit.provisionalScoreNotice`, mostrada según el `analysis_status` que publica la 003. La 004 se integra después de la 003 (revisada el 24 nov; el 22 nov se previó que la 004 pudiera integrarse antes) |
| Q-08 | ¿Quién ejecuta el recálculo tras desplegar la 004? | Una persona del equipo, manualmente tras el merge y antes de la demo; no entra en CI ni en `smoke-prod` (22 nov) |
| Q-09 | ¿La puntuación usa `evidence_level` o `verified_evidence_level`? | `evidence_level`. Con `verified_evidence_level`, todo candidato que no verifique su cuenta puntuaría como si solo hubiera declarado, que la 003 ya descartó (H-04), y verificar obligaría a recalcular. El panel ya marca los niveles que dependen de una cuenta sin verificar (24 nov) |
| Q-10 | ¿Dónde se recalcula al terminar un análisis? | En la transacción que guarda el resultado, antes del commit, con `completed` y con `failed`. La 003 sustituye `on_analysis_completed`, que se llamaba tras el commit y solo con `completed`, por `on_analysis_saved`, que se llama antes del commit y en los dos casos: así un análisis relanzado que falla no deja la puntuación con evidencias ya borradas, y la caché y las evidencias no pueden quedar desalineadas (24 nov) |

## 13. Coordinación con la spec 003 (Raúl)

1. **`evidence_level`** (Q-03): la implementa la 003 y la 004 la reutiliza (§6). El perfil verificado de la 003 la calcula con la hora actual y el detalle de la 004 con `fit_computed_at` (§7.3), así que, tras un recálculo antiguo, la misma habilidad podría verse `strong` en el perfil y `weak` en el encaje. Solo pasa si un repo cruza el límite de actividad reciente entre el recálculo y la consulta; con una demo de días se acepta, y el comando de §7.4 lo corrige.
2. **`recompute_fit`** (Q-10): la 003 la llama al guardar el resultado del análisis (spec 003 §6.1), dentro de la transacción y con la fila ya bloqueada con `FOR UPDATE`, nunca durante las llamadas a GitHub (hasta 60 s, RNF-BE-11). Así `/stage` y `/reject` no quedan esperando. La 003 llama ahí a su punto de extensión `on_analysis_saved(session, application_id)`, vacío hasta que la 004 lo rellena con `recompute_fit` (spec 003 §4).
3. **Mismos endpoints:** las dos specs añaden campos al listado y al detalle del reclutador (la 003 añade `analysis_status` y `analysis_error`; la 004, lo de §8). Como la 004 se integra después, regenera `openapi.json` y `types.gen.ts` sobre `main` con la 003 ya integrada. El job `frontend-contract` se ejecuta en todos los MRs que cambian endpoints (22 nov).
4. **Puntuación provisional:** una postulación con cuenta tiene, hasta que termina el análisis, una puntuación calculada solo con lo declarado. El panel la marca según `analysis_status` (§10.2).
5. **Orden de integración:** primero la 003 y después la 004 (Q-07).

## 14. Cambios en documentos compartidos (MR de docs)

La 004 entra por tres MRs (M-33): uno de docs (esta spec, el informe de hallazgos y los cambios de esta sección), uno de backend y uno de frontend. Todos los cambios de esta sección se aplican en el MR de docs de la 004, sin mezclarlos con código (constitución XII).

- **`rf.md`:** en §10 se borran las filas RF-B-09 (la parte de F1 la cubrió la 003 y la de F3 esta spec) y RF-F3-03, se une la fila de `on_analysis_completed` con la llamada a `recompute_fit`, la fila del refresco de la caché pasa a después del MVP (§7.3) y se añade RF-F3-05 aplazado (Q-02). En §4.3, RF-F3-01 aclara que no se recalcula al cambiar los requisitos, porque solo se editan en borrador (Q-04). Las filas de RF-F3-01 sobre `on_analysis_completed` y sobre el nivel verificado se borran, porque las resuelven Q-09 y Q-10.
- **Spec 003:** §4 y §6.1 sustituyen `on_analysis_completed` por `on_analysis_saved`, que se llama dentro de la transacción del guardado, con `completed` y con `failed`, y CA-F1-01-02 y CA-F1-01-20 cambian en consecuencia (Q-10). §9 y §16 dejan de dejarle a F3 la decisión del nivel (Q-09).
- **Spec 002:** la tabla de §4 deja de decir que F3 rellena `on_requirements_changed` (Q-04), y §13.4 y CA-B-09-01 se acotan al comportamiento por defecto de la API (Q-05). Los criterios CA-API-21 a CA-API-35 se redactan en EARS con sujeto y verbo "debe", como los de §11 (M-20).
- **Spec 001:** §7.2 (G-10) aclara que `on_requirements_changed` se invoca sin efecto en `draft` (Q-04).
- **`docs/decisions.md`:** se registran la ejecución manual del comando de §7.4 (Q-08) y el recálculo dentro de la transacción del análisis (Q-10).

## 15. Cambios en código existente

- **Datos:** **no hace falta ninguna migración** para las columnas de caché: `fit_score`, `covers_all_required_skills`, `fit_computed_at` y el índice `(job_opening_id, fit_score DESC NULLS LAST)` ya existen (`app/models/application.py`). Se añade una migración aditiva con el índice compuesto `(job_opening_id, covers_all_required_skills, fit_score DESC NULLS LAST)` para el filtro combinado (M-37, CA-F3-03-08).
- **Spec 002:** el servicio `create` llama a `recompute_fit` antes del commit; los esquemas del listado y del detalle reciben los campos de §8; el repositorio del listado recibe `sort` y `only_covering_required_skills`.
- **Spec 003:** `on_analysis_saved` llama a `recompute_fit` (§7.2, Q-10).
- **Configuración:** ninguna variable nueva; se usan los umbrales de la 003 (§6).
- **Enums:** `ApplicationSort` y `MatchExplanation` como `StrEnum` en `app/models/enums.py`, junto a `EvidenceLevel`, que ya existe, usados por los esquemas Pydantic para que `/openapi.json` los publique (M-32).
- **Contrato:** regenerar `frontend/openapi/openapi.json` y ejecutar `npm run generate:api` sobre `main` con la 003 ya integrada (M-18).
- **Dependencias nuevas:** ninguna.

## 16. Rendimiento

- `calculate_fit` ≤ 100 ms (RNF-BE-12, CA-F3-01-08). En la práctica son microsegundos: unas decenas de requisitos y unos cientos de filas.
- El listado hereda la desviación aceptada el 23 nov frente a RNF-BE-09 (p95 329 ms en producción frente a 300 ms; `docs/decisions.md`). La 004 no añade idas y vueltas a la base: `best_fit` usa el índice existente, el filtro de cobertura usa el índice compuesto de §15 y no se cargan evidencias (CA-F3-03-08).
- El detalle carga requisitos, habilidades y evidencias con `selectinload`, sin consultas N+1, y responde en ≤ 300 ms (CA-F3-02-12).
