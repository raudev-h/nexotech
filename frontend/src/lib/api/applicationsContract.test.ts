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

  it('expone las ocho operaciones de plan backend §6 y spec 003', () => {
    const operations = Object.entries(paths).flatMap(([path, item]) =>
      Object.keys(item).map((method) => `${method.toUpperCase()} ${path}`),
    )

    expect(operations.sort()).toEqual(
      [
        'POST /v1/job-openings/{job_opening_id}/applications',
        'GET /v1/applications/tracking',
        // Spec 003: verificar la propiedad de la cuenta con el código de la bio.
        'POST /v1/applications/tracking/ownership-verification',
        'GET /v1/recruiter/job-openings/{job_opening_id}/applications',
        'GET /v1/recruiter/applications/{application_id}',
        'POST /v1/recruiter/applications/{application_id}/stage',
        'POST /v1/recruiter/applications/{application_id}/reject',
        // Spec 003: relanzar el análisis de un perfil fallido.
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
    // Spec 003 §11.3: el 201 añade el código de verificación (null sin cuenta).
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
    // Spec 003 §11.3: el seguimiento añade el estado del análisis, el código y el
    // perfil verificado del candidato (§11.2).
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
    // Spec 003 §11.2 (D4): el perfil del candidato no tiene usuario, fecha de
    // verificación ni enlaces de evidencia.
    expect(properties('CandidateVerifiedProfile')).toEqual([
      'account',
      'declared_only_skills',
      'detected_skills',
    ])
    expect(properties('ProfileSkill')).toEqual(['category', 'name', 'slug'])
    expect(properties('CandidateAccount')).toEqual(['ownership_status'])
    expect(properties('CandidateDetectedSkill')).toEqual([
      'evidence_level',
      'last_activity_at',
      'repository_count',
      'skill',
      'verified_evidence_level',
    ])
  })

  it('el perfil del recruiter lleva usuario, fecha de verificación y enlaces (spec 003 §11.1)', () => {
    expect(properties('RecruiterVerifiedProfile')).toEqual([
      'account',
      'declared_only_skills',
      'detected_skills',
    ])
    expect(properties('RecruiterAccount')).toEqual([
      'ownership_status',
      'ownership_verified_at',
      'username',
    ])
    expect(properties('RecruiterDetectedSkill')).toEqual([
      'evidence',
      'evidence_level',
      'last_activity_at',
      'repository_count',
      'skill',
      'verified_evidence_level',
    ])
    expect(properties('EvidenceItem')).toEqual([
      'evidence_url',
      'file_path',
      'repository_full_name',
      'repository_url',
    ])
  })

  it('el listado no lleva el email; el detalle sí', () => {
    expect(properties('ApplicationSummary')).toEqual([
      'analysis_status',
      'candidate_name',
      'covers_all_required_skills',
      'created_at',
      'fit_score',
      'github_username',
      'id',
      'stage',
    ])
    expect(properties('ApplicationDetail')).toEqual(
      expect.arrayContaining([
        'analysis_status',
        'analysis_error',
        'analysis_finished_at',
        'verified_profile',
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
