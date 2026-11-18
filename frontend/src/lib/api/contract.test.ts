import { describe, expect, it } from 'vitest'
import contract from '../../../openapi/openapi.mock.json'

describe('contrato mock de las fases 0 a 7', () => {
  it('expone autenticación, el catálogo y las rutas del panel', () => {
    expect(Object.keys(contract.paths).sort()).toEqual([
      '/auth/login',
      '/auth/logout',
      '/auth/session',
      '/recruiter/job-postings',
      '/recruiter/job-postings/{id}',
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

  it('define el listado y el alta del panel con los tres estados y sin filtro de propietario', () => {
    const panelPath = contract.paths['/recruiter/job-postings'] as {
      get?: { security?: unknown }
      post?: { security?: unknown; requestBody?: unknown }
      put?: unknown
      patch?: unknown
      delete?: unknown
    }

    expect(panelPath.get).toBeDefined()
    expect(panelPath.get?.security).toBeDefined()
    expect(panelPath.post).toBeDefined()
    expect(panelPath.post?.security).toBeDefined()
    expect(panelPath.post?.requestBody).toBeDefined()
    expect(panelPath.put).toBeUndefined()
    expect(panelPath.patch).toBeUndefined()
    expect(panelPath.delete).toBeUndefined()
    expect(contract.components.schemas.JobPostingSummary).toBeDefined()
    expect(contract.components.schemas.JobPostingStatus.enum).toEqual([
      'draft',
      'published',
      'closed',
    ])
  })

  it('el alta no envía estado y devuelve el detalle en borrador', () => {
    expect(contract.components.schemas.JobPostingCreateRequest).toBeDefined()
    expect(contract.components.schemas.JobRequirementInput).toBeDefined()
    expect(contract.components.schemas.JobPostingDetail).toBeDefined()
    expect(
      Object.keys(contract.components.schemas.JobPostingCreateRequest.properties),
    ).not.toContain('status')
    expect(
      contract.components.schemas.JobRequirementKind.enum,
    ).toEqual(['required', 'preferred'])
  })

  it('permite leer y editar una vacante con PATCH y sin enviar estado', () => {
    const detailPath = contract.paths['/recruiter/job-postings/{id}'] as {
      get?: { security?: unknown; parameters?: unknown }
      patch?: { security?: unknown; parameters?: unknown; requestBody?: unknown }
      put?: unknown
      delete?: unknown
    }

    expect(detailPath.get).toBeDefined()
    expect(detailPath.get?.security).toBeDefined()
    expect(detailPath.get?.parameters).toBeDefined()
    expect(detailPath.patch).toBeDefined()
    expect(detailPath.patch?.security).toBeDefined()
    expect(detailPath.patch?.parameters).toBeDefined()
    expect(detailPath.patch?.requestBody).toBeDefined()
    expect(detailPath.put).toBeUndefined()
    expect(detailPath.delete).toBeUndefined()
    const updateSchema = contract.components.schemas.JobPostingUpdateRequest as {
      required?: unknown
      properties: Record<string, unknown>
    }
    expect(contract.components.schemas.JobPostingUpdateRequest).toBeDefined()
    expect(Object.keys(updateSchema.properties)).not.toContain('status')
    expect(updateSchema.required).toBeUndefined()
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
