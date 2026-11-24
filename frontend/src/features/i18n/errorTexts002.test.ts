import { describe, expect, it } from 'vitest'
import type { ApiFailure } from '../../lib/api/errors'
import { serverErrorKeys } from '../applications/applicationFormErrors'
import { rejectErrorKey } from '../recruiter-applications/rejectErrors'
import { errorMessageKey } from './errorMessages'
import { translate, type Locale, type TranslationKey } from './i18n'

/**
 * T-FE-26.01: cada código y cada motivo de `fields` de plan §8 tiene texto
 * propio en `es` y en `en` (nunca el genérico `unknown` ni la clave sin traducir).
 */

const LOCALES: Locale[] = ['es', 'en']
const UNKNOWN = errorMessageKey('unknown')

function failure(code: string, fieldErrors: Record<string, string[]> | null = null): ApiFailure {
  return { code, status: 422, fieldErrors } as ApiFailure
}

function expectTranslated(key: TranslationKey | null | undefined, label: string) {
  expect(key, label).toBeTruthy()
  expect(key, label).not.toBe(UNKNOWN)
  for (const locale of LOCALES) {
    const text = translate(locale, key as TranslationKey)
    expect(text, `${label} (${locale})`).not.toBe(key)
    expect(text.trim(), `${label} (${locale})`).not.toBe('')
  }
}

const PLAN_8_CODES = [
  'application_requires_evidence_source',
  'repo_analysis_consent_required',
  'invalid_declared_skills',
  'invalid_code_host_accounts',
  'code_host_unavailable',
  'application_already_exists',
  'job_opening_not_accepting_applications',
  'job_opening_not_found',
  'application_not_found',
  'invalid_stage_transition',
  'rejection_reason_required',
] as const

describe('textos de los códigos de plan §8 (T-FE-26.01)', () => {
  it.each(PLAN_8_CODES)('%s tiene texto propio en es y en', (code) => {
    expectTranslated(errorMessageKey(code), code)
  })

  it('es y en no comparten el mismo texto en ningún código de §8', () => {
    for (const code of PLAN_8_CODES) {
      const key = errorMessageKey(code)
      expect(translate('es', key), code).not.toBe(translate('en', key))
    }
  })
})

describe('textos de los motivos de fields del formulario (T-FE-26.01)', () => {
  it.each(['user_not_found', 'account_is_organization', 'unavailable'])(
    'invalid_code_host_accounts + %s se pinta junto a GitHub con su texto',
    (reason) => {
      const keys = serverErrorKeys(
        failure('invalid_code_host_accounts', { githubUsername: [reason] }),
      ).fields.githubUsername
      expect(keys).toHaveLength(1)
      expect(keys?.[0]).not.toBe('applications.validation.usernameInvalid')
      expectTranslated(keys?.[0], reason)
    },
  )

  it.each(['too_many_declared_skills', 'duplicate_skill', 'unknown_skill'])(
    'invalid_declared_skills + %s se pinta en el selector con su texto',
    (reason) => {
      const keys = serverErrorKeys(
        failure('invalid_declared_skills', { declaredSkillIds: [reason] }),
      ).fields.declaredSkillIds
      expect(keys).toHaveLength(1)
      expect(keys?.[0]).not.toBe('errors.invalidDeclaredSkills')
      expectTranslated(keys?.[0], reason)
    },
  )

  it('code_host_unavailable, application_already_exists y la vacante cerrada salen arriba del formulario', () => {
    for (const code of [
      'code_host_unavailable',
      'application_already_exists',
      'job_opening_not_accepting_applications',
      'job_opening_not_found',
    ]) {
      expectTranslated(serverErrorKeys(failure(code)).form, code)
    }
  })
})

describe('textos de los errores del descarte (T-FE-26.01)', () => {
  it('duplicate_value en reasons tiene su texto propio, no el genérico de validación', () => {
    const key = rejectErrorKey(failure('validation_error', { reasons: ['duplicate_value'] }))
    expect(key).toBe('recruiterApplications.rejectDialog.duplicateReason')
    expectTranslated(key, 'duplicate_value')
  })

  it('html_not_allowed en la nota interna se explica (el backend real lo devuelve)', () => {
    const key = rejectErrorKey(failure('html_not_allowed', { internalNote: ['html_not_allowed'] }))
    expect(key).not.toBe(UNKNOWN)
    expectTranslated(key, 'html_not_allowed')
  })

  it('rejection_reason_required, invalid_stage_transition y application_not_found tienen texto', () => {
    for (const code of ['rejection_reason_required', 'invalid_stage_transition', 'application_not_found']) {
      expectTranslated(rejectErrorKey(failure(code)), code)
    }
  })

  it('un código ajeno al descarte cae en el genérico', () => {
    expect(rejectErrorKey(failure('invalid_credentials'))).toBe(UNKNOWN)
  })
})
