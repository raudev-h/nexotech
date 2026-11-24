import { describe, expect, it } from 'vitest'
import {
  FIT_A,
  FIT_B,
  FIT_C,
  FIT_D,
  FIT_E,
  FIT_CANDIDATES,
  FIT_NOT_COMPUTED,
  FIT_WITHOUT_PREFERRED,
} from './fitFixtures'

describe('fixtures de encaje de la spec §7.1 (T-FE-73)', () => {
  it('los cinco candidatos tienen la puntuación y la cobertura de la tabla', () => {
    expect(
      Object.entries(FIT_CANDIDATES).map(([name, fit]) => [
        name,
        fit.score,
        fit.coversAllRequiredSkills,
        fit.required.covered,
        fit.required.total,
      ]),
    ).toEqual([
      ['A', 67.86, true, 2, 2],
      ['B', 25.0, false, 0, 2],
      ['C', 57.14, false, 1, 2],
      ['D', 0.0, false, 0, 2],
      ['E', 3.57, false, 0, 2],
    ])
  })

  it('los estados por requisito son los de la tabla, obligatorios primero', () => {
    expect(
      FIT_A.requirements.map((item) => [item.skill.slug, item.requirementType, item.status]),
    ).toEqual([
      ['fastapi', 'required', 'met'],
      ['postgresql', 'required', 'partial'],
      ['docker', 'preferred', 'declared'],
    ])
    expect(FIT_B.requirements.map((item) => item.status)).toEqual(['declared', 'declared', 'declared'])
    expect(FIT_C.requirements.map((item) => item.status)).toEqual(['met', 'no_evidence', 'met'])
    expect(FIT_D.requirements.map((item) => item.status)).toEqual([
      'no_evidence',
      'no_evidence',
      'no_evidence',
    ])
    expect(FIT_E.requirements.map((item) => item.status)).toEqual([
      'no_evidence',
      'no_evidence',
      'declared',
    ])
  })

  it('A tiene un requisito con 7 evidencias y 5 enlaces', () => {
    const fastapi = FIT_A.requirements[0]
    expect(fastapi?.evidenceCount).toBe(7)
    expect(fastapi?.evidence).toHaveLength(5)
  })

  it('E tiene un requisito con 2 evidencias sin verificar', () => {
    expect(FIT_E.requirements[0]?.unverifiedEvidenceCount).toBe(2)
  })

  it('el caso "sin calcular" es null y hay una vacante sin deseables', () => {
    expect(FIT_NOT_COMPUTED).toBeNull()
    expect(FIT_WITHOUT_PREFERRED.preferred.total).toBe(0)
    expect(
      FIT_WITHOUT_PREFERRED.requirements.every((item) => item.requirementType === 'required'),
    ).toBe(true)
  })
})
