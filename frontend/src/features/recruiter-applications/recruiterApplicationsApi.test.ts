import { http, HttpResponse } from 'msw'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { API_URL } from '../../lib/api'
import { server } from '../../test/msw/server'
import {
  getMockApplicationsOf,
  MOCK_APPLICATIONS,
  MOCK_PUBLISHED_JOB_OPENING_ID,
  MOCK_TOKEN,
} from '../../test/msw/state'
import {
  APPLICATIONS_PAGE_SIZE,
  changeStageRequest,
  getApplicationRequest,
  listApplicationsRequest,
  generateFeedbackRequest,
  LONG_REQUEST_TIMEOUT_MS,
  publishFeedbackRequest,
  rejectRequest,
  saveFeedbackRequest,
  relaunchAnalysisRequest,
} from './recruiterApplicationsApi'

const LIST_URL = `${API_URL}/v1/recruiter/job-openings/:id/applications`

function seeded(stage: string) {
  const application = MOCK_APPLICATIONS.find((item) => item.stage === stage)
  if (!application) throw new Error(`Falta una postulación ${stage} en el mock`)
  return application
}

describe('listApplicationsRequest (T-FE-20.07, CA-B-09-01, CA-B-09-02)', () => {
  it('sin filtro pide page, page_size y sort=best_fit, sin ?stage=, y con Bearer', async () => {
    let url = ''
    let authorization: string | null = null
    server.use(
      http.get(LIST_URL, ({ request }) => {
        url = request.url
        authorization = request.headers.get('Authorization')
        return HttpResponse.json({ items: [], page: 1, page_size: 20, total: 0 })
      }),
    )

    await listApplicationsRequest(MOCK_TOKEN, MOCK_PUBLISHED_JOB_OPENING_ID)

    expect(new URL(url).pathname).toBe(
      `/api/v1/recruiter/job-openings/${MOCK_PUBLISHED_JOB_OPENING_ID}/applications`,
    )
    expect(Object.fromEntries(new URL(url).searchParams)).toEqual({
      page: '1',
      page_size: String(APPLICATIONS_PAGE_SIZE),
      sort: 'best_fit',
    })
    expect(authorization).toBe(`Bearer ${MOCK_TOKEN}`)
  })

  it('con filtro añade ?stage= y la página pedida', async () => {
    let params: Record<string, string> = {}
    server.use(
      http.get(LIST_URL, ({ request }) => {
        params = Object.fromEntries(new URL(request.url).searchParams)
        return HttpResponse.json({ items: [], page: 2, page_size: 20, total: 0 })
      }),
    )

    await listApplicationsRequest(MOCK_TOKEN, MOCK_PUBLISHED_JOB_OPENING_ID, {
      stage: 'interview',
      page: 2,
    })

    expect(params).toEqual({
      page: '2',
      page_size: String(APPLICATIONS_PAGE_SIZE),
      sort: 'best_fit',
      stage: 'interview',
    })
  })

  it('con sort=newest devuelve las postulaciones más recientes primero', async () => {
    const page = await listApplicationsRequest(MOCK_TOKEN, MOCK_PUBLISHED_JOB_OPENING_ID, {
      sort: 'newest',
    })
    const expected = getMockApplicationsOf(MOCK_PUBLISHED_JOB_OPENING_ID)

    expect(page.total).toBe(expected.length)
    expect(page.items.map((item) => item.id)).toEqual(expected.map((item) => item.id))
    expect(page.items[0]).not.toHaveProperty('candidateEmail')
    const dates = page.items.map((item) => item.createdAt)
    expect([...dates].sort().reverse()).toEqual(dates)
  })

  it('el filtro del mock devuelve solo esa etapa', async () => {
    const page = await listApplicationsRequest(MOCK_TOKEN, MOCK_PUBLISHED_JOB_OPENING_ID, {
      stage: 'interview',
    })

    expect(page.items.length).toBeGreaterThan(0)
    expect(new Set(page.items.map((item) => item.stage))).toEqual(new Set(['interview']))
  })
})

