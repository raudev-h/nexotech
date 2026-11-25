import { describe, expect, expectTypeOf, it } from 'vitest'
import contract from '../../../openapi/openapi.json'
import type { Stage } from '../../features/recruiter-applications/stageTransitions'
import { API_ERROR_CODES } from './errors'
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
        // Spec 005: guardar, generar y publicar la retroalimentación.
        'PUT /v1/recruiter/applications/{application_id}/feedback',
        'POST /v1/recruiter/applications/{application_id}/feedback/generate',
        'POST /v1/recruiter/applications/{application_id}/feedback/publish',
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
      'feedback',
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
      'feedback_overdue',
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

/** 003 ya está en el `/openapi.json` del backend: `pendingContract.ts` solo le da alias. */
describe('alias de 003 en pendingContract.ts', () => {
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
})

/**
 * 004 · Contrato real del encaje (spec 004 §8, backend plan §6.3, T-FE-101).
 * Sustituye a los esquemas escritos a mano en `pendingContract.ts`.
 */
describe('contrato real de la 004 (T-FE-101)', () => {
  const listParameters = () =>
    paths['/v1/recruiter/job-openings/{job_opening_id}/applications']?.get?.parameters ?? []

  it('los esquemas de F3 están en el contrato real y no en pendingContract', () => {
    const f3 = ['ApplicationSort', 'MatchExplanation', 'FitCount', 'FitRequirement', 'FitDetail']
    expect(f3.filter((name) => !(name in schemas))).toEqual([])
    // Ni los nombres reales ni los provisionales de T-FE-70 quedan en pendingContract.
    expectTypeOf<
      Extract<
        keyof PendingSchemas,
        | 'ApplicationSort'
        | 'MatchExplanation'
        | 'FitCount'
        | 'FitCoverageCount'
        | 'FitRequirement'
        | 'FitDetail'
        | 'ApplicationFit'
      >
    >().toEqualTypeOf<never>()
  })

  it('los enums de F3 coinciden con la spec 004', () => {
    expect(schemas.ApplicationSort?.enum).toEqual(['newest', 'best_fit'])
    expect(schemas.MatchExplanation?.enum).toEqual(['met', 'partial', 'declared', 'no_evidence'])
    expect(schemas.RequirementType?.enum).toEqual(['required', 'preferred'])
  })

  it('FitDetail, FitCount y FitRequirement tienen los campos de §8.2', () => {
    expect(properties('FitDetail')).toEqual([
      'computed_at',
      'covers_all_required_skills',
      'preferred',
      'required',
      'requirements',
      'score',
    ])
    expect(properties('FitCount')).toEqual(['covered', 'total'])
    // Sin `unverified_evidence_count`: cuenta todo el código (spec Q-09).
    expect(properties('FitRequirement')).toEqual([
      'evidence',
      'evidence_count',
      'latest_activity_at',
      'repository_count',
      'requirement_type',
      'skill',
      'status',
    ])
  })

  it('el resumen lleva fit_score y covers_all_required_skills obligatorios y nulables', () => {
    expectTypeOf<Api['ApplicationSummary']['fit_score']>().toEqualTypeOf<number | null>()
    expectTypeOf<Api['ApplicationSummary']['covers_all_required_skills']>().toEqualTypeOf<
      boolean | null
    >()
    expect(schemas.ApplicationSummary?.required).toEqual(
      expect.arrayContaining(['fit_score', 'covers_all_required_skills']),
    )
  })

  it('el detalle lleva fit obligatorio y nulable, sin la puntuación en el nivel superior', () => {
    expectTypeOf<Api['ApplicationDetail']['fit']>().toEqualTypeOf<Schemas['FitDetail'] | null>()
    expect(schemas.ApplicationDetail?.required).toContain('fit')
    expect(properties('ApplicationDetail')).not.toContain('fit_score')
    expect(properties('ApplicationDetail')).not.toContain('covers_all_required_skills')
  })

  it('el seguimiento no tiene nada de F3 (RF-B-08)', () => {
    expect(properties('ApplicationTracking')).not.toContain('fit')
    expect(properties('ApplicationTracking')).not.toContain('fit_score')
    expectTypeOf<Api['ApplicationTracking']>().not.toHaveProperty('fit')
    expectTypeOf<Api['ApplicationTracking']>().not.toHaveProperty('fit_score')
  })

  it('el listado acepta sort y only_covering_required_skills opcionales', () => {
    const names = listParameters().map((parameter) => parameter.name)
    expect(names).toEqual(
      expect.arrayContaining(['stage', 'sort', 'only_covering_required_skills', 'page', 'page_size']),
    )
    const sort = listParameters().find((parameter) => parameter.name === 'sort')
    const covering = listParameters().find(
      (parameter) => parameter.name === 'only_covering_required_skills',
    )
    expect(sort?.required ?? false).toBe(false)
    // La API sigue en `newest` (spec Q-05); el panel envía siempre `best_fit` o `newest`.
    expect(sort?.schema).toMatchObject({ default: 'newest' })
    expect(covering?.required ?? false).toBe(false)
    expect(covering?.schema).toMatchObject({ enum: ['true', 'false'] })
  })
})

