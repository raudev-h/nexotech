import type { ApiFailure } from '../../lib/api/errors'
import { errorMessageKey, type ErrorMessageCode } from '../i18n/errorMessages'
import type { TranslationKey } from '../i18n/i18n'
import type { ApplicationValidationErrors } from './applicationValidation'

/**
 * Errores del formulario de postulación → claves de texto (plan §8).
 *
 * Los códigos locales (H-29) y los del `422` son los mismos, así que un error
 * se pinta igual lo detecte el cliente o la API. El `message` del servidor no
 * se usa nunca. `evidence` no es un campo: abarca cuentas y habilidades.
 */
export type ApplicationFormField =
  | 'candidateName'
  | 'candidateEmail'
  | 'evidence'
  | 'githubUsername'
  | 'gitlabUsername'
  | 'repoAnalysisConsent'
  | 'declaredSkillIds'

export type ApplicationFieldErrors = Partial<Record<ApplicationFormField, TranslationKey[]>>

export interface ApplicationServerErrors {
  fields: ApplicationFieldErrors
  /** Mensaje general (región `alert`), o `null` si basta con los de cada campo. */
  form: TranslationKey | null
  /** Habilidades que la API no reconoce: se marcan en el selector. */
  unknownSkillIds: string[]
}

export function hasFieldErrors(errors: ApplicationFieldErrors): boolean {
  return Object.values(errors).some((keys) => keys && keys.length > 0)
}

const LOCAL_KEYS: Record<keyof ApplicationValidationErrors, Partial<Record<string, TranslationKey>>> = {
  candidateName: {
    string_too_short: 'applications.validation.nameRequired',
    string_too_long: 'applications.validation.nameTooLong',
  },
  candidateEmail: { value_error: 'applications.validation.emailInvalid' },
  evidence: { application_requires_evidence_source: 'applications.validation.requiresEvidenceSource' },
  repoAnalysisConsent: { repo_analysis_consent_required: 'applications.validation.consentRequired' },
  declaredSkillIds: { too_many_declared_skills: 'applications.validation.tooManySkills' },
}

export function localErrorKeys(errors: ApplicationValidationErrors): ApplicationFieldErrors {
  const result: ApplicationFieldErrors = {}
  for (const [field, code] of Object.entries(errors) as [keyof ApplicationValidationErrors, string][]) {
    const key = LOCAL_KEYS[field][code]
    if (key) result[field] = [key]
  }
  return result
}

const ACCOUNT_REASONS: Partial<Record<string, TranslationKey>> = {
  user_not_found: 'applications.validation.userNotFound',
  account_is_organization: 'applications.validation.accountIsOrganization',
  unavailable: 'applications.validation.accountUnavailable',
}

const SKILL_REASONS: Partial<Record<string, TranslationKey>> = {
  too_many_declared_skills: 'applications.validation.tooManySkills',
  duplicate_skill: 'applications.validation.duplicateSkill',
  unknown_skill: 'applications.validation.unknownSkill',
}

/** Motivo de `fields` (tipo de Pydantic o motivo de §10.3) → texto junto al campo. */
function reasonKey(field: ApplicationFormField, reason: string): TranslationKey {
  if (reason === 'html_not_allowed') return 'validation.htmlNotAllowed'

  switch (field) {
    case 'candidateName':
      return reason === 'string_too_long'
        ? 'applications.validation.nameTooLong'
        : 'applications.validation.nameRequired'
    case 'candidateEmail':
      return 'applications.validation.emailInvalid'
    case 'githubUsername':
    case 'gitlabUsername':
      return ACCOUNT_REASONS[reason] ?? 'applications.validation.usernameInvalid'
    case 'declaredSkillIds':
      return SKILL_REASONS[reason] ?? 'errors.invalidDeclaredSkills'
    case 'repoAnalysisConsent':
      return 'applications.validation.consentRequired'
    case 'evidence':
      return 'applications.validation.requiresEvidenceSource'
  }
}

const SERVER_FIELDS: readonly ApplicationFormField[] = [
  'candidateName',
  'candidateEmail',
  'githubUsername',
  'gitlabUsername',
  'repoAnalysisConsent',
  'declaredSkillIds',
]

function isServerField(field: string): field is ApplicationFormField {
  return (SERVER_FIELDS as readonly string[]).includes(field)
}

function fieldErrorsFrom(failure: ApiFailure): ApplicationFieldErrors {
  const result: ApplicationFieldErrors = {}
  for (const [field, reasons] of Object.entries(failure.fieldErrors ?? {})) {
    if (!isServerField(field)) continue
    result[field] = [...new Set(reasons.map((reason) => reasonKey(field, reason)))]
  }
  return result
}

/** Errores generales que tienen sentido en este formulario; el resto, `unknown`. */
const FORM_LEVEL_CODES = ['service_unavailable', 'network'] as const satisfies readonly ErrorMessageCode[]

const GENERAL_KEYS: Partial<Record<string, TranslationKey>> = {
  code_host_unavailable: 'applications.errors.codeHostUnavailable',
  application_already_exists: 'applications.errors.alreadyExists',
  job_opening_not_accepting_applications: 'applications.errors.notAcceptingApplications',
  job_opening_not_found: 'errors.jobPostingNotFound',
}

const SUMMARY: TranslationKey = 'applications.validation.summary'

export function serverErrorKeys(failure: ApiFailure): ApplicationServerErrors {
  const unknownSkillIds = failure.unknownSkillIds ?? []

  switch (failure.code) {
    case 'application_requires_evidence_source':
      return {
        fields: { evidence: ['applications.validation.requiresEvidenceSource'] },
        form: SUMMARY,
        unknownSkillIds,
      }
    case 'repo_analysis_consent_required':
      return {
        fields: { repoAnalysisConsent: ['applications.validation.consentRequired'] },
        form: SUMMARY,
        unknownSkillIds,
      }
    case 'validation_error':
    case 'html_not_allowed':
    case 'invalid_declared_skills':
    case 'invalid_code_host_accounts': {
      const fields = fieldErrorsFrom(failure)
      if (unknownSkillIds.length > 0 && !fields.declaredSkillIds) {
        fields.declaredSkillIds = ['applications.validation.unknownSkill']
      }
      return {
        fields,
        // Sin campo que señalar (p. ej. `preferred_language`), queda el genérico.
        form: hasFieldErrors(fields) ? SUMMARY : errorMessageKey(failure.code),
        unknownSkillIds,
      }
    }
    default:
      return {
        fields: {},
        form: GENERAL_KEYS[failure.code] ?? errorMessageKey(failure.code, FORM_LEVEL_CODES),
        unknownSkillIds,
      }
  }
}