describe('getApplicationRequest (T-FE-20.07)', () => {
  it('devuelve el detalle con email, idioma y vacante', async () => {
    const application = seeded('received')
    const detail = await getApplicationRequest(MOCK_TOKEN, application.id)

    expect(detail).toMatchObject({
      id: application.id,
      candidateEmail: application.candidateEmail,
      stage: 'received',
      jobOpening: { id: application.jobOpeningId },
    })
  })

  it('un id desconocido devuelve application_not_found', async () => {
    await expect(
      getApplicationRequest(MOCK_TOKEN, '99999999-0000-4000-8000-000000000000'),
    ).rejects.toMatchObject({ failure: { code: 'application_not_found', status: 404 } })
  })
})

describe('changeStageRequest (T-FE-20.08, CA-B-09-03)', () => {
  it('envía {stage} y devuelve el detalle actualizado', async () => {
    const application = seeded('received')
    let body: unknown = null
    server.use(
      http.post(`${API_URL}/v1/recruiter/applications/:id/stage`, async ({ request }) => {
        body = await request.clone().json()
        // Sin respuesta: la petición sigue al handler del mock.
      }),
    )

    const detail = await changeStageRequest(MOCK_TOKEN, application.id, 'interview')

    expect(body).toEqual({ stage: 'interview' })
    expect(detail.stage).toBe('interview')
    expect(detail.updatedAt >= application.updatedAt).toBe(true)
  })

  it('retroceder devuelve 409 invalid_stage_transition', async () => {
    const application = seeded('interview')

    await expect(
      changeStageRequest(MOCK_TOKEN, application.id, 'in_review'),
    ).rejects.toMatchObject({ failure: { code: 'invalid_stage_transition', status: 409 } })
  })

  it('una postulación rejected no avanza', async () => {
    const application = seeded('rejected')

    await expect(changeStageRequest(MOCK_TOKEN, application.id, 'offer')).rejects.toMatchObject({
      failure: { code: 'invalid_stage_transition', status: 409 },
    })
  })
})

describe('rejectRequest (T-FE-20.08, CA-F6-01-01)', () => {
  it('envía {reasons, internal_note} con la nota vacía como null y devuelve el detalle', async () => {
    const application = seeded('in_review')
    let body: unknown = null
    server.use(
      http.post(`${API_URL}/v1/recruiter/applications/:id/reject`, async ({ request }) => {
        body = await request.clone().json()
        // Sin respuesta: la petición sigue al handler del mock.
      }),
    )

    const detail = await rejectRequest(MOCK_TOKEN, application.id, {
      reasons: ['missing_required_skills'],
      internalNote: '',
    })

    expect(body).toEqual({ reasons: ['missing_required_skills'], internal_note: null })
    expect(detail.stage).toBe('rejected')
    expect(detail.rejectionReasons).toEqual(['missing_required_skills'])
    expect(detail.rejectionInternalNote).toBeNull()
  })

  it('guarda la nota interna', async () => {
    const application = seeded('received')

    const detail = await rejectRequest(MOCK_TOKEN, application.id, {
      reasons: ['position_filled', 'other'],
      internalNote: 'Se cubrió internamente',
    })

    expect(detail.rejectionReasons).toEqual(['position_filled', 'other'])
    expect(detail.rejectionInternalNote).toBe('Se cubrió internamente')
  })

  it('descartar una postulación ya descartada devuelve 409', async () => {
    await expect(
      rejectRequest(MOCK_TOKEN, seeded('rejected').id, { reasons: ['other'], internalNote: '' }),
    ).rejects.toMatchObject({ failure: { code: 'invalid_stage_transition', status: 409 } })
  })

  it('sin motivos el mock responde 422 rejection_reason_required', async () => {
    await expect(
      rejectRequest(MOCK_TOKEN, seeded('received').id, { reasons: [], internalNote: '' }),
    ).rejects.toMatchObject({ failure: { code: 'rejection_reason_required', status: 422 } })
  })
})

