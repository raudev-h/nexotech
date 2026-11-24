/**
 * Etapas de una postulación y qué avances ofrece el panel (spec 002 §8).
 *
 * El backend decide y responde `409 invalid_stage_transition`; esto solo evita
 * ofrecer botones que fallarían seguro. Los valores coinciden con el enum
 * `ApplicationStage` del contrato: `applicationsContract.test.ts` lo comprueba
 * con `expectTypeOf`, así que un cambio del contrato rompe el build (T-FE-20.01).
 */
export const STAGES = ['received', 'in_review', 'interview', 'offer', 'rejected'] as const

export type Stage = (typeof STAGES)[number]

/** Etapas activas en el orden en que se avanza. `rejected` va aparte, por `/reject`. */
const ACTIVE_STAGE_ORDER: readonly Stage[] = ['received', 'in_review', 'interview', 'offer']

export function isStage(value: unknown): value is Stage {
  return typeof value === 'string' && (STAGES as readonly string[]).includes(value)
}

/** Etapas posteriores a la actual. Una postulación descartada no avanza. */
export function reachableStages(current: Stage): Stage[] {
  const index = ACTIVE_STAGE_ORDER.indexOf(current)
  return index === -1 ? [] : ACTIVE_STAGE_ORDER.slice(index + 1)
}

/** Si el avance se salta alguna etapa, el panel pide confirmación (CA-B-09-07). */
export function skipsStages(from: Stage, to: Stage): boolean {
  return ACTIVE_STAGE_ORDER.indexOf(to) - ACTIVE_STAGE_ORDER.indexOf(from) > 1
}
