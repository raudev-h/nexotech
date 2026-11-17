import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { subscribeToAuthenticationRequired } from './authEvents'
import { request } from './client'
import { ApiFailureError } from './errors'

function jsonResponse(body: unknown, init: ResponseInit = {}) {
  return new Response(JSON.stringify(body), {
    status: 200,
    headers: { 'Content-Type': 'application/json' },
    ...init,
  })
}

describe('request', () => {
  beforeEach(() => {
    vi.stubGlobal('fetch', vi.fn())
  })

  afterEach(() => {
    vi.unstubAllGlobals()
    vi.useRealTimers()
  })

  it('construye la URL, envía JSON y añade el token sin ponerlo en la URL', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ ok: true }))
    vi.stubGlobal('fetch', fetchMock)

    await request('/auth/login', {
      method: 'POST',
      body: { email: 'ana@example.com', password: '12345678' },
      token: 'token-secreto',
    })

    expect(fetchMock).toHaveBeenCalledTimes(1)
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit]
    const headers = init.headers as Record<string, string>

    expect(url).toBe('/api/auth/login')
    expect(init.method).toBe('POST')
    expect(headers.Authorization).toBe('Bearer token-secreto')
    expect(headers['Content-Type']).toBe('application/json')
    expect(init.body).toBe(
      JSON.stringify({ email: 'ana@example.com', password: '12345678' }),
    )
    expect(url).not.toContain('token-secreto')
  })

  it('devuelve undefined en una respuesta 204', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(null, { status: 204 })))

    await expect(request<void>('/auth/logout', { method: 'POST' })).resolves.toBeUndefined()
  })

  it('convierte una respuesta de error en ApiFailureError sin exponer message', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        jsonResponse(
          {
            code: 'invalid_credentials',
            message: 'texto interno',
            fieldErrors: { email: ['invalid'] },
          },
          { status: 401 },
        ),
      ),
    )

    try {
      await request('/auth/login', { method: 'POST' })
      throw new Error('La petición debería haber fallado')
    } catch (error) {
      expect(error).toBeInstanceOf(ApiFailureError)
      const failure = (error as ApiFailureError).failure
      expect(failure).toEqual({
        code: 'invalid_credentials',
        status: 401,
        fieldErrors: { email: ['invalid'] },
      })
      expect(JSON.stringify(failure)).not.toContain('texto interno')
    }
  })

  it('convierte un fallo de red en network', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))

    await expect(request('/auth/session')).rejects.toMatchObject({
      failure: { code: 'network', status: null, fieldErrors: null },
    })
  })

  it('convierte una respuesta que no es JSON en unknown', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response('no es json', {
          status: 200,
          headers: { 'Content-Type': 'text/plain' },
        }),
      ),
    )

    await expect(request('/auth/session')).rejects.toMatchObject({
      failure: { code: 'unknown', status: 200, fieldErrors: null },
    })
  })

  it('avisa cuando una petición autenticada recibe 401', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        jsonResponse({ code: 'authentication_required' }, { status: 401 }),
      ),
    )
    const listener = vi.fn()
    const unsubscribe = subscribeToAuthenticationRequired(listener)

    await expect(
      request('/auth/session', { token: 'token-secreto' }),
    ).rejects.toBeInstanceOf(ApiFailureError)

    expect(listener).toHaveBeenCalledTimes(1)
    unsubscribe()
  })

  it('no avisa en un 401 sin token, como el login', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        jsonResponse({ code: 'invalid_credentials' }, { status: 401 }),
      ),
    )
    const listener = vi.fn()
    const unsubscribe = subscribeToAuthenticationRequired(listener)

    await expect(
      request('/auth/login', { method: 'POST', body: {} }),
    ).rejects.toBeInstanceOf(ApiFailureError)

    expect(listener).not.toHaveBeenCalled()
    unsubscribe()
  })

  it('aborta la petición al superar el timeout', async () => {
    vi.useFakeTimers()
    vi.stubGlobal(
      'fetch',
      vi.fn(
        (_input: RequestInfo | URL, init?: RequestInit) =>
          new Promise<Response>((_resolve, reject) => {
            init?.signal?.addEventListener('abort', () => {
              reject(new DOMException('Aborted', 'AbortError'))
            })
          }),
      ),
    )

    const pending = request('/auth/session', { timeoutMs: 10 })
    const assertion = expect(pending).rejects.toMatchObject({
      failure: { code: 'network', status: null, fieldErrors: null },
    })

    await vi.advanceTimersByTimeAsync(11)
    await assertion
  })
})
