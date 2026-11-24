import { describe, expect, it } from 'vitest'
import contract from '../../../openapi/applications.mock.json'
import real from '../../../openapi/openapi.json'

/**
 * Contrato SIMULADO de la 003 (perfil verificado). El `/openapi.json` real aún
 * no publica sus campos ni sus dos rutas, así que `applications.mock.json` es
 * el contrato real de la 002 más las extensiones de la 003. Estos tests fijan
 * lo que el frontend da por hecho y que el mock no se aleja del real en lo que
 * comparten. Se retiran en la Fase 6 de
 * `specs/003-perfil-verificado/frontend/tasks.md`, junto con el mock.
 */

type Operation = {
  security?: unknown
  parameters?: { name: string; in: string; required?: boolean }[]
  responses: Record<string, unknown>
}
type PathItem = Partial<Record<'get' | 'post' | 'patch' | 'delete', Operation>>
type Schema = { properties?: Record<string, unknown>; required?: string[]; enum?: string[] }

const paths = contract.paths as unknown as Record<string, PathItem>
const schemas = contract.components.schemas as unknown as Record<string, Schema>
const realSchemas = real.components.schemas as unknown as Record<string, Schema>
const realPaths = real.paths as unknown as Record<string, PathItem>

function properties(name: string): string[] {
  return Object.keys(schemas[name]?.properties ?? {}).sort()
}

describe('contrato simulado de 003 (perfil verificado)', () => {
  it('expone las operaciones de 002 y las dos de 003', () => {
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

  it('cada esquema que comparte con el real conserva todos sus campos', () => {
    for (const [name, schema] of Object.entries(realSchemas)) {
      if (!schemas[name]) continue
      const mine = Object.keys(schemas[name]?.properties ?? {})
      for (const field of Object.keys(schema.properties ?? {})) {
        expect(mine, `${name}.${field}`).toContain(field)
      }
    }
  })

  it('sin GitLab en los campos de la 002 (spec 002 v0.5)', () => {
    for (const name of ['ApplicationCreate', 'ApplicationSummary', 'ApplicationDetail']) {
      expect(properties(name), name).not.toContain('gitlab_username')
    }
    expect(schemas['ApplicationJobOpening']).toBeUndefined()
  })

  it('las rutas de 003 aún no están en el contrato real', () => {
    // Cuando falle, el backend ya publicó la 003: toca la Fase 6.
    expect(realPaths['/v1/applications/tracking/ownership-verification']).toBeUndefined()
    expect(realPaths['/v1/recruiter/applications/{application_id}/analysis']).toBeUndefined()
  })

  it('postularse devuelve también el código de verificación', () => {
    expect(properties('ApplicationCreated')).toEqual([
      'application_id',
      'job_opening',
      'ownership_challenge_code',
      'tracking_token',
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
    expect(properties('VerifiedProfileAccountCandidate')).toEqual(['ownership_status', 'provider'])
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
    expect(Object.keys(relaunch?.responses ?? {}).sort()).toEqual(['202', '401', '404', '409', '503'])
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
