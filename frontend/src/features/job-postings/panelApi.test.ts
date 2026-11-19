import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'
import { API_URL } from '../../lib/api'
import { server } from '../../test/msw/server'
import {
  getMockJobPostingDetail,
  getMockPanelJobPostings,
  MOCK_JOB_POSTING_DETAILS,
  MOCK_PANEL_JOB_POSTINGS,
  MOCK_SKILLS,
  MOCK_TOKEN,
} from '../../test/msw/state'
import {
  closeJobPostingRequest,
  createJobPostingRequest,
  deleteJobPostingRequest,
  getJobPostingRequest,
  getPanelJobPostingsRequest,
  publishJobPostingRequest,
  updateJobPostingRequest,
  type JobPostingCreateRequest,
  type JobPostingUpdateRequest,
} from './panelApi'

describe('cliente del listado del panel', () => {
  it('devuelve las vacantes en los tres estados sin filtrar por propietario (T-FE-05.01)', async () => {
    const requestedUrls: string[] = []
    server.use(
      http.get(`${API_URL}/recruiter/job-postings`, ({ request }) => {
        requestedUrls.push(request.url)
        return HttpResponse.json(MOCK_PANEL_JOB_POSTINGS)
      }),
    )

    const postings = await getPanelJobPostingsRequest(MOCK_TOKEN)

    expect(postings).toEqual(MOCK_PANEL_JOB_POSTINGS)
    expect(new Set(postings.map((posting) => posting.status))).toEqual(
      new Set(['draft', 'published', 'closed']),
    )
    expect(requestedUrls).toHaveLength(1)
    expect(new URL(requestedUrls[0] ?? '').search).toBe('')
  })

  it('envía la sesión en la cabecera Bearer (T-FE-05.01)', async () => {
    let authorization: string | null = null
    server.use(
      http.get(`${API_URL}/recruiter/job-postings`, ({ request }) => {
        authorization = request.headers.get('Authorization')
        return HttpResponse.json(MOCK_PANEL_JOB_POSTINGS)
      }),
    )

    await getPanelJobPostingsRequest(MOCK_TOKEN)

    expect(authorization).toBe(`Bearer ${MOCK_TOKEN}`)
  })

  it('normaliza un error del servicio (T-FE-05.01)', async () => {
    server.use(
      http.get(`${API_URL}/recruiter/job-postings`, () =>
        HttpResponse.json({ code: 'service_unavailable' }, { status: 503 }),
      ),
    )

    await expect(getPanelJobPostingsRequest(MOCK_TOKEN)).rejects.toMatchObject({
      failure: { code: 'service_unavailable', status: 503 },
    })
  })

  it('normaliza una sesión caducada sin mostrar el mensaje del servidor (T-FE-05.01)', async () => {
    server.use(
      http.get(`${API_URL}/recruiter/job-postings`, () =>
        HttpResponse.json(
          { code: 'authentication_required', message: 'secreto' },
          { status: 401 },
        ),
      ),
    )

    await expect(getPanelJobPostingsRequest(MOCK_TOKEN)).rejects.toMatchObject({
      failure: { code: 'authentication_required', status: 401 },
    })
  })

  it('permite reintentar después de un fallo de red (T-FE-05.01)', async () => {
    server.use(
      http.get(`${API_URL}/recruiter/job-postings`, () => HttpResponse.error()),
    )

    await expect(getPanelJobPostingsRequest(MOCK_TOKEN)).rejects.toMatchObject({
      failure: { code: 'network', status: null },
    })

    server.resetHandlers()
    await expect(getPanelJobPostingsRequest(MOCK_TOKEN)).resolves.toEqual(
      MOCK_PANEL_JOB_POSTINGS,
    )
  })
})


