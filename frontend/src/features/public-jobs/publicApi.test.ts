import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'
import { API_URL } from '../../lib/api'
import { server } from '../../test/msw/server'
import {
  MOCK_PANEL_JOB_POSTINGS,
  MOCK_SKILLS,
  transitionMockJobPosting,
} from '../../test/msw/state'
import {
  DEFAULT_PAGE_SIZE,
  getPublicJobPostingRequest,
  getPublicJobPostingsRequest,
  MAX_PAGE_SIZE,
  type PublicJobPostingPage,
} from './publicApi'

function captureRequests() {
  const urls: URL[] = []
  const headers: Headers[] = []
  server.events.on('request:start', ({ request }) => {
    if (new URL(request.url).pathname.endsWith('/public/job-postings')) {
      urls.push(new URL(request.url))
      headers.push(request.headers)
    }
  })
  return { urls, headers }
}

function skillId(slug: string) {
  const skill = MOCK_SKILLS.find((item) => item.slug === slug)
  if (!skill) throw new Error(`Falta la habilidad ${slug}`)
  return skill.id
}

function postingId(status: 'draft' | 'published' | 'closed') {
  const posting = MOCK_PANEL_JOB_POSTINGS.find((item) => item.status === status)
  if (!posting) throw new Error(`Falta una vacante ${status}`)
  return posting.id
}

describe('cliente del listado público (T-FE-10.01, CA-05-02, CA-05-03)', () => {
  it('pide la primera página con 20 por defecto y sin sesión', async () => {
    const { urls, headers } = captureRequests()

    await getPublicJobPostingsRequest()
    server.events.removeAllListeners()

    expect(DEFAULT_PAGE_SIZE).toBe(20)
    expect(urls[0]?.searchParams.get('page')).toBe('1')
    expect(urls[0]?.searchParams.get('page_size')).toBe('20')
    expect(urls[0]?.searchParams.has('level')).toBe(false)
    expect(urls[0]?.searchParams.has('skill_id')).toBe(false)
    expect(headers[0]?.get('Authorization')).toBeNull()
  })

  it('envía page, page_size y los filtros indicados', async () => {
    const { urls } = captureRequests()

    await getPublicJobPostingsRequest({
      page: 3,
      pageSize: 10,
      level: 'junior',
      skillId: skillId('docker'),
    })
    server.events.removeAllListeners()

    expect(Object.fromEntries(urls[0]?.searchParams ?? [])).toEqual({
      page: '3',
      page_size: '10',
      level: 'junior',
      skill_id: skillId('docker'),
    })
  })

  it('nunca pide más de 50 por página ni menos de 1', async () => {
    const { urls } = captureRequests()

    await getPublicJobPostingsRequest({ pageSize: 500 })
    await getPublicJobPostingsRequest({ pageSize: 0, page: 0 })
    server.events.removeAllListeners()

    expect(MAX_PAGE_SIZE).toBe(50)
    expect(urls[0]?.searchParams.get('page_size')).toBe('50')
    expect(urls[1]?.searchParams.get('page_size')).toBe('1')
    expect(urls[1]?.searchParams.get('page')).toBe('1')
  })

  it('preserva el orden del servidor sin reordenar', async () => {
    const body: PublicJobPostingPage = {
      items: [
        { ...MOCK_PANEL_JOB_POSTINGS[1]!, id: 'b', publishedAt: '2026-01-01T00:00:00.000Z' },
        { ...MOCK_PANEL_JOB_POSTINGS[1]!, id: 'c', publishedAt: '2026-09-01T00:00:00.000Z' },
        { ...MOCK_PANEL_JOB_POSTINGS[1]!, id: 'a', publishedAt: '2026-05-01T00:00:00.000Z' },
      ],
      page: 1,
      pageSize: 20,
      total: 3,
    }
    server.use(http.get(`${API_URL}/public/job-postings`, () => HttpResponse.json(body)))

    const page = await getPublicJobPostingsRequest()

    expect(page.items.map((item) => item.id)).toEqual(['b', 'c', 'a'])
    expect(page.total).toBe(3)
  })

  it('normaliza un 503 service_unavailable', async () => {
    server.use(
      http.get(`${API_URL}/public/job-postings`, () =>
        HttpResponse.json({ code: 'service_unavailable', message: 'x' }, { status: 503 }),
      ),
    )

    await expect(getPublicJobPostingsRequest()).rejects.toMatchObject({
      failure: { code: 'service_unavailable', status: 503 },
    })
  })
})

