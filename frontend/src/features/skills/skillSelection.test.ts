import { describe, expect, it } from 'vitest'
import { addSkillWithoutDuplicates, removeSkill } from './skillSelection'

describe('prevención de duplicados (CA-03-06 parcial)', () => {
  it('no añade dos veces la misma habilidad', () => {
    expect(addSkillWithoutDuplicates([], 'python')).toEqual(['python'])
    expect(addSkillWithoutDuplicates(['python'], 'python')).toEqual(['python'])
    expect(addSkillWithoutDuplicates(['python', 'python'], 'python')).toEqual([
      'python',
    ])
  })

  it('conserva el orden y el resto de habilidades', () => {
    expect(addSkillWithoutDuplicates(['python', 'react'], 'sql')).toEqual([
      'python',
      'react',
      'sql',
    ])
  })

  it('permite quitar una habilidad seleccionada', () => {
    expect(removeSkill(['python', 'react'], 'python')).toEqual(['react'])
  })
})
