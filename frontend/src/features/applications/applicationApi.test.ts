import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'
import { API_URL } from '../../lib/api'
import { server } from '../../test/msw/server'
import {
  MOCK_APPLICATIONS,
  MOCK_CODE_HOST_USERNAMES,
  MOCK_PUBLISHED_JOB_OPENING_ID,
  MOCK_SKILLS,
} from '../../test/msw/state'
import {
  createApplicationRequest,
  getTrackingRequest,
  TRACKING_TOKEN_HEADER,
  verifyOwnershipRequest,
  type ApplicationCreateRequest,
} from './applicationApi'

const request: ApplicationCreateRequest = {
  candidateName: 'Nora Díaz',
  candidateEmail: 'nora@example.com',
  githubUsername: '',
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
          analysis_status: 'pending',
          analysis_error: null,
          ownership_challenge_code: null,
          verified_profile: { accounts: [], detected_skills: [], declared_only_skills: [] },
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

describe('verifyOwnershipRequest (T-FE-37, RF-F1-06)', () => {
  const seeded = MOCK_APPLICATIONS[0]

  it('envía POST con X-Tracking-Token, sin Authorization y sin el token en la URL', async () => {
    let url = ''
    let method = ''
    let header: string | null = null
    let authorization: string | null = 'sin leer'
    server.use(
      http.post(
        `${API_URL}/v1/applications/tracking/ownership-verification`,
        ({ request: incoming }) => {
          url = incoming.url
          method = incoming.method
          header = incoming.headers.get(TRACKING_TOKEN_HEADER)
          authorization = incoming.headers.get('Authorization')
          return HttpResponse.json({
            job_opening: { id: 'j-1', title: 'Data analyst', status: 'published' },
            applied_at: '2026-11-18T09:00:00Z',
            stage: 'received',
            declared_skills: [],
            analysis_status: 'pending',
            analysis_error: null,
            ownership_challenge_code: '7f3a-9c0d-a2',
            verified_profile: { account: null, detected_skills: [], declared_only_skills: [] },
            ownership_check: null,
          })
        },
      ),
    )

    await verifyOwnershipRequest('secret-token-123')

    expect(method).toBe('POST')
    expect(header).toBe('secret-token-123')
    expect(url).not.toContain('secret-token-123')
    expect(new URL(url).search).toBe('')
    expect(authorization).toBeNull()
  })

  it('devuelve el resultado de la comprobación y el perfil actualizado', async () => {
    const response = await verifyOwnershipRequest(seeded?.trackingToken ?? '')

    expect(response.ownershipCheck).toEqual({ result: 'code_not_found' })
    expect(response.ownershipChallengeCode).toBe('7f3a-9c0d-a2')
    expect(response.verifiedProfile.account?.ownershipStatus).toBe('not_verified')
  })

  it('marca la cuenta como verificada si la bio contiene el código', async () => {
    const created = await createApplicationRequest(MOCK_PUBLISHED_JOB_OPENING_ID, {
      ...request,
      githubUsername: MOCK_CODE_HOST_USERNAMES.verified,
      repoAnalysisConsent: true,
    })

    const response = await verifyOwnershipRequest(created.trackingToken)

    expect(response.ownershipCheck).toEqual({ result: 'verified' })
    expect(response.verifiedProfile.account).toEqual({ ownershipStatus: 'verified' })
  })

  it('sin cuentas responde 409 application_has_no_accounts', async () => {
    const noAccounts = MOCK_APPLICATIONS.find((item) => item.verifiedProfile.account === null)

    await expect(verifyOwnershipRequest(noAccounts?.trackingToken ?? '')).rejects.toMatchObject({
      failure: { code: 'application_has_no_accounts', status: 409 },
    })
  })

  it('tras cinco comprobaciones responde 429 too_many_ownership_checks', async () => {
    const token = seeded?.trackingToken ?? ''

    for (let attempt = 0; attempt < 5; attempt += 1) {
      await expect(verifyOwnershipRequest(token)).resolves.toBeDefined()
    }

    await expect(verifyOwnershipRequest(token)).rejects.toMatchObject({
      failure: { code: 'too_many_ownership_checks', status: 429 },
    })
  })

  it('con la cuenta ya verificada no llama a GitHub: ownershipCheck es null y no hay 429', async () => {
    const created = await createApplicationRequest(MOCK_PUBLISHED_JOB_OPENING_ID, {
      ...request,
      githubUsername: MOCK_CODE_HOST_USERNAMES.verified,
      repoAnalysisConsent: true,
    })

    await verifyOwnershipRequest(created.trackingToken)
    for (let attempt = 0; attempt < 6; attempt += 1) {
      const response = await verifyOwnershipRequest(created.trackingToken)
      expect(response.ownershipCheck).toBeNull()
      expect(response.verifiedProfile.account?.ownershipStatus).toBe('verified')
    }
  })

  it('con un token desconocido responde 404', async () => {
    await expect(verifyOwnershipRequest('no-existe')).rejects.toMatchObject({
      failure: { code: 'application_not_found', status: 404 },
    })
  })
})
