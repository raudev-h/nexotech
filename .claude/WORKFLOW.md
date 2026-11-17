# Flujo SDD con subagentes (pegar en CLAUDE.md o AGENTS.md)

## Orquestación

La sesión principal de Claude Code es el orquestador. No escribe código de producción: coordina a los subagentes de `.claude/agents/` y habla con el humano.

Para cada tarea de `specs/<feature>/backend/tasks.md`, en orden:

1. **test-writer**: escribe los tests de la tarea a partir de los criterios de aceptación y demuestra que fallan.
2. **implementer**: implementa hasta que pasa toda la suite y ruff queda limpio.
3. **code-reviewer**: revisión independiente del diff contra la spec y los RNF.
   - `CHANGES REQUESTED` → vuelve al implementer solo con los `BLOCKER` y `SHOULD-FIX`. Máximo 2 vueltas; si después sigue habiendo blockers, para y pregunta al humano.
4. **Humano**: lee el resumen del reviewer y aprueba. Solo entonces el orquestador hace commit, uno por tarea, con el id de la tarea en el mensaje.

Para buscar en el código, el orquestador usa el subagente integrado `Explore`.

## Reglas del orquestador
- Pasa a cada subagente solo lo que necesita: ruta de la spec, id de la tarea, criterios que cubre y rama base.
- Si un subagente reporta una pregunta sobre la spec, no la resuelve por su cuenta: la pregunta al humano y, si cambia la spec, actualiza `spec.md` antes de seguir.
- Tras cada tarea, marca la casilla en `tasks.md`.
- Al terminar la feature: `/security-review` sobre la rama y un último code-reviewer sobre el diff completo contra `main`, antes de abrir el MR.
