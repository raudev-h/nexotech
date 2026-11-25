import { describe, expect, it } from 'vitest'
import { API_ERROR_CODES, ApiHttpError, normalizeError } from './errors'

/** Los 10 códigos nuevos de 002 (plan frontend §8). */
const NEW_VERIFIED_PROFILE_CODES = [
  'analysis_not_relaunchable',
  'application_has_no_accounts',
  'too_many_ownership_checks',
] as const

/** Los 3 códigos de 005 · Retroalimentación (T-FE-104). */
const FEEDBACK_CODES = [
  'feedback_already_published',
  'feedback_has_edits',
  'application_not_rejected',
] as const

const NEW_APPLICATION_CODES = [
  'application_requires_evidence_source',
  'repo_analysis_consent_required',
  'invalid_declared_skills',
  'invalid_code_host_accounts',
  'code_host_unavailable',
  'application_already_exists',
  'job_opening_not_accepting_applications',
  'application_not_found',
  'invalid_stage_transition',
  'rejection_reason_required',
] as const

describe('normalizeError', () => {
  it('reconoce los 11 códigos de 001, los 10 de 002, los 3 de 003 y los 3 de 005 (T-FE-33, T-FE-104)', () => {
    expect([...API_ERROR_CODES].sort()).toEqual(
      [
        ...FEEDBACK_CODES,
        ...NEW_VERIFIED_PROFILE_CODES,
        ...NEW_APPLICATION_CODES,
        'authentication_required',
        'html_not_allowed',
        'invalid_credentials',
        'invalid_job_requirements',
        'invalid_status_transition',
        'job_opening_not_deletable',
        'job_opening_not_editable',
        'job_opening_not_found',
        'service_unavailable',
        'too_many_attempts',
        'validation_error',
      ].sort(),
    )
  })

  it.each(FEEDBACK_CODES)('T-FE-104 normalizeError reconoce el código de F6 %s', (code) => {
    const failure = normalizeError(new ApiHttpError(409, { code, message: 'interno' }))

    expect(failure).toEqual({ code, status: 409, fieldErrors: null })
  })

  it.each(['job_posting_not_found', 'job_posting_not_editable', 'job_posting_transition_conflict'])(
    'el código del mock %s ya no se reconoce',
    (code) => {
      expect(normalizeError(new ApiHttpError(409, { code })).code).toBe('unknown')
    },
  )

  it('lee los errores por campo de fields, no de fieldErrors', () => {
    const failure = normalizeError(
      new ApiHttpError(422, {
        code: 'validation_error',
        message: 'x',
        fieldErrors: { title: ['missing'] },
      }),
    )

    expect(failure.fieldErrors).toBeNull()
  })

  it('traduce las claves de fields a los nombres de campo del formulario', () => {
    const failure = normalizeError(
      new ApiHttpError(422, {
        code: 'invalid_job_requirements',
        message: 'x',
        fields: {
          seniority_level: ['enum'],
          work_mode: ['enum'],
          'requirements.0.skill_id': ['uuid_parsing'],
          requirements: ['missing_required_skill'],
          unknown_skill_ids: ['s-9'],
        },
      }),
    )

    expect(failure.fieldErrors).toEqual({
      level: ['enum'],
      modality: ['enum'],
      requirements: ['uuid_parsing', 'missing_required_skill'],
    })
    expect(failure.unknownSkillIds).toEqual(['s-9'])
  })

  it.each(NEW_APPLICATION_CODES)('el código nuevo %s no sale como unknown (T-FE-20.02)', (code) => {
    expect(normalizeError(new ApiHttpError(409, { code, message: 'x' })).code).toBe(code)
  })

  it.each(NEW_VERIFIED_PROFILE_CODES)(
    'el código de perfil verificado %s no sale como unknown y conserva fieldErrors (T-FE-33)',
    (code) => {
      const failure = normalizeError(
        new ApiHttpError(409, {
          code,
          message: 'MENSAJE_INTERNO_DEL_BACKEND',
          fieldErrors: { owner: ['not_mine'] },
          fields: { title: ['required'] },
        }),
      )

      expect(failure.code).toBe(code)
      expect(failure.fieldErrors).toEqual({ title: ['required'] })
      expect(JSON.stringify(failure)).not.toContain('MENSAJE_INTERNO_DEL_BACKEND')
    },
  )

  it('guarda unknown_skill_ids aparte y no entre los códigos de campo (T-FE-20.02)', () => {
    const failure = normalizeError(
      new ApiHttpError(422, {
        code: 'invalid_declared_skills',
        message: 'x',
        fields: {
          declared_skill_ids: ['unknown_skill', 'duplicate_skill'],
          unknown_skill_ids: ['3f1c0000-0000-4000-8000-000000000001', 'bad'],
        },
      }),
    )

    expect(failure.code).toBe('invalid_declared_skills')
    expect(failure.unknownSkillIds).toEqual(['3f1c0000-0000-4000-8000-000000000001', 'bad'])
    expect(failure.fieldErrors).not.toBeNull()
    expect(Object.keys(failure.fieldErrors ?? {})).not.toContain('unknown_skill_ids')
    expect(Object.keys(failure.fieldErrors ?? {})).not.toContain('unknownSkillIds')
    expect(Object.values(failure.fieldErrors ?? {}).flat()).not.toContain('bad')
  })

  it('sin unknown_skill_ids no hay unknownSkillIds', () => {
    const failure = normalizeError(
      new ApiHttpError(422, { code: 'validation_error', fields: { title: ['missing'] } }),
    )

    expect(failure.unknownSkillIds).toBeUndefined()
  })

  it('solo unknown_skill_ids deja fieldErrors en null', () => {
    const failure = normalizeError(
      new ApiHttpError(422, {
        code: 'invalid_job_requirements',
        fields: { unknown_skill_ids: ['s-1'] },
      }),
    )

    expect(failure.fieldErrors).toBeNull()
    expect(failure.unknownSkillIds).toEqual(['s-1'])
  })

  it('mapea los códigos estables de la API', () => {
    for (const code of API_ERROR_CODES) {
      const failure = normalizeError(
        new ApiHttpError(400, {
          code,
          message: 'detalle interno que no debe mostrarse',
          fields: { title: ['required'] },
        }),
      )

      expect(failure.code).toBe(code)
      expect(failure.status).toBe(400)
      expect(failure.fieldErrors).toEqual({ title: ['required'] })
      expect(JSON.stringify(failure)).not.toContain('detalle interno')
    }
  })

  it('normaliza fields con valores sueltos a listas', () => {
    const failure = normalizeError(
      new ApiHttpError(422, {
        code: 'validation_error',
        fields: { title: 'required', description: ['too_short'] },
      }),
    )

    expect(failure.fieldErrors).toEqual({
      title: ['required'],
      description: ['too_short'],
    })
  })

  it('devuelve unknown para un código no reconocido', () => {
    const failure = normalizeError(
      new ApiHttpError(500, { code: 'unexpected_code', message: 'interno' }),
    )

    expect(failure.code).toBe('unknown')
    expect(failure.status).toBe(500)
  })

  it('devuelve unknown para un error que no es de la API', () => {
    const failure = normalizeError(new Error('algo roto'))

    expect(failure.code).toBe('unknown')
    expect(failure.status).toBeNull()
    expect(failure.fieldErrors).toBeNull()
  })

  it('trata un fallo de red como network', () => {
    expect(normalizeError(new TypeError('Failed to fetch')).code).toBe('network')
    expect(normalizeError(new DOMException('Aborted', 'AbortError')).code).toBe('network')
  })
})
