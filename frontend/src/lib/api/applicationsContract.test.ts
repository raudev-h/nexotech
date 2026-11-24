import { describe, expect, expectTypeOf, it } from 'vitest'
import contract from '../../../openapi/openapi.json'
import type { Stage } from '../../features/recruiter-applications/stageTransitions'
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
    expect(Object.keys(tracking?.responses ?? {}).sort()).toEqual(['200', '404', '422', '503'])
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

describe('contrato simulado ampliado con F3 (T-FE-81, spec 004 §8)', () => {
  function queryParameter(name: string) {
    const list = paths['/v1/recruiter/job-openings/{job_opening_id}/applications']?.get
    return list?.parameters?.find((parameter) => parameter.name === name)
  }

  it('los enums de F3 coinciden con la spec', () => {
    expect(schemas.ApplicationSort?.enum).toEqual(['newest', 'best_fit'])
    expect(schemas.MatchExplanation?.enum).toEqual(['met', 'partial', 'declared', 'no_evidence'])
    expect(schemas.RequirementType?.enum).toEqual(['required', 'preferred'])
  })

  it('el listado acepta sort y only_covering_required_skills en la query, opcionales', () => {
    expect(queryParameter('sort')).toEqual(
      expect.objectContaining({ in: 'query', required: false }),
    )
    expect(queryParameter('only_covering_required_skills')).toEqual(
      expect.objectContaining({ in: 'query', required: false }),
    )
  })

  it('el resumen añade fit_score y covers_all_required_skills, obligatorios y nulables', () => {
    expect(properties('ApplicationSummary')).toEqual(
      expect.arrayContaining(['fit_score', 'covers_all_required_skills']),
    )
    expect(schemas.ApplicationSummary?.required).toEqual(
      expect.arrayContaining(['fit_score', 'covers_all_required_skills']),
    )
    expectTypeOf<Schemas['ApplicationSummary']['fit_score']>().toEqualTypeOf<number | null>()
    expectTypeOf<Schemas['ApplicationSummary']['covers_all_required_skills']>().toEqualTypeOf<
      boolean | null
    >()
  })

  it('el detalle (y por tanto /stage, /reject y /analysis) añade fit nulable', () => {
    expect(properties('ApplicationDetail')).toContain('fit')
    expect(schemas.ApplicationDetail?.required).toContain('fit')
    expectTypeOf<Schemas['ApplicationDetail']['fit']>().toEqualTypeOf<
      Schemas['ApplicationFit'] | null
    >()
  })

  it('fit y cada requisito tienen los campos de la spec §8.2', () => {
    expect(properties('ApplicationFit')).toEqual([
      'computed_at',
      'covers_all_required_skills',
      'preferred',
      'required',
      'requirements',
      'score',
    ])
    expect(properties('FitCoverageCount')).toEqual(['covered', 'total'])
    expect(properties('FitRequirement')).toEqual([
      'evidence',
      'evidence_count',
      'last_activity_at',
      'repository_count',
      'requirement_type',
      'skill',
      'status',
      'unverified_evidence_count',
    ])
    expect(schemas.FitRequirement?.required?.sort()).toEqual(properties('FitRequirement'))
  })

  it('el seguimiento no tiene nada de F3 (RF-B-08)', () => {
    const tracking = JSON.stringify(schemas.ApplicationTracking)
    expect(tracking).not.toContain('fit')
    expect(tracking).not.toContain('covers_all_required_skills')
  })
})
