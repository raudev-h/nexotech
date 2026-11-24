# Flujo SDD con subagentes (pegar en CLAUDE.md o AGENTS.md)

## Orquestación

La sesión principal de Claude Code es el orquestador. No escribe código de producción: coordina a los subagentes de `.claude/agents/` y habla con el humano.

Para cada tarea (o grupo de tareas, ver abajo) de `specs/<feature>/backend/tasks.md`:

1. **test-writer**: escribe los tests de la tarea a partir de los criterios de aceptación y demuestra que fallan.
2. **implementer**: implementa hasta que pasa toda la suite y ruff queda limpio.
3. **code-reviewer**: revisión independiente del diff contra la spec y los RNF.
   - `CHANGES REQUESTED` → vuelve al implementer solo con los `BLOCKER` y `SHOULD-FIX`. Máximo 2 vueltas; si después sigue habiendo blockers, para y pregunta al humano.
4. **Commit en cuanto el reviewer aprueba**: uno por tarea, con el id en el mensaje y la casilla marcada en `tasks.md` en el mismo commit. No se deja trabajo en verde sin commit: si la sesión se corta, se retoma desde `git log` y `tasks.md`. El humano revisa los commits (y puede pedir cambios) en vez de bloquear cada uno.

## Ir más rápido

- **Tests:** mientras se trabaja, solo los archivos de la tarea (`make test-files FILES=...`); la suite completa, en paralelo (`make test`, `pytest -n 8`, una base de datos por worker), una vez antes del review y otra en el review. `TEST_DATABASE_URL` se lee del `.env` de la raíz: no hace falta exportarlo.
- **Agrupar tareas pequeñas:** tareas consecutivas de la misma fase que tocan los mismos archivos (p. ej. varias de contrato) pasan juntas por un solo ciclo test-writer → implementer → code-reviewer. El commit sigue siendo uno por tarea cuando los cambios se separan limpiamente; si no, uno por grupo con todos los ids en el mensaje.
- **Paralelizar por dependencias, no por orden:** antes de empezar, mira el `Depende de:` de las tareas pendientes. Una tarea bloqueada (p. ej. por otra spec) no frena a las siguientes que no dependen de ella; dos líneas independientes pueden ir en worktrees distintos (`../nexotech-<spec>-<línea>`, cada uno con su base de datos `_test`). **Nunca dos agentes que ejecuten pytest a la vez en el mismo worktree**: comparten las bases de datos `_test` y los resultados se mezclan (falsos fallos). En un mismo worktree, los ciclos van uno detrás de otro.
- **Contrato con un comando:** las tareas `(contrato)` terminan con `make contract` (exporta `/openapi.json`, regenera `types.gen.ts` y pasa los tests de `src/lib/api`). `make check` = lint + tests + contrato.

Para buscar en el código, el orquestador usa el subagente integrado `Explore`.

## Reglas del orquestador
- Pasa a cada subagente solo lo que necesita: ruta de la spec, id de la tarea, criterios que cubre y rama base.
- Si un subagente reporta una pregunta sobre la spec, no la resuelve por su cuenta: la pregunta al humano y, si cambia la spec, actualiza `spec.md` antes de seguir.
- Tras cada tarea, marca la casilla en `tasks.md`.
- Al terminar la feature: `/security-review` sobre la rama y un último code-reviewer sobre el diff completo contra `main`, antes de abrir el MR.