describe('relaunchAnalysisRequest (T-FE-38, CA-F1-01-12)', () => {
  const failed = () => MOCK_APPLICATIONS.find((item) => item.analysisStatus === 'failed')

  it('envía POST con Bearer y devuelve el detalle en running', async () => {
    const application = failed()
    if (!application) throw new Error('Falta una postulación failed en el mock')
    let method = ''
    let authorization: string | null = null
    server.use(
      http.post(`${API_URL}/v1/recruiter/applications/:id/analysis`, ({ request }) => {
        method = request.method
        authorization = request.headers.get('Authorization')
        // Sin respuesta: la petición sigue al handler del mock.
      }),
    )

    const detail = await relaunchAnalysisRequest(MOCK_TOKEN, application.id)

    expect(method).toBe('POST')
    expect(authorization).toBe(`Bearer ${MOCK_TOKEN}`)
    expect(detail.id).toBe(application.id)
    expect(detail.analysisStatus).toBe('running')
    expect(detail.analysisError).toBeNull()
    expect(detail.analysisFinishedAt).toBeNull()
  })

  it('un análisis que no está failed responde 409 analysis_not_relaunchable', async () => {
    const completed = MOCK_APPLICATIONS.find((item) => item.analysisStatus === 'completed')

    await expect(
      relaunchAnalysisRequest(MOCK_TOKEN, completed?.id ?? ''),
    ).rejects.toMatchObject({ failure: { code: 'analysis_not_relaunchable', status: 409 } })
  })

  it('un id desconocido responde 404', async () => {
    await expect(
      relaunchAnalysisRequest(MOCK_TOKEN, '99999999-0000-4000-8000-000000000000'),
    ).rejects.toMatchObject({ failure: { code: 'application_not_found', status: 404 } })
  })

  it('sin Bearer responde 401', async () => {
    await expect(relaunchAnalysisRequest('', failed()?.id ?? '')).rejects.toMatchObject({
      failure: { code: 'authentication_required', status: 401 },
    })
  })
})

describe('listApplicationsRequest con sort y la casilla (T-FE-84, D-FE-49)', () => {
  function captureParams() {
    const captured: { params: Record<string, string>; raw: string } = { params: {}, raw: '' }
    server.use(
      http.get(LIST_URL, ({ request }) => {
        const url = new URL(request.url)
        captured.params = Object.fromEntries(url.searchParams)
        captured.raw = url.search
        return HttpResponse.json({ items: [], page: 1, page_size: 20, total: 0 })
      }),
    )
    return captured
  }

  it.each(['best_fit', 'newest'] as const)('envía siempre sort=%s explícito', async (sort) => {
    const captured = captureParams()

    await listApplicationsRequest(MOCK_TOKEN, MOCK_PUBLISHED_JOB_OPENING_ID, { sort })

    expect(captured.params.sort).toBe(sort)
  })

  it('con la casilla marcada envía only_covering_required_skills=true', async () => {
    const captured = captureParams()

    await listApplicationsRequest(MOCK_TOKEN, MOCK_PUBLISHED_JOB_OPENING_ID, {
      onlyCoveringRequiredSkills: true,
    })

    expect(captured.params.only_covering_required_skills).toBe('true')
  })

  it.each([false, undefined])('con la casilla en %s no envía el parámetro (nunca false)', async (value) => {
    const captured = captureParams()

    await listApplicationsRequest(MOCK_TOKEN, MOCK_PUBLISHED_JOB_OPENING_ID, {
      onlyCoveringRequiredSkills: value,
    })

    expect(captured.raw).not.toContain('only_covering_required_skills')
  })

  it('conserva stage, page y page_size junto a sort y la casilla', async () => {
    const captured = captureParams()

    await listApplicationsRequest(MOCK_TOKEN, MOCK_PUBLISHED_JOB_OPENING_ID, {
      sort: 'newest',
      onlyCoveringRequiredSkills: true,
      stage: 'offer',
      page: 3,
    })

    expect(captured.params).toEqual({
      page: '3',
      page_size: String(APPLICATIONS_PAGE_SIZE),
      sort: 'newest',
      only_covering_required_skills: 'true',
      stage: 'offer',
    })
  })

  it('con el mock real devuelve las postulaciones ordenadas por encaje y con su puntuación', async () => {
    const page = await listApplicationsRequest(MOCK_TOKEN, MOCK_PUBLISHED_JOB_OPENING_ID, {
      sort: 'best_fit',
    })
    const scores = page.items.map((item) => item.fitScore ?? -1)

    expect(page.items.length).toBeGreaterThan(1)
    expect([...scores].sort((a, b) => b - a)).toEqual(scores)
    expect(page.items.some((item) => item.fitScore !== null)).toBe(true)
  })
})