describe('cliente del alta de vacante', () => {
  const python = MOCK_SKILLS.find((skill) => skill.slug === 'python')

  const payload: JobPostingCreateRequest = {
    title: 'Backend engineer',
    description: 'Buscamos una persona para construir servicios con Python.',
    level: 'semi_senior',
    modality: 'remote',
    location: null,
    requirements: [{ skillId: python?.id ?? '', kind: 'required' }],
  }

  it('crea un borrador, env�a Bearer y no incluye status (T-FE-06.05)', async () => {
    let authorization: string | null = null
    let received: unknown = null

    server.use(
      http.post(`${API_URL}/recruiter/job-postings`, async ({ request }) => {
        authorization = request.headers.get('Authorization')
        received = await request.json()

        return HttpResponse.json(
          {
            id: '20000000-0000-4000-8000-000000000001',
            ...payload,
            status: 'draft',
            requirements: [],
            createdAt: '2026-11-17T09:00:00.000Z',
            updatedAt: '2026-11-17T09:00:00.000Z',
            publishedAt: null,
            closedAt: null,
          },
          { status: 201 },
        )
      }),
    )

    const created = await createJobPostingRequest(MOCK_TOKEN, payload)

    expect(created.status).toBe('draft')
    expect(authorization).toBe(`Bearer ${MOCK_TOKEN}`)
    expect(received).not.toHaveProperty('status')
    expect(received).toEqual(payload)
  })

  it('a�ade el borrador al listado del panel (T-FE-06.05)', async () => {
    const created = await createJobPostingRequest(MOCK_TOKEN, payload)
    const postings = getMockPanelJobPostings()

    expect(created.status).toBe('draft')
    expect(postings.some((posting) => posting.id === created.id)).toBe(true)
    expect(postings.find((posting) => posting.id === created.id)?.status).toBe(
      'draft',
    )
    expect(created.requirements[0]?.skill.name).toBe('Python')
  })

  it('normaliza un 422 sin mostrar el mensaje del servidor (T-FE-06.05)', async () => {
    server.use(
      http.post(`${API_URL}/recruiter/job-postings`, () =>
        HttpResponse.json(
          {
            code: 'validation_error',
            message: 'secreto',
            fieldErrors: { title: ['missing'] },
          },
          { status: 422 },
        ),
      ),
    )

    await expect(createJobPostingRequest(MOCK_TOKEN, payload)).rejects.toMatchObject({
      failure: {
        code: 'validation_error',
        status: 422,
        fieldErrors: { title: ['missing'] },
      },
    })
  })

  it('normaliza un servicio no disponible (T-FE-06.05)', async () => {
    server.use(
      http.post(`${API_URL}/recruiter/job-postings`, () =>
        HttpResponse.json({ code: 'service_unavailable' }, { status: 503 }),
      ),
    )

    await expect(createJobPostingRequest(MOCK_TOKEN, payload)).rejects.toMatchObject({
      failure: { code: 'service_unavailable', status: 503 },
    })
  })
})

describe('cliente de edición de vacante', () => {
  const DRAFT_ID = '10000000-0000-4000-8000-000000000001'

  it('carga el detalle actual de la vacante (T-FE-07.01)', async () => {
    let authorization: string | null = null
    let requestedUrl = ''

    server.use(
      http.get(`${API_URL}/recruiter/job-postings/${DRAFT_ID}`, ({ request }) => {
        authorization = request.headers.get('Authorization')
        requestedUrl = request.url
        const detail = getMockJobPostingDetail(DRAFT_ID)
        return HttpResponse.json(detail)
      }),
    )

    const detail = await getJobPostingRequest(MOCK_TOKEN, DRAFT_ID)

    expect(detail.id).toBe(DRAFT_ID)
    expect(detail.title).toBe('Backend engineer')
    expect(authorization).toBe(`Bearer ${MOCK_TOKEN}`)
    expect(new URL(requestedUrl).pathname).toBe(
      `/api/recruiter/job-postings/${DRAFT_ID}`,
    )
  })

  it('envía solo los campos permitidos en el PATCH (T-FE-07.03)', async () => {
    let authorization: string | null = null
    let received: unknown = null
    const payload: JobPostingUpdateRequest = { title: 'Backend engineer II' }

    server.use(
      http.patch(`${API_URL}/recruiter/job-postings/${DRAFT_ID}`, async ({ request }) => {
        authorization = request.headers.get('Authorization')
        received = await request.json()
        return HttpResponse.json({
          ...(getMockJobPostingDetail(DRAFT_ID) as object),
          title: 'Backend engineer II',
        })
      }),
    )

    const updated = await updateJobPostingRequest(MOCK_TOKEN, DRAFT_ID, payload)

    expect(updated.title).toBe('Backend engineer II')
    expect(authorization).toBe(`Bearer ${MOCK_TOKEN}`)
    expect(received).toEqual(payload)
  })

  it('normaliza el 409 job_posting_not_editable (T-FE-07.04)', async () => {
    server.use(
      http.patch(`${API_URL}/recruiter/job-postings/${DRAFT_ID}`, () =>
        HttpResponse.json(
          { code: 'job_posting_not_editable', message: 'secreto' },
          { status: 409 },
        ),
      ),
    )

    await expect(
      updateJobPostingRequest(MOCK_TOKEN, DRAFT_ID, { title: 'Otro título' }),
    ).rejects.toMatchObject({
      failure: { code: 'job_posting_not_editable', status: 409 },
    })
  })
})

