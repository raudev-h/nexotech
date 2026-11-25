import { fromWireFieldKey } from './wire'

/**
 * Códigos del contrato real que la interfaz traduce (plan backend §6.4 y §10
 * de 001; plan frontend §8 de 002). Cualquier otro (`not_found`,
 * `internal_error`…) se trata como `unknown`.
 */
export const API_ERROR_CODES = [
  'invalid_credentials',
  'authentication_required',
  'too_many_attempts',
  'validation_error',
  'html_not_allowed',
  'job_opening_not_found',
  'job_opening_not_editable',
  'job_opening_not_deletable',
  'invalid_status_transition',
  'invalid_job_requirements',
  'service_unavailable',
  // 002 · Postulaciones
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
  // 003 · Perfil verificado
  'analysis_not_relaunchable',
  'application_has_no_accounts',
  'too_many_ownership_checks',
  // 005 · Retroalimentación (F6)
  'feedback_already_published',
  'feedback_has_edits',
  'application_not_rejected',
] as const

export type ApiErrorCode = (typeof API_ERROR_CODES)[number]
export type LocalErrorCode = 'network' | 'unknown'
export type ApiFailureCode = ApiErrorCode | LocalErrorCode

export interface ApiFailure {
  code: ApiFailureCode
  status: number | null
  fieldErrors: Record<string, string[]> | null
  /**
   * `fields.unknown_skill_ids` del backend: UUIDs, no códigos. Van aparte
   * para marcar esas habilidades y nunca pasan por la traducción.
   */
  unknownSkillIds?: string[]
}

const UNKNOWN_SKILL_IDS_FIELD = 'unknown_skill_ids'

export class ApiHttpError extends Error {
  readonly status: number
  readonly body: unknown

  constructor(status: number, body: unknown) {
    super(`HTTP ${status}`)
    this.name = 'ApiHttpError'
    this.status = status
    this.body = body
  }
}

export class ApiFailureError extends Error {
  readonly failure: ApiFailure

  constructor(failure: ApiFailure) {
    super(failure.code)
    this.name = 'ApiFailureError'
    this.failure = failure
  }
}

export function isApiErrorCode(value: unknown): value is ApiErrorCode {
  return (
    typeof value === 'string' &&
    (API_ERROR_CODES as readonly string[]).includes(value)
  )
}

function normalizeFieldErrors(value: unknown): Record<string, string[]> | null {
  if (typeof value !== 'object' || value === null) {
    return null
  }

  const result: Record<string, string[]> = {}

  for (const [rawField, rawValue] of Object.entries(value)) {
    if (rawField === UNKNOWN_SKILL_IDS_FIELD) {
      continue
    }

    const field = fromWireFieldKey(rawField)
    const codes =
      typeof rawValue === 'string'
        ? [rawValue]
        : Array.isArray(rawValue)
          ? rawValue.filter((item): item is string => typeof item === 'string')
          : []

    if (codes.length > 0) {
      result[field] = [...new Set([...(result[field] ?? []), ...codes])]
    }
  }

  return Object.keys(result).length > 0 ? result : null
}

function readUnknownSkillIds(value: unknown): string[] | null {
  if (typeof value !== 'object' || value === null) {
    return null
  }

  const raw = (value as Record<string, unknown>)[UNKNOWN_SKILL_IDS_FIELD]
  const ids = Array.isArray(raw)
    ? raw.filter((item): item is string => typeof item === 'string')
    : typeof raw === 'string'
      ? [raw]
      : []

  return ids.length > 0 ? [...new Set(ids)] : null
}

export function failureFromResponse(status: number, body: unknown): ApiFailure {
  if (
    typeof body === 'object' &&
    body !== null &&
    'code' in body &&
    isApiErrorCode((body as { code: unknown }).code)
  ) {
    const fields = (body as { fields?: unknown }).fields
    const failure: ApiFailure = {
      code: (body as { code: ApiErrorCode }).code,
      status,
      fieldErrors: normalizeFieldErrors(fields),
    }
    const unknownSkillIds = readUnknownSkillIds(fields)

    if (unknownSkillIds) {
      failure.unknownSkillIds = unknownSkillIds
    }

    return failure
  }

  return { code: 'unknown', status, fieldErrors: null }
}

export function normalizeError(error: unknown): ApiFailure {
  if (error instanceof ApiFailureError) {
    return error.failure
  }

  if (error instanceof ApiHttpError) {
    return failureFromResponse(error.status, error.body)
  }

  if (error instanceof DOMException && error.name === 'AbortError') {
    return { code: 'network', status: null, fieldErrors: null }
  }

  if (error instanceof TypeError) {
    return { code: 'network', status: null, fieldErrors: null }
  }

  return { code: 'unknown', status: null, fieldErrors: null }
}
