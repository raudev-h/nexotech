import { describe, expect, it } from 'vitest'
import type { SkillCategory } from '../skills/skillApi'
import { groupDetectedSkills, type DetectedSkillSummary } from './groupDetectedSkills'

function skill(
  slug: string,
  category: SkillCategory,
  name = slug.toUpperCase(),
): DetectedSkillSummary {
  return { slug, name, category }
}

describe('groupDetectedSkills (T-FE-29)', () => {
  it('respeta el orden de la API y agrupa las categorías repetidas', () => {
    const result = groupDetectedSkills([
      skill('python', 'language'),
      skill('react', 'framework'),
      skill('typescript', 'language'),
      skill('docker', 'tool'),
      skill('postgresql', 'database'),
    ])

    expect(result).toEqual([
      {
        category: 'language',
        skills: [skill('python', 'language'), skill('typescript', 'language')],
      },
      { category: 'framework', skills: [skill('react', 'framework')] },
      { category: 'tool', skills: [skill('docker', 'tool')] },
      { category: 'database', skills: [skill('postgresql', 'database')] },
    ])
  })

  it('no muta la entrada aunque llegue congelada', () => {
    const input = Object.freeze([
      Object.freeze(skill('python', 'language')),
      Object.freeze(skill('react', 'framework')),
      Object.freeze(skill('typescript', 'language')),
    ])
    const before = structuredClone(input)

    const result = groupDetectedSkills(input)

    expect(input).toEqual(before)
    expect(result).not.toBe(input)
    expect(result[0]?.skills).not.toBe(input)
  })

  it('devuelve [] con un perfil sin habilidades detectadas', () => {
    expect(groupDetectedSkills([])).toEqual([])
  })
})
