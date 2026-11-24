import { describe, expect, expectTypeOf, it } from 'vitest'
import contract from '../../../openapi/openapi.json'
import type { Stage } from '../../features/recruiter-applications/stageTransitions'
import type { ApiSchemas, PendingSchemas } from './pendingContract'
import type { components } from './types.gen'

/**
 * Contrato REAL de 002 (`openapi/openapi.json`, T-FE-27.02). Hasta la fase 27
 * estos tests leían el mock de D-FE-33; ahora fijan lo que el frontend da por
 * hecho sobre el `/openapi.json` del backend, solo en las rutas de 002.
 */

type Operation = {
  security?: unknown
  requestBody?: unknown
  parameters?: { name: string; in: string; required?: boolean; schema?: Record<string, unknown> }[]
  responses: Record<string, unknown>
}
type PathItem = Partial<Record<'get' | 'post' | 'patch' | 'delete', Operation>>
type Schema = { properties?: Record<string, unknown>; required?: string[]; enum?: string[] }
type Schemas = components['schemas']
type Pending = PendingSchemas
type Api = ApiSchemas

const APPLICATION_PATH = /applications/
const paths = Object.fromEntries(
  Object.entries(contract.paths as unknown as Record<string, PathItem>).filter(([path]) =>
    APPLICATION_PATH.test(path),
  ),
)
const schemas = contract.components.schemas as unknown as Record<string, Schema>

function properties(name: string): string[] {
  return Object.keys(schemas[name]?.properties ?? {}).sort()
}

