import { describe, expect, expectTypeOf, it } from 'vitest'
import realContract from '../../../openapi/openapi.json'
import contract from '../../../openapi/applications.mock.json'
import type { components } from './applications.mock.gen'

/**
 * Contrato SIMULADO de 003 y 004 (`openapi/applications.mock.json`). La parte
 * de 002 ya sale del `/openapi.json` real (`applicationsContract.test.ts`); el
 * mock solo añade, de forma aditiva, lo que el backend de 003 y 004 aún no
 * publica. Cuando lo publique, estos tests pasan a leer `openapi.json` y el
 * mock se borra. GitLab salió del MVP (spec 002 v0.5, spec 003 v0.4).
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

const paths = contract.paths as unknown as Record<string, PathItem>
const schemas = contract.components.schemas as unknown as Record<string, Schema>
const realSchemas = realContract.components.schemas as unknown as Record<string, Schema>

function properties(name: string): string[] {
  return Object.keys(schemas[name]?.properties ?? {}).sort()
}

describe('el mock es un superconjunto aditivo del contrato real de 002', () => {
  it('no tiene GitLab en ninguna parte (spec 002 v0.5, spec 003 v0.4)', () => {
    expect(JSON.stringify(contract).toLowerCase()).not.toContain('gitlab')
  })

  it('cada esquema que comparte con el contrato real conserva todos sus campos', () => {
    const shared = Object.keys(realSchemas).filter((name) => name in schemas)
    expect(shared).toEqual(expect.arrayContaining(['ApplicationSummary', 'TrackedJobOpening']))
    for (const name of shared) {
      const real = Object.keys(realSchemas[name]?.properties ?? {})
      expect(properties(name), name).toEqual(expect.arrayContaining(real))
      expect(schemas[name]?.enum, name).toEqual(realSchemas[name]?.enum)
    }
  })
})

describe('contrato simulado de 003 (perfil verificado)', () => {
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
})

describe('contrato simulado de 004 (T-FE-81, spec 004 §8)', () => {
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