describe('peticiones de F6 (T-FE-115, D-FE-57)', () => {
  const FEEDBACK_URL = `${API_URL}/v1/recruiter/applications/:id/feedback`

  type Captured = { method: string; path: string; body: unknown; authorization: string | null }

  const wireRejected = {
    id: 'a-1',
    candidate_name: 'Iván Torres',
    created_at: '2026-11-15T10:00:00Z',
    stage: 'rejected',
    github_username: null,
    job_opening: { id: 'j-1', title: 'Data analyst', status: 'published' },
    candidate_email: 'ivan@example.com',
    repo_analysis_consent: false,
    preferred_language: 'es',
    declared_skills: [],
    rejection_reasons: ['other'],
    rejection_internal_note: null,
    updated_at: '2026-11-24T10:00:00Z',
    feedback_overdue: false,
    feedback: {
      text: 'Texto del servidor',
      source: 'llm',
      fallback_reason: null,
      generated_without_analysis: false,
      learning_path_shortened: false,
      generated_at: '2026-11-24T10:00:00Z',
      edited: true,
      published_at: null,
    },
  }

  function capture(method: 'put' | 'post', url: string, sink: Captured[]) {
    return http[method](url, async ({ request }) => {
      sink.push({
        method: request.method,
        path: new URL(request.url).pathname,
        body: await request.json(),
        authorization: request.headers.get('Authorization'),
      })
      return HttpResponse.json(wireRejected, { status: 200 })
    })
  }

  it('saveFeedbackRequest hace PUT …/feedback con { text } y Bearer, y devuelve el detalle', async () => {
    const sink: Captured[] = []
    server.use(capture('put', FEEDBACK_URL, sink))
    const id = seeded('rejected').id

    const detail = await saveFeedbackRequest(MOCK_TOKEN, id, { text: 'Hola' })

    expect(sink).toEqual([
      {
        method: 'PUT',
        path: `/api/v1/recruiter/applications/${id}/feedback`,
        body: { text: 'Hola' },
        authorization: `Bearer ${MOCK_TOKEN}`,
      },
    ])
    expect(detail.feedback?.text).toBe('Texto del servidor')
  })

  it('generateFeedbackRequest hace POST …/feedback/generate con { discard_edits }', async () => {
    const sink: Captured[] = []
    server.use(capture('post', `${FEEDBACK_URL}/generate`, sink))
    const id = seeded('rejected').id

    await generateFeedbackRequest(MOCK_TOKEN, id, { discardEdits: true })

    expect(sink).toEqual([
      {
        method: 'POST',
        path: `/api/v1/recruiter/applications/${id}/feedback/generate`,
        body: { discard_edits: true },
        authorization: `Bearer ${MOCK_TOKEN}`,
      },
    ])
  })

  it('publishFeedbackRequest hace POST …/feedback/publish con el texto enviado', async () => {
    const sink: Captured[] = []
    server.use(capture('post', `${FEEDBACK_URL}/publish`, sink))
    const id = seeded('rejected').id

    await publishFeedbackRequest(MOCK_TOKEN, id, { text: 'Texto sin guardar' })

    expect(sink).toEqual([
      {
        method: 'POST',
        path: `/api/v1/recruiter/applications/${id}/feedback/publish`,
        body: { text: 'Texto sin guardar' },
        authorization: `Bearer ${MOCK_TOKEN}`,
      },
    ])
  })

  it('el id de la ruta se codifica', async () => {
    const sink: Captured[] = []
    server.use(capture('put', FEEDBACK_URL, sink))

    await saveFeedbackRequest(MOCK_TOKEN, 'a b', { text: 'x' })
    expect(sink[0]?.path).toBe('/api/v1/recruiter/applications/a%20b/feedback')
  })

  describe('tiempos de espera (D-FE-57)', () => {
    afterEach(() => {
      vi.useRealTimers()
      vi.unstubAllGlobals()
    })

    /** `fetch` que responde a los `ms` milisegundos y se rechaza si se aborta antes. */
    function slowFetch(ms: number) {
      vi.stubGlobal(
        'fetch',
        vi.fn(
          (_input: RequestInfo | URL, init?: RequestInit) =>
            new Promise<Response>((resolve, reject) => {
              const timer = setTimeout(() => {
                resolve(
                  new Response(JSON.stringify(wireRejected), {
                    status: 200,
                    headers: { 'Content-Type': 'application/json' },
                  }),
                )
              }, ms)
              init?.signal?.addEventListener('abort', () => {
                clearTimeout(timer)
                reject(new DOMException('Aborted', 'AbortError'))
              })
            }),
        ),
      )
    }

    it('LONG_REQUEST_TIMEOUT_MS es 30 s', () => {
      expect(LONG_REQUEST_TIMEOUT_MS).toBe(30000)
    })

    it('RF-F6-02.1 una respuesta de /reject a los 14 s no se aborta', async () => {
      vi.useFakeTimers()
      slowFetch(14000)

      const pending = rejectRequest(MOCK_TOKEN, 'a-1', { reasons: ['other'], internalNote: '' })
      await vi.advanceTimersByTimeAsync(14000)

      await expect(pending).resolves.toMatchObject({ id: 'a-1', stage: 'rejected' })
    })

    it('RF-F6-02.20 una respuesta de /generate a los 14 s no se aborta', async () => {
      vi.useFakeTimers()
      slowFetch(14000)

      const pending = generateFeedbackRequest(MOCK_TOKEN, 'a-1', { discardEdits: false })
      await vi.advanceTimersByTimeAsync(14000)

      await expect(pending).resolves.toMatchObject({ id: 'a-1' })
    })

    it('/reject y /generate se abortan pasados los 30 s', async () => {
      vi.useFakeTimers()
      slowFetch(31000)

      const reject = rejectRequest(MOCK_TOKEN, 'a-1', { reasons: ['other'], internalNote: '' })
      const generate = generateFeedbackRequest(MOCK_TOKEN, 'a-1', { discardEdits: false })
      const assertions = [
        expect(reject).rejects.toMatchObject({ failure: { code: 'network' } }),
        expect(generate).rejects.toMatchObject({ failure: { code: 'network' } }),
      ]
      await vi.advanceTimersByTimeAsync(30001)
      await Promise.all(assertions)
    })

    it('guardar sigue con los 10 s por defecto', async () => {
      vi.useFakeTimers()
      slowFetch(14000)

      const pending = saveFeedbackRequest(MOCK_TOKEN, 'a-1', { text: 'x' })
      const assertion = expect(pending).rejects.toMatchObject({ failure: { code: 'network' } })
      await vi.advanceTimersByTimeAsync(10001)
      await assertion
    })

    it('publicar sigue con los 10 s por defecto', async () => {
      vi.useFakeTimers()
      slowFetch(14000)

      const pending = publishFeedbackRequest(MOCK_TOKEN, 'a-1', { text: 'x' })
      const assertion = expect(pending).rejects.toMatchObject({ failure: { code: 'network' } })
      await vi.advanceTimersByTimeAsync(10001)
      await assertion
    })
  })
})