/** 005 · F6 en el contrato real (T-FE-139 a T-FE-141). */
describe('F6 en el contrato real (T-FE-139)', () => {
  const FEEDBACK_OPERATIONS = {
    save: {
      method: 'put',
      path: '/v1/recruiter/applications/{application_id}/feedback',
      body: 'FeedbackTextRequest',
      errors: [
        'feedback_already_published',
        'application_not_rejected',
        'validation_error',
        'html_not_allowed',
      ],
    },
    generate: {
      method: 'post',
      path: '/v1/recruiter/applications/{application_id}/feedback/generate',
      body: 'FeedbackGenerateRequest',
      errors: [
        'feedback_already_published',
        'feedback_has_edits',
        'application_not_rejected',
        'validation_error',
      ],
    },
    publish: {
      method: 'post',
      path: '/v1/recruiter/applications/{application_id}/feedback/publish',
      body: 'FeedbackTextRequest',
      errors: [
        'feedback_already_published',
        'application_not_rejected',
        'validation_error',
        'html_not_allowed',
      ],
    },
  } as const

  it('los esquemas de F6 vienen del contrato real y el detalle, el resumen y el seguimiento los llevan', () => {
    for (const name of [
      'FeedbackSource',
      'FeedbackFallbackReason',
      'RecruiterFeedback',
      'PublishedFeedback',
      'FeedbackTextRequest',
      'FeedbackGenerateRequest',
    ]) {
      expect(schemas, name).toHaveProperty(name)
    }
    expect(properties('ApplicationDetail')).toContain('feedback')
    expect(properties('ApplicationSummary')).toContain('feedback_overdue')
    expect(properties('ApplicationTracking')).toContain('feedback')
  })

  it('las tres rutas responden el detalle completo y declaran 401, 404, 409 y 422 (D-FE-58)', () => {
    for (const { method, path, body } of Object.values(FEEDBACK_OPERATIONS)) {
      const operation = (paths[path] as Record<string, Operation> | undefined)?.[method] as
        | (Operation & { requestBody?: { required?: boolean } })
        | undefined
      expect(operation, path).toBeDefined()
      expect(operation?.requestBody?.required, path).toBe(true)
      expect(JSON.stringify(operation?.requestBody), path).toContain(`#/components/schemas/${body}`)
      expect(JSON.stringify(operation?.responses['200']), path).toContain(
        '#/components/schemas/ApplicationDetail',
      )
      for (const status of ['401', '404', '409', '422']) {
        expect(operation?.responses[status], `${path} ${status}`).toBeDefined()
      }
    }
  })

  it('cada código de error de F6 es un código conocido por el cliente', () => {
    const codes = Object.values(FEEDBACK_OPERATIONS).flatMap(({ errors }) => errors)
    for (const code of codes) expect(API_ERROR_CODES as readonly string[]).toContain(code)
  })

  it('los enums de F6 coinciden con la spec 005', () => {
    expectTypeOf<Pending['FeedbackSource']>().toEqualTypeOf<'llm' | 'template'>()
    expectTypeOf<Pending['FeedbackFallbackReason']>().toEqualTypeOf<
      'no_llm_configured' | 'llm_error' | 'llm_timeout' | 'output_rejected'
    >()
  })

  it('el bloque feedback del detalle, en snake_case y sin la nota interna (RF-F6-02.8)', () => {
    expectTypeOf<Pending['RecruiterFeedback']>().toEqualTypeOf<{
      text: string | null
      source: Pending['FeedbackSource'] | null
      fallback_reason: Pending['FeedbackFallbackReason'] | null
      generated_without_analysis: boolean
      learning_path_shortened: boolean
      generated_at: string | null
      edited: boolean
      published_at: string | null
    }>()
    expectTypeOf<Pending['RecruiterFeedback']>().not.toHaveProperty('internal_note')
  })

  it('el seguimiento solo recibe texto y fecha (RF-F6-04.10)', () => {
    expectTypeOf<Pending['PublishedFeedback']>().toEqualTypeOf<{
      text: string
      published_at: string
    }>()
  })

  it('los cuerpos de las peticiones', () => {
    expectTypeOf<Pending['SaveFeedbackRequest']>().toEqualTypeOf<Schemas['FeedbackTextRequest']>()
    expectTypeOf<Pending['PublishFeedbackRequest']>().toEqualTypeOf<Schemas['FeedbackTextRequest']>()
    expectTypeOf<Pending['GenerateFeedbackRequest']>().toEqualTypeOf<
      Schemas['FeedbackGenerateRequest']
    >()
    expectTypeOf<Schemas['FeedbackTextRequest']>().toEqualTypeOf<{ text: string }>()
    expectTypeOf<Schemas['FeedbackGenerateRequest']>().toEqualTypeOf<{ discard_edits: boolean }>()
  })

  it('resumen, detalle y seguimiento traen sus campos de F6 obligatorios (T-BE-04.01, 04.02)', () => {
    expectTypeOf<Api['ApplicationSummary']['feedback_overdue']>().toEqualTypeOf<boolean>()
    expectTypeOf<Api['ApplicationDetail']['feedback_overdue']>().toEqualTypeOf<boolean>()
    expectTypeOf<Api['ApplicationDetail']['feedback']>().toEqualTypeOf<
      Pending['RecruiterFeedback'] | null
    >()
    expectTypeOf<Api['ApplicationTracking']['feedback']>().toEqualTypeOf<
      Pending['PublishedFeedback'] | null
    >()
  })
})
