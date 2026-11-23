import { describe, expect, expectTypeOf, it } from 'vitest'
import contract from '../../../openapi/applications.mock.json'
import type { Stage } from '../../features/recruiter-applications/stageTransitions'
import type { components } from './applications.mock.gen'

/**
 * Contrato SIMULADO de 002 (D-FE-33, T-FE-20.01). Sale de
 * `specs/002-postulaciones/backend/plan.md` §6 y se sustituye por el
 * `/openapi.json` real en la fase 27. Estos tests fijan lo que el frontend
 * da por hecho, para que la reconciliación detecte cualquier diferencia.
 */

type Operation = {
  security?: unknown
  requestBody?: unknown
  parameters?: { name: string; in: string; required?: boolean }[]
  responses: Record<string, unknown>
}
type PathItem = Partial<Record<'get' | 'post' | 'patch' | 'delete', Operation>>
type Schema = { properties?: Record<string, unknown>; required?: string[]; enum?: string[] }
type Schemas = components['schemas']

const paths = contract.paths as unknown as Record<string, PathItem>
const schemas = contract.components.schemas as unknown as Record<string, Schema>

function properties(name: string): string[] {
  return Object.keys(schemas[name]?.properties ?? {}).sort()
}

describe('contrato simulado de 002 (T-FE-20.01, D-FE-33)', () => {
  it('se declara como mock y no como el contrato del backend', () => {
    expect(contract.info.title).toContain('MOCK')
    expect(contract.info.version).toContain('mock')
  })

  it('expone las operaciones de plan backend §6 y las de 003', () => {
    const operations = Object.entries(paths).flatMap(([path, item]) =>
      Object.keys(item).map((method) => `${method.toUpperCase()} ${path}`),
    )

    expect(operations.sort()).toEqual(
      [
        'POST /v1/job-openings/{job_opening_id}/applications',
        'GET /v1/applications/tracking',
        'POST /v1/applications/tracking/ownership-verification',
        'GET /v1/recruiter/job-openings/{job_opening_id}/applications',
        'GET /v1/recruiter/applications/{application_id}',
        'POST /v1/recruiter/applications/{application_id}/stage',
        'POST /v1/recruiter/applications/{application_id}/reject',
        'POST /v1/recruiter/applications/{application_id}/analysis',
      ].sort(),
    )
  })

  it('las rutas del reclutador exigen Bearer; postularse y el seguimiento no', () => {
    for (const [path, item] of Object.entries(paths)) {
      for (const operation of Object.values(item)) {
        const secured = Array.isArray(operation.security) && operation.security.length > 0
        expect(secured, path).toBe(path.startsWith('/v1/recruiter/'))
      }
    }
  })

  it('el seguimiento lleva el token en X-Tracking-Token, nunca en la ruta ni en la query', () => {
    const tracking = paths['/v1/applications/tracking']?.get
    expect(tracking?.parameters).toEqual([
      expect.objectContaining({ name: 'X-Tracking-Token', in: 'header' }),
    ])
    expect(tracking?.responses['404']).toBeDefined()
  })

  it('postularse devuelve 201 ApplicationCreated y declara 404, 409, 422 y 503', () => {
    const create = paths['/v1/job-openings/{job_opening_id}/applications']?.post
    expect(Object.keys(create?.responses ?? {}).sort()).toEqual(['201', '404', '409', '422', '503'])
    expect(properties('ApplicationCreated')).toEqual([
      'application_id',
      'job_opening',
      'ownership_challenge_code',
      'tracking_token',
    ])
  })

  it('ApplicationCreate tiene los campos del formulario y nada más', () => {
    expect(properties('ApplicationCreate')).toEqual([
      'candidate_email',
      'candidate_name',
      'declared_skill_ids',
      'github_username',
      'gitlab_username',
      'preferred_language',
      'repo_analysis_consent',
    ])
  })

  it('el seguimiento no expone nombre, email, usuarios, idioma ni motivos (H-16)', () => {
    expect(properties('ApplicationTracking')).toEqual([
      'analysis_error',
      'analysis_status',
      'applied_at',
      'declared_skills',
      'job_opening',
      'ownership_challenge_code',
      'stage',
      'verified_profile',
    ])
    expect(properties('DeclaredSkill')).toEqual(['name', 'slug'])
  })

  it('el perfil del candidato no incluye usuarios, fechas ni evidencia (H-16)', () => {
    expect(properties('VerifiedProfileCandidate')).toEqual([
      'accounts',
      'declared_only_skills',
      'detected_skills',
    ])
    expect(properties('VerifiedProfileAccountCandidate')).toEqual([
      'ownership_status',
      'provider',
    ])
    expect(properties('DetectedSkillCandidate')).not.toContain('evidence')
    expect(properties('VerifiedProfileAccountRecruiter')).toContain('username')
  })

  it('la verificación de propiedad es pública y lleva el token en la cabecera', () => {
    const verify = paths['/v1/applications/tracking/ownership-verification']?.post
    expect(verify?.security).toBeUndefined()
    expect(verify?.parameters).toEqual([
      expect.objectContaining({ name: 'X-Tracking-Token', in: 'header' }),
    ])
    expect(Object.keys(verify?.responses ?? {}).sort()).toEqual(['200', '404', '409', '429', '503'])
    expect(JSON.stringify(schemas['OwnershipVerificationResponse'])).toContain('ownership_check')
  })

  it('el relanzamiento exige Bearer y solo acepta failed (202/401/404/409/503)', () => {
    const relaunch = paths['/v1/recruiter/applications/{application_id}/analysis']?.post
    expect(relaunch?.security).toEqual([{ HTTPBearer: [] }])
    expect(Object.keys(relaunch?.responses ?? {}).sort()).toEqual([
      '202',
      '401',
      '404',
      '409',
      '503',
    ])
  })

  it('los enums de 003 coinciden con la spec', () => {
    expect(schemas.AnalysisStatus?.enum).toEqual([
      'pending',
      'running',
      'completed',
      'failed',
      'not_applicable',
    ])
    expect(schemas.AnalysisError?.enum).toEqual([
      'no_public_repos',
      'rate_limited',
      'network_error',
      'unexpected_error',
    ])
    expect(schemas.OwnershipStatus?.enum).toEqual(['verified', 'not_verified'])
    expect(schemas.OwnershipCheckResult?.enum).toEqual([
      'verified',
      'code_not_found',
      'user_not_found',
      'unavailable',
    ])
    expect(schemas.EvidenceLevel?.enum).toEqual(['strong', 'weak'])
  })

  it('el listado no lleva el email; el detalle sí', () => {
    expect(properties('ApplicationSummary')).not.toContain('candidate_email')
    expect(properties('ApplicationDetail')).toEqual(
      expect.arrayContaining([
        'candidate_email',
        'rejection_reasons',
        'rejection_internal_note',
        'updated_at',
      ]),
    )
    expect(properties('Page_ApplicationSummary_')).toEqual(['items', 'page', 'page_size', 'total'])
  })

  it('los enums coinciden con los de la spec', () => {
    expect(schemas.ApplicationStage?.enum).toEqual([
      'received',
      'in_review',
      'interview',
      'offer',
      'rejected',
    ])
    expect(schemas.CandidateVisibleStage?.enum).toEqual(['received', 'in_review', 'rejected'])
    expect(schemas.RejectionReason?.enum).toEqual([
      'missing_required_skills',
      'seniority_mismatch',
      'position_filled',
      'other',
    ])
    expect(schemas.PreferredLanguage?.enum).toEqual(['es', 'en'])
  })

  it('el tipo Stage del panel es el enum ApplicationStage del contrato', () => {
    expectTypeOf<Stage>().toEqualTypeOf<Schemas['ApplicationStage']>()
    expectTypeOf<Schemas['StageChangeRequest']['stage']>().toEqualTypeOf<
      'in_review' | 'interview' | 'offer'
    >()
  })
})
