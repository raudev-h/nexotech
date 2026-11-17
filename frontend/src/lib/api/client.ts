import { API_URL } from '../api'
import { notifyAuthenticationRequired } from './authEvents'
import {
  ApiFailureError,
  failureFromResponse,
  normalizeError,
  type ApiFailure,
} from './errors'

export interface RequestOptions extends Omit<RequestInit, 'body' | 'headers'> {
  body?: unknown
  headers?: Record<string, string>
  token?: string | null
  timeoutMs?: number
}

function buildUrl(path: string) {
  return `${API_URL.replace(/\/+$/, '')}/${path.replace(/^\/+/, '')}`
}

async function readJson<T>(response: Response): Promise<T> {
  const text = await response.text()

  if (!text) {
    return null as T
  }

  try {
    return JSON.parse(text) as T
  } catch {
    throw new ApiFailureError({
      code: 'unknown',
      status: response.status,
      fieldErrors: null,
    })
  }
}

async function readErrorBody(response: Response): Promise<unknown> {
  const text = await response.text()

  if (!text) {
    return null
  }

  try {
    return JSON.parse(text)
  } catch {
    return null
  }
}

function toFailureError(error: unknown): ApiFailureError {
  if (error instanceof ApiFailureError) {
    return error
  }

  const failure: ApiFailure = normalizeError(error)
  return new ApiFailureError(failure)
}

export async function request<T>(
  path: string,
  {
    body,
    headers,
    token,
    timeoutMs = 10000,
    ...init
  }: RequestOptions = {},
): Promise<T> {
  const controller = new AbortController()
  const timeout = setTimeout(() => controller.abort(), timeoutMs)

  try {
    const response = await fetch(buildUrl(path), {
      ...init,
      headers: {
        Accept: 'application/json',
        ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...headers,
      },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: controller.signal,
    })

    if (!response.ok) {
      const errorBody = await readErrorBody(response)

      if (response.status === 401 && token) {
        notifyAuthenticationRequired()
      }

      throw new ApiFailureError(failureFromResponse(response.status, errorBody))
    }

    if (response.status === 204) {
      return undefined as T
    }

    return await readJson<T>(response)
  } catch (error) {
    throw toFailureError(error)
  } finally {
    clearTimeout(timeout)
  }
}