describe('mock del listado público (CA-05-01, CA-05-02, CA-05-07)', () => {
  it('solo devuelve publicadas, nunca borradores ni cerradas', async () => {
    const page = await getPublicJobPostingsRequest()

    expect(page.items.map((item) => item.status)).toEqual(['published'])
    expect(page.items.map((item) => item.id)).not.toContain(postingId('draft'))
    expect(page.items.map((item) => item.id)).not.toContain(postingId('closed'))
    expect(page.total).toBe(1)
  })

  it('una vacante recién publicada aparece la primera (CA-04-02)', async () => {
    transitionMockJobPosting(postingId('draft'), 'published')

    const page = await getPublicJobPostingsRequest()

    expect(page.items[0]?.id).toBe(postingId('draft'))
    expect(page.total).toBe(2)
  })

  it('pagina con page y page_size', async () => {
    transitionMockJobPosting(postingId('draft'), 'published')

    const first = await getPublicJobPostingsRequest({ page: 1, pageSize: 1 })
    const second = await getPublicJobPostingsRequest({ page: 2, pageSize: 1 })

    expect(first.items).toHaveLength(1)
    expect(second.items).toHaveLength(1)
    expect(first.items[0]?.id).not.toBe(second.items[0]?.id)
    expect(second).toMatchObject({ page: 2, pageSize: 1, total: 2 })
  })

  it('filtra por nivel', async () => {
    const junior = await getPublicJobPostingsRequest({ level: 'junior' })
    const senior = await getPublicJobPostingsRequest({ level: 'senior' })

    expect(junior.total).toBe(1)
    expect(senior.total).toBe(0)
  })

  it('el filtro por habilidad busca también en los requisitos deseables', async () => {
    // En «Data analyst», PostgreSQL es obligatoria y Docker solo deseable.
    const byRequired = await getPublicJobPostingsRequest({ skillId: skillId('postgresql') })
    const byPreferred = await getPublicJobPostingsRequest({ skillId: skillId('docker') })
    const byAbsent = await getPublicJobPostingsRequest({ skillId: skillId('aws') })

    expect(byRequired.total).toBe(1)
    expect(byPreferred.total).toBe(1)
    expect(byAbsent.total).toBe(0)
  })
})

describe('cliente del detalle público (T-FE-11.01, CA-06-03)', () => {
  it.each(['published', 'closed'] as const)(
    'devuelve el detalle de una vacante %s sin enviar sesión',
    async (status) => {
      const { headers } = captureDetailRequests()

      const detail = await getPublicJobPostingRequest(postingId(status))
      server.events.removeAllListeners()

      expect(detail.id).toBe(postingId(status))
      expect(detail.status).toBe(status)
      expect(detail.requirements.length).toBeGreaterThan(0)
      expect(headers[0]?.get('Authorization')).toBeNull()
    },
  )

  it('un borrador responde 404 job_posting_not_found, como si no existiera', async () => {
    await expect(getPublicJobPostingRequest(postingId('draft'))).rejects.toMatchObject({
      failure: { code: 'job_posting_not_found', status: 404 },
    })
  })

  it('una vacante inexistente responde 404 job_posting_not_found', async () => {
    await expect(
      getPublicJobPostingRequest('10000000-0000-4000-8000-00000000ffff'),
    ).rejects.toMatchObject({ failure: { code: 'job_posting_not_found', status: 404 } })
  })

  it('codifica el id en la ruta', async () => {
    const { urls } = captureDetailRequests()

    await getPublicJobPostingRequest('a/b?c').catch(() => undefined)
    server.events.removeAllListeners()

    expect(urls[0]?.pathname).toBe('/api/public/job-postings/a%2Fb%3Fc')
  })
})

function captureDetailRequests() {
  const urls: URL[] = []
  const headers: Headers[] = []
  server.events.on('request:start', ({ request }) => {
    const url = new URL(request.url)
    if (/\/public\/job-postings\/[^/]+$/.test(url.pathname)) {
      urls.push(url)
      headers.push(request.headers)
    }
  })
  return { urls, headers }
}
