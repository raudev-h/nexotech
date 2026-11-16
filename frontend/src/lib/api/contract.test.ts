import { describe, expect, it } from 'vitest'
import contract from '../../../openapi/openapi.mock.json'

describe('contrato mock de las fases 0 y 1', () => {
  it('solo expone los endpoints de autenticación', () => {
    expect(Object.keys(contract.paths).sort()).toEqual([
      '/auth/login',
      '/auth/logout',
      '/auth/session',
    ])
  })

  it('define SessionResponse, Recruiter y ErrorResponse', () => {
    expect(contract.components.schemas.SessionResponse).toBeDefined()
    expect(contract.components.schemas.Recruiter).toBeDefined()
    expect(contract.components.schemas.ErrorResponse).toBeDefined()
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
})