describe('contrato real de 002 (T-FE-20.01, T-FE-27.02)', () => {
  it('es el contrato del backend y no el mock', () => {
    expect(contract.info.title).not.toContain('MOCK')
    expect(contract.info.version).not.toContain('mock')
  })

  it('expone las operaciones de plan backend §6 (las de 003 aún no)', () => {
    const operations = Object.entries(paths).flatMap(([path, item]) =>
      Object.keys(item).map((method) => `${method.toUpperCase()} ${path}`),
    )

    expect(operations.sort()).toEqual(
      [
        'POST /v1/job-openings/{job_opening_id}/applications',
        'GET /v1/applications/tracking',
        'GET /v1/recruiter/job-openings/{job_opening_id}/applications',
        'GET /v1/recruiter/applications/{application_id}',
        'POST /v1/recruiter/applications/{application_id}/stage',
        'POST /v1/recruiter/applications/{application_id}/reject',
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
    expect(Object.keys(tracking?.responses ?? {}).sort()).toEqual(['200', '404', '422', '503'])
  })

  it('postularse devuelve 201 ApplicationCreated y declara 404, 409, 422 y 503', () => {
    const create = paths['/v1/job-openings/{job_opening_id}/applications']?.post
    expect(Object.keys(create?.responses ?? {}).sort()).toEqual(['201', '404', '409', '422', '503'])
    expect(properties('ApplicationCreated')).toEqual([
      'application_id',
      'job_opening',
      'tracking_token',
    ])
    // ownership_challenge_code llega con 003 (pendingContract.ts, spec 003 §11.3)
  })

  it('ApplicationCreate tiene los campos del formulario y nada más', () => {
    expect(properties('ApplicationCreate')).toEqual([
      'candidate_email',
      'candidate_name',
      'declared_skill_ids',
      'github_username',
      'preferred_language',
      'repo_analysis_consent',
    ])
  })

  it('T-FE-27.02 GitLab no existe en ninguna parte del contrato (spec v0.5)', () => {
    expect(JSON.stringify(contract).toLowerCase()).not.toContain('gitlab')
  })

  it('T-FE-27.02 la vacante del seguimiento y del detalle es TrackedJobOpening', () => {
    expect(schemas.ApplicationJobOpening).toBeUndefined()
    expect(properties('TrackedJobOpening')).toEqual(['id', 'status', 'title'])
    expect(properties('JobOpeningRef')).toEqual(['id', 'title'])
  })

  it('T-FE-27.02 los ids de la ruta son texto libre: uno mal formado da 404, no 422', () => {
    for (const [path, item] of Object.entries(paths)) {
      for (const operation of Object.values(item)) {
        for (const parameter of operation.parameters ?? []) {
          if (parameter.in === 'path') expect(parameter.schema, path).toMatchObject({ type: 'string' })
          if (parameter.in === 'path') expect(parameter.schema, path).not.toHaveProperty('format')
        }
      }
    }
  })

  it('el seguimiento no expone nombre, email, usuarios, idioma ni motivos (H-16)', () => {
    expect(properties('ApplicationTracking')).toEqual([
      'applied_at',
      'declared_skills',
      'job_opening',
      'stage',
    ])
    expect(properties('DeclaredSkill')).toEqual(['name', 'slug'])
  })

  it('el listado no lleva el email; el detalle sí', () => {
    expect(properties('ApplicationSummary')).toEqual([
      'candidate_name',
      'created_at',
      'github_username',
      'id',
      'stage',
    ])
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

/**
 * 003 y 004 aún no están en el `/openapi.json` del backend: sus esquemas viven
 * escritos a mano en `pendingContract.ts` (spec 003 §11 v0.4, spec 004 §8).
 */
describe('esquemas pendientes del backend (pendingContract.ts)', () => {
  it('ninguno está ya en el contrato real: si aparece, se quita de pendingContract', () => {
    const pendingOnly: (keyof PendingSchemas)[] = [
      'AnalysisStatus',
      'AnalysisError',
      'OwnershipStatus',
      'OwnershipCheckResult',
      'EvidenceLevel',
      'VerifiedProfileSkillRef',
      'SkillEvidence',
      'DetectedSkillCandidate',
      'DetectedSkillRecruiter',
      'VerifiedProfileAccountCandidate',
      'VerifiedProfileAccountRecruiter',
      'VerifiedProfileCandidate',
      'VerifiedProfileRecruiter',
      'OwnershipCheck',
      'OwnershipVerificationResponse',
      'ApplicationSort',
      'MatchExplanation',
      'FitCoverageCount',
      'FitRequirement',
      'ApplicationFit',
    ]
    expect(pendingOnly.filter((name) => name in schemas)).toEqual([])
    expect(properties('ApplicationTracking')).not.toContain('verified_profile')
    expect(properties('ApplicationDetail')).not.toContain('fit')
  })

  it('el perfil del candidato no incluye usuarios, fechas ni evidencia (H-16, §11.2)', () => {
    expectTypeOf<Pending['VerifiedProfileCandidate']['account']>().toEqualTypeOf<{
      ownership_status: Pending['OwnershipStatus']
    } | null>()
    expectTypeOf<Pending['DetectedSkillCandidate']>().not.toHaveProperty('evidence')
    expectTypeOf<Pending['VerifiedProfileAccountRecruiter']>().toHaveProperty('username')
  })

  it('v0.4: una sola cuenta, sin provider, y ownership_check es un objeto nulable', () => {
    expectTypeOf<Pending['VerifiedProfileRecruiter']>().toHaveProperty('account')
    expectTypeOf<Pending['VerifiedProfileRecruiter']>().not.toHaveProperty('accounts')
    expectTypeOf<Pending['SkillEvidence']>().not.toHaveProperty('provider')
    expectTypeOf<Pending['OwnershipVerificationResponse']['ownership_check']>().toEqualTypeOf<{
      result: Pending['OwnershipCheckResult']
    } | null>()
  })

  it('los enums de 003 coinciden con la spec', () => {
    expectTypeOf<Pending['AnalysisStatus']>().toEqualTypeOf<
      'pending' | 'running' | 'completed' | 'failed' | 'not_applicable'
    >()
    expectTypeOf<Pending['AnalysisError']>().toEqualTypeOf<
      'no_public_repos' | 'rate_limited' | 'network_error' | 'unexpected_error'
    >()
    expectTypeOf<Pending['OwnershipStatus']>().toEqualTypeOf<'verified' | 'not_verified'>()
    expectTypeOf<Pending['OwnershipCheckResult']>().toEqualTypeOf<
      'verified' | 'code_not_found' | 'user_not_found' | 'unavailable'
    >()
    expectTypeOf<Pending['EvidenceLevel']>().toEqualTypeOf<'strong' | 'weak'>()
  })

  it('los enums de F3 coinciden con la spec 004', () => {
    expectTypeOf<Pending['ApplicationSort']>().toEqualTypeOf<'newest' | 'best_fit'>()
    expectTypeOf<Pending['MatchExplanation']>().toEqualTypeOf<
      'met' | 'partial' | 'declared' | 'no_evidence'
    >()
    expect(schemas.RequirementType?.enum).toEqual(['required', 'preferred'])
  })

  // Opcionales mientras el backend responda con la forma de 002 (wire.ts los rellena).
  it('el resumen añade fit_score y covers_all_required_skills nulables', () => {
    expectTypeOf<Api['ApplicationSummary']['fit_score']>().toEqualTypeOf<
      number | null | undefined
    >()
    expectTypeOf<Api['ApplicationSummary']['covers_all_required_skills']>().toEqualTypeOf<
      boolean | null | undefined
    >()
  })

  it('el detalle añade fit nulable y el seguimiento no tiene nada de F3 (RF-B-08)', () => {
    expectTypeOf<Api['ApplicationDetail']['fit']>().toEqualTypeOf<
      Api['ApplicationFit'] | null | undefined
    >()
    expectTypeOf<Api['ApplicationTracking']>().not.toHaveProperty('fit')
    expectTypeOf<Api['ApplicationTracking']>().not.toHaveProperty('fit_score')
  })
})
