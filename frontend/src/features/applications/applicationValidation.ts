/**
 * Comprobación previa del formulario de postulación (spec 002 §13.1, H-29).
 *
 * La API decide. Esto solo evita enviar lo que ya se sabe que fallará, y usa
 * los mismos códigos que la API (códigos de error y tipos de Pydantic en
 * `fields`), así el formulario pinta igual un error local y uno del servidor.
 * El formato de los usuarios y la existencia de las cuentas los decide la API.
 */
export const MAX_DECLARED_SKILLS = 15
export const CANDIDATE_NAME_MAX = 100

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

export interface ApplicationFormInput {
  candidateName: string
  candidateEmail: string
  githubUsername: string
  gitlabUsername: string
  declaredSkillIds: string[]
  repoAnalysisConsent: boolean
}

export type ApplicationValidationCode =
  | 'application_requires_evidence_source'
  | 'repo_analysis_consent_required'
  | 'too_many_declared_skills'
  | 'string_too_short'
  | 'string_too_long'
  | 'value_error'

/** `evidence` no es un campo: el error afecta a cuentas y habilidades a la vez. */
export type ApplicationValidationField =
  | 'candidateName'
  | 'candidateEmail'
  | 'declaredSkillIds'
  | 'repoAnalysisConsent'
  | 'evidence'

export type ApplicationValidationErrors = Partial<
  Record<ApplicationValidationField, ApplicationValidationCode>
>

/** Un usuario vacío o con solo espacios cuenta como no indicado, igual que en la API. */
export function hasCodeHostAccount(input: Pick<ApplicationFormInput, 'githubUsername' | 'gitlabUsername'>): boolean {
  return input.githubUsername.trim() !== '' || input.gitlabUsername.trim() !== ''
}

export function validateApplicationForm(input: ApplicationFormInput): ApplicationValidationErrors {
  const errors: ApplicationValidationErrors = {}
  const name = input.candidateName.trim()
  const hasAccount = hasCodeHostAccount(input)

  if (name.length === 0) {
    errors.candidateName = 'string_too_short'
  } else if (name.length > CANDIDATE_NAME_MAX) {
    errors.candidateName = 'string_too_long'
  }

  if (!EMAIL_PATTERN.test(input.candidateEmail.trim())) {
    errors.candidateEmail = 'value_error'
  }

  if (!hasAccount && input.declaredSkillIds.length === 0) {
    errors.evidence = 'application_requires_evidence_source'
  }

  if (hasAccount && !input.repoAnalysisConsent) {
    errors.repoAnalysisConsent = 'repo_analysis_consent_required'
  }

  if (input.declaredSkillIds.length > MAX_DECLARED_SKILLS) {
    errors.declaredSkillIds = 'too_many_declared_skills'
  }

  return errors
}

export function hasApplicationErrors(errors: ApplicationValidationErrors): boolean {
  return Object.keys(errors).length > 0
}
