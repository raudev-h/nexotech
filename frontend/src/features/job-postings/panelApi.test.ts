import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'
import { API_URL } from '../../lib/api'
import { server } from '../../test/msw/server'
import {
  getMockJobPostingDetail,
  getMockPanelJobPostings,
  MOCK_PANEL_JOB_POSTINGS,
  MOCK_SKILLS,
  MOCK_TOKEN,
} from '../../test/msw/state'
import {
  createJobPostingRequest,
  getJobPostingRequest,
  getPanelJobPostingsRequest,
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
