import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'
import { API_URL } from '../../lib/api'
import { server } from '../../test/msw/server'
import {
  MOCK_APPLICATIONS,
  MOCK_PUBLISHED_JOB_OPENING_ID,
  MOCK_SKILLS,
} from '../../test/msw/state'
import {
  createApplicationRequest,
  getTrackingRequest,
  TRACKING_TOKEN_HEADER,
  type ApplicationCreateRequest,
} from './applicationApi'

const request: ApplicationCreateRequest = {
  candidateName: 'Nora Díaz',
  candidateEmail: 'nora@example.com',
  githubUsername: '',
  gitlabUsername: '',
  declaredSkillIds: [MOCK_SKILLS[0]?.id ?? ''],
  preferredLanguage: 'en',
  repoAnalysisConsent: false,
}

const CREATE_URL = `${API_URL}/v1/job-openings/:id/applications`

describe('createApplicationRequest (T-FE-20.04, CA-B-07-01)', () => {
  it('envía POST a /v1/job-openings/{id}/applications en snake_case y sin Authorization', async () => {
    let captured: { url: string; method: string; body: unknown; authorization: string | null } | null =
      null
    server.use(
      http.post(CREATE_URL, async ({ request: incoming }) => {
        captured = {
          url: incoming.url,
          method: incoming.method,
          body: await incoming.json(),
          authorization: incoming.headers.get('Authorization'),
        }
        return HttpResponse.json(
          {
            application_id: 'a-new',
            tracking_token: 'tok-new',
            job_opening: { id: MOCK_PUBLISHED_JOB_OPENING_ID, title: 'Data analyst' },
          },
          { status: 201 },
        )
      }),
    )

    await createApplicationRequest(MOCK_PUBLISHED_JOB_OPENING_ID, request)

    expect(captured).not.toBeNull()
    const sent = captured as unknown as {
      url: string
      method: string
      body: unknown
      authorization: string | null
    }
    expect(new URL(sent.url).pathname).toBe(
      `/api/v1/job-openings/${MOCK_PUBLISHED_JOB_OPENING_ID}/applications`,
    )
    expect(sent.method).toBe('POST')
    expect(sent.authorization).toBeNull()
    expect(sent.body).toEqual({
      candidate_name: 'Nora Díaz',
      candidate_email: 'nora@example.com',
      github_username: null,
      gitlab_username: null,
      declared_skill_ids: [MOCK_SKILLS[0]?.id],
      preferred_language: 'en',
      repo_analysis_consent: false,
    })
  })

  it('un 201 devuelve la postulación con nombres de dominio', async () => {
    const created = await createApplicationRequest(MOCK_PUBLISHED_JOB_OPENING_ID, request)

    expect(created.applicationId).toEqual(expect.any(String))
    expect(created.trackingToken).not.toBe('')
    expect(created.jobOpening).toEqual({ id: MOCK_PUBLISHED_JOB_OPENING_ID, title: 'Data analyst' })
  })

  it('un 422 devuelve ApiFailure con fieldErrors en nombres de dominio', async () => {
    await expect(
      createApplicationRequest(MOCK_PUBLISHED_JOB_OPENING_ID, { ...request, candidateName: '' }),
    ).rejects.toMatchObject({
      failure: {
        code: 'validation_error',
        status: 422,
        fieldErrors: { candidateName: ['string_too_short'] },
      },
    })
  })
})

describe('getTrackingRequest (T-FE-20.06, CA-B-08-01)', () => {
  const seeded = MOCK_APPLICATIONS[0]

  it('envía el token en X-Tracking-Token y nunca en la URL', async () => {
    let url = ''
    let header: string | null = null
    let authorization: string | null = 'sin leer'
    server.use(
      http.get(`${API_URL}/v1/applications/tracking`, ({ request: incoming }) => {
        url = incoming.url
        header = incoming.headers.get(TRACKING_TOKEN_HEADER)
        authorization = incoming.headers.get('Authorization')
        return HttpResponse.json({
          job_opening: { id: 'j-1', title: 'Data analyst', status: 'published' },
          applied_at: '2026-11-18T09:00:00Z',
          stage: 'received',
          declared_skills: [],
        })
      }),
    )

    await getTrackingRequest('secret-token-123')

    expect(TRACKING_TOKEN_HEADER).toBe('X-Tracking-Token')
    expect(header).toBe('secret-token-123')
    expect(url).not.toContain('secret-token-123')
    expect(new URL(url).search).toBe('')
    expect(authorization).toBeNull()
  })

  it('con un token válido devuelve la vacante, la fecha, la etapa visible y las habilidades', async () => {
    const tracking = await getTrackingRequest(seeded?.trackingToken ?? '')

    expect(tracking.jobOpening.id).toBe(seeded?.jobOpeningId)
    expect(tracking.appliedAt).toBe(seeded?.createdAt)
    expect(tracking.stage).toBe('received')
    expect(tracking.declaredSkills.length).toBeGreaterThan(0)
  })

  it('con un token desconocido devuelve application_not_found', async () => {
    await expect(getTrackingRequest('no-existe')).rejects.toMatchObject({
      failure: { code: 'application_not_found', status: 404 },
    })
  })
})
