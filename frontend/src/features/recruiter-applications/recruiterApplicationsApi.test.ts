import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'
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
  rejectRequest,
  relaunchAnalysisRequest,
} from './recruiterApplicationsApi'

const LIST_URL = `${API_URL}/v1/recruiter/job-openings/:id/applications`

function seeded(stage: string) {
  const application = MOCK_APPLICATIONS.find((item) => item.stage === stage)
  if (!application) throw new Error(`Falta una postulación ${stage} en el mock`)
  return application
}

describe('listApplicationsRequest (T-FE-20.07, CA-B-09-01, CA-B-09-02)', () => {
  it('sin filtro pide page y page_size, sin ?stage=, y con Bearer', async () => {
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

    expect(params).toEqual({ page: '2', page_size: String(APPLICATIONS_PAGE_SIZE), stage: 'interview' })
  })

  it('devuelve las postulaciones en el orden de la API, más recientes primero', async () => {
    const page = await listApplicationsRequest(MOCK_TOKEN, MOCK_PUBLISHED_JOB_OPENING_ID)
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
