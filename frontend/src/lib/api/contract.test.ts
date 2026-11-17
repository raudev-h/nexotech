import { describe, expect, it } from 'vitest'
import contract from '../../../openapi/openapi.mock.json'

describe('contrato mock de las fases 0 a 4', () => {
  it('expone autenticación y el catálogo de habilidades', () => {
    expect(Object.keys(contract.paths).sort()).toEqual([
      '/auth/login',
      '/auth/logout',
      '/auth/session',
      '/skills',
    ])
  })

  it('define SessionResponse, Recruiter, ErrorResponse, Skill y SkillCategory', () => {
    expect(contract.components.schemas.SessionResponse).toBeDefined()
    expect(contract.components.schemas.Recruiter).toBeDefined()
    expect(contract.components.schemas.ErrorResponse).toBeDefined()
    expect(contract.components.schemas.Skill).toBeDefined()
    expect(contract.components.schemas.SkillCategory).toBeDefined()
  })

  it('el catálogo es de solo lectura y devuelve una lista', () => {
    const skillsPath = contract.paths['/skills'] as {
      get?: unknown
      post?: unknown
      put?: unknown
      patch?: unknown
      delete?: unknown
    }
    expect(skillsPath.get).toBeDefined()
    expect(skillsPath.post).toBeUndefined()
    expect(skillsPath.put).toBeUndefined()
    expect(skillsPath.patch).toBeUndefined()
    expect(skillsPath.delete).toBeUndefined()
    expect(contract.components.schemas.SkillCategory.enum).toEqual([
      'language',
      'framework',
      'database',
      'tool',
      'cloud',
    ])
  })

  it('usa un token Bearer', () => {
    expect(contract.components.securitySchemes.bearerAuth).toEqual({
      type: 'http',
      scheme: 'bearer',
    })
  })

  it('no define endpoints de registro ni de refresh', () => {
    const paths = Object.keys(contract.paths).join(' ')
    expect(paths).not.toContain('register')
    expect(paths).not.toContain('refresh')
  })

  it('no expone alias ni recursos de aprendizaje en el catálogo público', () => {
    const properties = Object.keys(
      contract.components.schemas.Skill.properties,
    )
    expect(properties).toEqual(['id', 'slug', 'name', 'category'])
  })
})
