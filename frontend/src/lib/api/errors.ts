export const API_ERROR_CODES = [
  'invalid_credentials',
  'authentication_required',
  'too_many_attempts',
  'validation_error',
  'html_not_allowed',
  'job_posting_not_found',
  'job_posting_not_editable',
  'job_posting_transition_conflict',
  'invalid_job_requirements',
  'service_unavailable',
] as const

export type ApiErrorCode = (typeof API_ERROR_CODES)[number]
export type LocalErrorCode = 'network' | 'unknown'
export type ApiFailureCode = ApiErrorCode | LocalErrorCode

export interface ApiFailure {
  code: ApiFailureCode
  status: number | null
  fieldErrors: Record<string, string[]> | null
}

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

  for (const [field, rawValue] of Object.entries(value)) {
    if (typeof rawValue === 'string') {
      result[field] = [rawValue]
      continue
    }

    if (Array.isArray(rawValue)) {
      const messages = rawValue.filter((item): item is string => typeof item === 'string')
      if (messages.length > 0) {
        result[field] = messages
      }
    }
  }

  return Object.keys(result).length > 0 ? result : null
}

export function failureFromResponse(status: number, body: unknown): ApiFailure {
  if (
    typeof body === 'object' &&
    body !== null &&
    'code' in body &&
    isApiErrorCode((body as { code: unknown }).code)
  ) {
    return {
      code: (body as { code: ApiErrorCode }).code,
      status,
      fieldErrors: normalizeFieldErrors((body as { fieldErrors?: unknown }).fieldErrors),
    }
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
