import { describe, expect, it } from 'vitest'
import { reachableStages, skipsStages, type Stage } from './stageTransitions'

describe('reachableStages (T-FE-19.02, CA-B-09-04)', () => {
  const cases: [Stage, Stage[]][] = [
    ['received', ['in_review', 'interview', 'offer']],
    ['in_review', ['interview', 'offer']],
    ['interview', ['offer']],
    ['offer', []],
    ['rejected', []],
  ]

  for (const [stage, expected] of cases) {
    it(`desde ${stage} solo se puede avanzar a [${expected.join(', ')}]`, () => {
      expect(reachableStages(stage)).toEqual(expected)
    })
  }

  it('nunca ofrece rejected: el descarte va por su propio diálogo', () => {
    for (const [stage] of cases) {
      expect(reachableStages(stage)).not.toContain('rejected')
    }
  })
})

describe('skipsStages (T-FE-19.02, CA-B-09-07)', () => {
  it('avanzar una sola etapa no salta ninguna', () => {
    expect(skipsStages('received', 'in_review')).toBe(false)
    expect(skipsStages('in_review', 'interview')).toBe(false)
    expect(skipsStages('interview', 'offer')).toBe(false)
  })

  it('avanzar más de una etapa salta alguna', () => {
    expect(skipsStages('received', 'offer')).toBe(true)
    expect(skipsStages('received', 'interview')).toBe(true)
    expect(skipsStages('in_review', 'offer')).toBe(true)
  })
})
