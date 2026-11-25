import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { cwd } from 'node:process'
import { describe, expect, it } from 'vitest'
import contract from '../../../openapi/openapi.json'

type Operation = {
  security?: unknown
  requestBody?: unknown
  parameters?: { name: string; in: string; schema?: Record<string, unknown> }[]
  responses: Record<string, unknown>
}
type PathItem = Partial<Record<'get' | 'post' | 'put' | 'patch' | 'delete', Operation>>
type Schema = { properties?: Record<string, unknown>; required?: string[]; enum?: string[] }

const paths = contract.paths as unknown as Record<string, PathItem>
const schemas = contract.components.schemas as unknown as Record<string, Schema>

function properties(name: string): string[] {
  return Object.keys(schemas[name]?.properties ?? {}).sort()
}

describe('contrato real de /openapi.json (T-FE-13.01)', () => {
  it('expone las rutas del backend con el prefijo /v1', () => {
    expect(Object.keys(paths).filter((path) => path.startsWith('/v1')).sort()).toEqual([
      '/v1/applications/tracking',
      '/v1/applications/tracking/ownership-verification',
      '/v1/auth/login',
      '/v1/auth/logout',
      '/v1/auth/session',
      '/v1/job-openings',
      '/v1/job-openings/{job_opening_id}',
      '/v1/job-openings/{job_opening_id}/applications',
      '/v1/recruiter/applications/{application_id}',
      '/v1/recruiter/applications/{application_id}/analysis',
      '/v1/recruiter/applications/{application_id}/feedback',
      '/v1/recruiter/applications/{application_id}/feedback/generate',
      '/v1/recruiter/applications/{application_id}/feedback/publish',
      '/v1/recruiter/applications/{application_id}/reject',
      '/v1/recruiter/applications/{application_id}/stage',
      '/v1/recruiter/job-openings',
      '/v1/recruiter/job-openings/{job_opening_id}',
      '/v1/recruiter/job-openings/{job_opening_id}/applications',
      '/v1/recruiter/job-openings/{job_opening_id}/close',
      '/v1/recruiter/job-openings/{job_opening_id}/publish',
      '/v1/skills',
    ])
  })

  it('ya no contiene ninguna ruta ni esquema del mock', () => {
    const text = JSON.stringify(contract)
    expect(text).not.toContain('job-postings')
    expect(text).not.toContain('JobPosting')
    expect(text).not.toContain('fieldErrors')
  })

  it('el login devuelve token, expires_at y el reclutador sin contraseña', () => {
    expect(properties('SessionOut')).toEqual(['expires_at', 'recruiter', 'token'])
    expect(properties('SessionInfo')).toEqual(['expires_at', 'recruiter'])
    expect(properties('RecruiterOut')).toEqual(['email', 'full_name', 'id'])
    expect(properties('LoginRequest')).toEqual(['email', 'password'])
  })

  it('los errores llevan code, message y fields', () => {
    expect(properties('ErrorResponse')).toEqual(['code', 'fields', 'message'])
  })

  it('el catálogo es de solo lectura y no expone alias ni recursos', () => {
    expect(Object.keys(paths['/v1/skills'] ?? {})).toEqual(['get'])
    expect(properties('SkillOut')).toEqual(['category', 'id', 'name', 'slug'])
    expect(schemas.SkillCategory?.enum).toEqual(['language', 'framework', 'database', 'tool', 'cloud'])
  })

  it('las vacantes usan seniority_level, work_mode y requirement_type', () => {
    expect(properties('JobOpeningCreate')).toEqual([
      'description',
      'location',
      'requirements',
      'seniority_level',
      'title',
      'work_mode',
    ])
    expect(properties('RequirementIn')).toEqual(['requirement_type', 'skill_id'])
    expect(schemas.RequirementType?.enum).toEqual(['required', 'preferred'])
    expect(schemas.SeniorityLevel?.enum).toEqual(['junior', 'semi_senior', 'senior'])
    expect(schemas.JobOpeningStatus?.enum).toEqual(['draft', 'published', 'closed'])
    expect(schemas.JobOpeningUpdate?.required).toBeUndefined()
    expect(properties('JobOpeningUpdate')).not.toContain('status')
    expect(properties('JobOpeningDetail')).toEqual(
      expect.arrayContaining(['required_skills', 'preferred_skills', 'created_at', 'closed_at']),
    )
    expect(properties('Page_JobOpeningSummary_')).toEqual(['items', 'page', 'page_size', 'total'])
  })

  it('las rutas del reclutador exigen Bearer; las públicas no', () => {
    expect(contract.components.securitySchemes.HTTPBearer).toMatchObject({
      type: 'http',
      scheme: 'bearer',
    })

    for (const [path, item] of Object.entries(paths)) {
      for (const operation of Object.values(item)) {
        const secured = Array.isArray(operation.security) && operation.security.length > 0
        const needsSession =
          path.startsWith('/v1/recruiter/') || path === '/v1/auth/session' || path === '/v1/auth/logout'
        expect(secured, path).toBe(needsSession)
      }
    }
  })

  it('el listado público filtra por seniority_level y por slug de habilidad', () => {
    const parameters = Object.fromEntries(
      (paths['/v1/job-openings']?.get?.parameters ?? []).map((parameter) => [parameter.name, parameter]),
    )

    expect(Object.keys(parameters).sort()).toEqual(['page', 'page_size', 'seniority_level', 'skill'])
    expect(parameters.page?.schema).toMatchObject({ minimum: 1, maximum: 100000, default: 1 })
    expect(parameters.page_size?.schema).toMatchObject({ minimum: 1, maximum: 50, default: 20 })
  })

  it('el listado del panel está paginado y admite filtrar por estado', () => {
    const parameters = (paths['/v1/recruiter/job-openings']?.get?.parameters ?? []).map(
      (parameter) => parameter.name,
    )
    expect(parameters.sort()).toEqual(['page', 'page_size', 'status'])
  })

  it('publicar, cerrar y eliminar no llevan cuerpo y declaran 409', () => {
    const detail = paths['/v1/recruiter/job-openings/{job_opening_id}'] ?? {}
    for (const operation of [
      detail.delete,
      paths['/v1/recruiter/job-openings/{job_opening_id}/publish']?.post,
      paths['/v1/recruiter/job-openings/{job_opening_id}/close']?.post,
    ]) {
      expect(operation).toBeDefined()
      expect(operation?.requestBody).toBeUndefined()
      expect(operation?.responses['409']).toBeDefined()
    }
    expect(detail.delete?.responses['204']).toBeDefined()
    expect(detail.put).toBeUndefined()
  })

  it('no define registro ni refresh', () => {
    const all = Object.keys(paths).join(' ')
    expect(all).not.toContain('register')
    expect(all).not.toContain('refresh')
  })

  it('T-FE-27.01 types.gen.ts tiene los esquemas de 002 generados del contrato real', () => {
    const generated = readFileSync(resolve(cwd(), 'src/lib/api/types.gen.ts'), 'utf8')
    for (const name of [
      'ApplicationCreate',
      'ApplicationCreated',
      'ApplicationTracking',
      'ApplicationSummary',
      'ApplicationDetail',
      'Page_ApplicationSummary_',
      'StageChangeRequest',
      'RejectRequest',
      'TrackedJobOpening',
      'JobOpeningRef',
      'DeclaredSkill',
      'ApplicationStage',
      'CandidateVisibleStage',
      'RejectionReason',
      'PreferredLanguage',
    ]) {
      expect(schemas[name], name).toBeDefined()
      expect(generated, name).toContain(`        ${name}: `)
    }
  })
})
