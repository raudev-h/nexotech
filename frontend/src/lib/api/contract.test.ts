import { describe, expect, it } from 'vitest'
import contract from '../../../openapi/openapi.mock.json'

describe('contrato mock de las fases 0 a 11', () => {
  it('expone autenticación, el catálogo y las rutas del panel', () => {
    expect(Object.keys(contract.paths).sort()).toEqual([
      '/auth/login',
      '/auth/logout',
      '/auth/session',
      '/public/job-postings',
      '/public/job-postings/{id}',
      '/recruiter/job-postings',
      '/recruiter/job-postings/{id}',
      '/recruiter/job-postings/{id}/close',
      '/recruiter/job-postings/{id}/publish',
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
    const updateSchema = contract.components.schemas.JobPostingUpdateRequest as {
      required?: unknown
      properties: Record<string, unknown>
    }
    expect(contract.components.schemas.JobPostingUpdateRequest).toBeDefined()
    expect(Object.keys(updateSchema.properties)).not.toContain('status')
    expect(updateSchema.required).toBeUndefined()
  })

  it('expone publicar, cerrar y eliminar con sesión y sin cuerpo (T-FE-09)', () => {
    const paths = contract.paths as Record<
      string,
      Record<string, { security?: unknown; requestBody?: unknown; responses?: Record<string, unknown> }>
    >
    const detailPath = paths['/recruiter/job-postings/{id}'] ?? {}
    const publishPath = paths['/recruiter/job-postings/{id}/publish'] ?? {}
    const closePath = paths['/recruiter/job-postings/{id}/close'] ?? {}

    for (const operation of [detailPath.delete, publishPath.post, closePath.post]) {
      expect(operation).toBeDefined()
      expect(operation?.security).toBeDefined()
      expect(operation?.requestBody).toBeUndefined()
      expect(operation?.responses?.['409']).toBeDefined()
    }
    expect(detailPath.delete?.responses?.['204']).toBeDefined()
    expect(publishPath.post?.responses?.['200']).toBeDefined()
    expect(closePath.post?.responses?.['200']).toBeDefined()
    expect(Object.keys(publishPath)).toEqual(['post'])
    expect(Object.keys(closePath)).toEqual(['post'])
  })

  it('expone el listado público paginado sin sesión y con filtros (T-FE-10.01)', () => {
    const publicPath = contract.paths['/public/job-postings'] as {
      get?: {
        security?: unknown
        parameters?: { name: string; in: string; schema: Record<string, unknown> }[]
        responses: Record<string, unknown>
      }
      post?: unknown
    }
    const parameters = Object.fromEntries(
      (publicPath.get?.parameters ?? []).map((parameter) => [parameter.name, parameter]),
    )

    expect(publicPath.get).toBeDefined()
    expect(publicPath.post).toBeUndefined()
    expect(publicPath.get?.security).toEqual([])
    expect(Object.keys(parameters).sort()).toEqual(['level', 'page', 'page_size', 'skill_id'])
    expect(parameters.page?.schema).toMatchObject({ minimum: 1, maximum: 100000, default: 1 })
    expect(parameters.page_size?.schema).toMatchObject({ minimum: 1, maximum: 50, default: 20 })
    expect(publicPath.get?.responses['200']).toBeDefined()
    expect(publicPath.get?.responses['422']).toBeDefined()
    expect(publicPath.get?.responses['503']).toBeDefined()
    expect(
      Object.keys(contract.components.schemas.PublicJobPostingPage.properties).sort(),
    ).toEqual(['items', 'page', 'pageSize', 'total'])
  })

  it('expone el detalle público sin sesión, con 404 para borrador o inexistente (T-FE-11.01)', () => {
    const detailPath = contract.paths['/public/job-postings/{id}'] as {
      get?: {
        security?: unknown
        parameters?: { name: string; in: string }[]
        responses: Record<string, unknown>
      }
      post?: unknown
      patch?: unknown
      delete?: unknown
    }

    expect(detailPath.get).toBeDefined()
    expect(detailPath.get?.security).toEqual([])
    expect(detailPath.get?.parameters?.map((parameter) => parameter.name)).toEqual(['id'])
    expect(Object.keys(detailPath.get?.responses ?? {}).sort()).toEqual(['200', '404', '503'])
    expect(detailPath.post).toBeUndefined()
    expect(detailPath.patch).toBeUndefined()
    expect(detailPath.delete).toBeUndefined()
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