describe('cliente del detalle del panel', () => {
  it.each(['draft', 'published', 'closed'] as const)(
    'devuelve una vacante en estado %s (T-FE-08.01)',
    async (status) => {
      const expected = MOCK_JOB_POSTING_DETAILS.find((item) => item.status === status)
      if (!expected) throw new Error(`Falta una vacante ${status} en el mock`)

      const detail = await getJobPostingRequest(MOCK_TOKEN, expected.id)

      expect(detail.status).toBe(status)
      expect(detail.id).toBe(expected.id)
      expect(detail.requirements).toEqual(expected.requirements)
    },
  )

  it('sin sesión válida responde 401 authentication_required (T-FE-08.01)', async () => {
    const draftId = MOCK_JOB_POSTING_DETAILS[0]?.id ?? ''

    await expect(getJobPostingRequest('token-invalido', draftId)).rejects.toMatchObject({
      failure: { code: 'authentication_required', status: 401 },
    })
  })

  it('normaliza un 404 job_posting_not_found (T-FE-08.01)', async () => {
    await expect(
      getJobPostingRequest(MOCK_TOKEN, '10000000-0000-4000-8000-00000000ffff'),
    ).rejects.toMatchObject({
      failure: { code: 'job_posting_not_found', status: 404 },
    })
  })
})

describe('cliente de publicar, cerrar y eliminar', () => {
  function idWithStatus(status: 'draft' | 'published' | 'closed') {
    const posting = MOCK_JOB_POSTING_DETAILS.find((item) => item.status === status)
    if (!posting) throw new Error(`Falta una vacante ${status} en el mock`)
    return posting.id
  }

  it('publica un borrador con POST /publish y Bearer (T-FE-09.02)', async () => {
    const id = idWithStatus('draft')
    let method = ''
    let pathname = ''
    let authorization: string | null = null
    server.events.on('request:start', ({ request }) => {
      method = request.method
      pathname = new URL(request.url).pathname
      authorization = request.headers.get('Authorization')
    })

    const published = await publishJobPostingRequest(MOCK_TOKEN, id)
    server.events.removeAllListeners()

    expect(method).toBe('POST')
    expect(pathname).toBe(`/api/recruiter/job-postings/${id}/publish`)
    expect(authorization).toBe(`Bearer ${MOCK_TOKEN}`)
    expect(published.status).toBe('published')
    expect(published.publishedAt).not.toBeNull()
    expect(getMockPanelJobPostings().find((item) => item.id === id)?.status).toBe(
      'published',
    )
  })

  it('cierra una publicada con POST /close y conserva la vacante (T-FE-09.03)', async () => {
    const id = idWithStatus('published')

    const closed = await closeJobPostingRequest(MOCK_TOKEN, id)

    expect(closed.status).toBe('closed')
    expect(closed.closedAt).not.toBeNull()
    expect(getMockJobPostingDetail(id)?.status).toBe('closed')
    expect(getMockPanelJobPostings().find((item) => item.id === id)?.status).toBe('closed')
  })

  it('elimina un borrador con DELETE y 204 (T-FE-09.04)', async () => {
    const id = idWithStatus('draft')

    await expect(deleteJobPostingRequest(MOCK_TOKEN, id)).resolves.toBeUndefined()

    expect(getMockJobPostingDetail(id)).toBeUndefined()
    expect(getMockPanelJobPostings().some((item) => item.id === id)).toBe(false)
  })

  it.each([
    ['cerrar un borrador', () => closeJobPostingRequest(MOCK_TOKEN, idWithStatus('draft'))],
    ['publicar una publicada', () => publishJobPostingRequest(MOCK_TOKEN, idWithStatus('published'))],
    ['publicar una cerrada', () => publishJobPostingRequest(MOCK_TOKEN, idWithStatus('closed'))],
    ['cerrar una cerrada', () => closeJobPostingRequest(MOCK_TOKEN, idWithStatus('closed'))],
    ['eliminar una publicada', () => deleteJobPostingRequest(MOCK_TOKEN, idWithStatus('published'))],
    ['eliminar una cerrada', () => deleteJobPostingRequest(MOCK_TOKEN, idWithStatus('closed'))],
  ])('el mock rechaza %s con 409 y no cambia nada (T-FE-09.01)', async (_name, action) => {
    const before = getMockPanelJobPostings().map((item) => [item.id, item.status])

    await expect(action()).rejects.toMatchObject({
      failure: { code: 'job_posting_transition_conflict', status: 409 },
    })
    expect(getMockPanelJobPostings().map((item) => [item.id, item.status])).toEqual(before)
  })

  it('sin sesión válida responde 401 en las tres acciones (T-FE-09.01)', async () => {
    const id = idWithStatus('draft')

    for (const action of [
      publishJobPostingRequest,
      closeJobPostingRequest,
      deleteJobPostingRequest,
    ]) {
      await expect(action('token-invalido', id)).rejects.toMatchObject({
        failure: { code: 'authentication_required', status: 401 },
      })
    }
  })

  it('una vacante inexistente responde 404 (T-FE-09.01)', async () => {
    await expect(
      publishJobPostingRequest(MOCK_TOKEN, '10000000-0000-4000-8000-00000000ffff'),
    ).rejects.toMatchObject({ failure: { code: 'job_posting_not_found', status: 404 } })
  })
})
