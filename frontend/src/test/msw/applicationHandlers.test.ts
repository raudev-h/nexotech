import { describe, expect, it } from 'vitest'
import type { ApiComponents as components } from '../../lib/api/pendingContract'
import { API_URL } from '../../lib/api'
import {
  addMockApplication,
  addMockJobPostingDetail,
  getMockApplication,
  getMockApplicationsOf,
  MOCK_APPLICATIONS,
  MOCK_CODE_HOST_USERNAMES,
  MOCK_JOB_POSTING_DETAILS,
  MOCK_PUBLISHED_JOB_OPENING_ID,
  MOCK_TOKEN,
  MOCK_FEEDBACK_DRAFT_TEXT,
  MOCK_FEEDBACK_OVERDUE_DAYS,
  MOCK_FEEDBACK_TEMPLATE_TEXT,
  MOCK_PUBLISHED_FEEDBACK_APPLICATION,
  getMockFeedbackScenario,
  isMockFeedbackOverdue,
  resetMockApplications,
  setMockFeedbackScenario,
  type MockApplication,
} from './state'
import { FIT_A, FIT_B, FIT_C } from './fitFixtures'

/**
 * Handlers MSW de 002 alineados con el backend real (T-FE-27.04). Las
 * respuestas se tipan con `types.gen.ts` y `pendingContract.ts` (003 v0.4), así que un cambio del contrato rompe
 * el build de estos tests. El orden de comprobaciones y los motivos de
 * `fields` siguen `backend/app/services/applications.py` y sus tests.
 */

type Schemas = components['schemas']
type ErrorResponse = Schemas['ErrorResponse']

const PUBLISHED = MOCK_PUBLISHED_JOB_OPENING_ID
const PYTHON_ID = '00000000-0000-4000-8000-000000000001'
const UNKNOWN_ID = '99999999-0000-4000-8000-000000000000'

function applicationBody(
  overrides: Partial<Schemas['ApplicationCreate']> = {},
): Schemas['ApplicationCreate'] {
  return {
    candidate_name: 'Nora Díaz',
    candidate_email: 'nora@example.com',
    github_username: null,
    declared_skill_ids: [PYTHON_ID],
    preferred_language: 'es',
    repo_analysis_consent: false,
    ...overrides,
  }
}

function apply(body: unknown, jobOpeningId = PUBLISHED) {
  return fetch(`${API_URL}/v1/job-openings/${jobOpeningId}/applications`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
}

function track(token?: string) {
  return fetch(`${API_URL}/v1/applications/tracking`, {
    headers: token === undefined ? {} : { 'X-Tracking-Token': token },
  })
}

function verifyOwnership(token?: string) {
  return fetch(`${API_URL}/v1/applications/tracking/ownership-verification`, {
    method: 'POST',
    headers: token === undefined ? {} : { 'X-Tracking-Token': token },
  })
}

function relaunch(applicationId: string, token: string | null = MOCK_TOKEN) {
  return fetch(`${API_URL}/v1/recruiter/applications/${applicationId}/analysis`, {
    method: 'POST',
    headers: token === null ? {} : { Authorization: `Bearer ${token}` },
  })
}

function recruiterPost(path: string, body: unknown) {
  return fetch(`${API_URL}/v1/recruiter/applications/${path}`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${MOCK_TOKEN}`, 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
}

async function errorOf(response: Response): Promise<ErrorResponse> {
  return (await response.json()) as ErrorResponse
}

function seeded(stage: Schemas['ApplicationStage']) {
  const application = MOCK_APPLICATIONS.find((item) => item.stage === stage)
  if (!application) throw new Error(`Falta una postulación ${stage} en el mock`)
  return application
}

describe('handlers MSW: crear postulación (T-FE-20.05)', () => {
  it('crea la postulación en memoria con un token sintético y sin sesión', async () => {
    const before = getMockApplicationsOf(PUBLISHED).length
    const response = await apply(applicationBody())

    expect(response.status).toBe(201)
    expect(response.headers.get('Cache-Control')).toBe('no-store')
    const created = (await response.json()) as Schemas['ApplicationCreated']
    expect(created.tracking_token.length).toBeGreaterThanOrEqual(32)
    expect(created.job_opening).toEqual({ id: PUBLISHED, title: 'Data analyst' })
    expect(created.ownership_challenge_code).toBeNull()
    expect(getMockApplicationsOf(PUBLISHED)).toHaveLength(before + 1)
    expect(getMockApplication(created.application_id)).toMatchObject({
      stage: 'received',
      candidateEmail: 'nora@example.com',
      analysisStatus: 'not_applicable',
    })

    expect((await track(created.tracking_token)).status).toBe(200)
  })

  it('con cuenta genera un código de propiedad y deja el análisis pending', async () => {
    const response = await apply(
      applicationBody({ github_username: 'nora-dev', repo_analysis_consent: true }),
    )
    const created = (await response.json()) as Schemas['ApplicationCreated']

    expect(created.ownership_challenge_code).toMatch(/^[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{2}$/)
    expect(getMockApplication(created.application_id)).toMatchObject({
      analysisStatus: 'pending',
      verifiedProfile: {
        account: { username: 'nora-dev', ownershipStatus: 'not_verified' },
      },
    })
  })

  it('responde 409 application_already_exists con un email repetido, sin distinguir mayúsculas', async () => {
    expect((await apply(applicationBody())).status).toBe(201)

    const again = await apply(applicationBody({ candidate_email: '  NORA@example.com ' }))

    expect(again.status).toBe(409)
    expect((await errorOf(again)).code).toBe('application_already_exists')
  })

  it('un email de una postulación sembrada también es repetido', async () => {
    const existing = MOCK_APPLICATIONS.find((item) => item.jobOpeningId === PUBLISHED)
    const response = await apply(applicationBody({ candidate_email: existing?.candidateEmail }))

    expect(response.status).toBe(409)
  })

  it('una vacante en borrador o inexistente da 404 y una cerrada 409', async () => {
    const draft = MOCK_JOB_POSTING_DETAILS.find((item) => item.status === 'draft')
    const closed = MOCK_JOB_POSTING_DETAILS.find((item) => item.status === 'closed')

    expect((await errorOf(await apply(applicationBody(), draft?.id))).code).toBe(
      'job_opening_not_found',
    )
    expect((await errorOf(await apply(applicationBody(), UNKNOWN_ID))).code).toBe(
      'job_opening_not_found',
    )
    const response = await apply(applicationBody(), closed?.id)
    expect(response.status).toBe(409)
    expect((await errorOf(response)).code).toBe('job_opening_not_accepting_applications')
  })

  it('valida el cuerpo con 422 validation_error y fields', async () => {
    const response = await apply(applicationBody({ candidate_name: '  ', candidate_email: 'x' }))

    expect(response.status).toBe(422)
    expect(await errorOf(response)).toMatchObject({
      code: 'validation_error',
      fields: {
        candidate_name: ['string_too_short'],
        candidate_email: ['value_error'],
      },
    })
  })

  it('sin cuentas ni habilidades da application_requires_evidence_source', async () => {
    const response = await apply(applicationBody({ declared_skill_ids: [] }))

    expect(response.status).toBe(422)
    expect((await errorOf(response)).code).toBe('application_requires_evidence_source')
  })

  it('con cuenta y sin consentimiento da repo_analysis_consent_required', async () => {
    const response = await apply(applicationBody({ github_username: 'nora-dev' }))

    expect(response.status).toBe(422)
    expect((await errorOf(response)).code).toBe('repo_analysis_consent_required')
  })

  it('las habilidades desconocidas, repetidas o de más dan invalid_declared_skills con todos los motivos', async () => {
    const unknown = '99999999-0000-4000-8000-000000000001'
    const response = await apply(
      applicationBody({ declared_skill_ids: [PYTHON_ID, PYTHON_ID, unknown] }),
    )

    expect(response.status).toBe(422)
    const body = await errorOf(response)
    expect(body.code).toBe('invalid_declared_skills')
    expect([...(body.fields?.declared_skill_ids ?? [])].sort()).toEqual([
      'duplicate_skill',
      'unknown_skill',
    ])
    expect(body.fields?.unknown_skill_ids).toEqual([unknown])

    const tooMany = await apply(
      applicationBody({ declared_skill_ids: Array.from({ length: 16 }, () => PYTHON_ID) }),
    )
    // Como el backend: con más de 15 no se consulta el catálogo, pero las
    // repetidas sí se cuentan (T-FE-27.04).
    const tooManyBody = await errorOf(tooMany)
    expect(tooManyBody.fields?.declared_skill_ids).toEqual([
      'too_many_declared_skills',
      'duplicate_skill',
    ])
    expect(tooManyBody.fields?.unknown_skill_ids).toBeUndefined()
  })

  it('una cuenta inválida da invalid_code_host_accounts con su motivo en github_username', async () => {
    const response = await apply(
      applicationBody({
        github_username: MOCK_CODE_HOST_USERNAMES.organization,
        repo_analysis_consent: true,
      }),
    )

    expect(response.status).toBe(422)
    expect(await errorOf(response)).toEqual({
      code: 'invalid_code_host_accounts',
      message: expect.any(String),
      fields: { github_username: ['account_is_organization'] },
    })

    const notFound = await apply(
      applicationBody({
        github_username: MOCK_CODE_HOST_USERNAMES.userNotFound,
        repo_analysis_consent: true,
      }),
    )
    expect((await errorOf(notFound)).fields).toEqual({ github_username: ['user_not_found'] })
  })

  it('T-FE-27.04 gitlab_username es un campo desconocido: 422 validation_error con extra_forbidden', async () => {
    const response = await apply({ ...applicationBody(), gitlab_username: 'nora.gl' })

    expect(response.status).toBe(422)
    expect(await errorOf(response)).toMatchObject({
      code: 'validation_error',
      fields: { gitlab_username: ['extra_forbidden'] },
    })
    expect(
      getMockApplicationsOf(PUBLISHED).some((item) => item.candidateEmail === 'nora@example.com'),
    ).toBe(false)
  })

  it('T-FE-27.04 HTML en el nombre da 422 html_not_allowed antes de mirar la vacante', async () => {
    const response = await apply(applicationBody({ candidate_name: 'Nora <b>Díaz</b>' }), UNKNOWN_ID)

    expect(response.status).toBe(422)
    expect(await errorOf(response)).toMatchObject({
      code: 'html_not_allowed',
      fields: { candidate_name: ['html_not_allowed'] },
    })
  })

  it('T-FE-27.04 el usuario de GitHub no se recorta: con espacios es string_pattern_mismatch', async () => {
    const response = await apply(
      applicationBody({ github_username: ' nora-dev ', repo_analysis_consent: true }),
    )

    expect(await errorOf(response)).toMatchObject({
      code: 'validation_error',
      fields: { github_username: ['string_pattern_mismatch'] },
    })
  })

  it('T-FE-27.04 un usuario de GitHub vacío cuenta como sin cuenta, igual que null', async () => {
    const response = await apply(applicationBody({ github_username: '' }))

    expect(response.status).toBe(201)
  })

  it('spec 003 §11.3 el 201 lleva el código de verificación con cuenta y null sin ella', async () => {
    const withAccount = (await (
      await apply(applicationBody({ github_username: 'nora-dev', repo_analysis_consent: true }))
    ).json()) as Schemas['ApplicationCreated']
    const without = (await (
      await apply(
        applicationBody({
          github_username: null,
          repo_analysis_consent: false,
          candidate_email: 'sin-cuenta@example.com',
        }),
      )
    ).json()) as Schemas['ApplicationCreated']

    expect(withAccount.ownership_challenge_code).toMatch(/^[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{2}$/)
    expect(without.ownership_challenge_code).toBeNull()
    const tracking = (await (await track(withAccount.tracking_token)).json()) as Schemas['ApplicationTracking']
    expect(tracking.ownership_challenge_code).toBe(withAccount.ownership_challenge_code)
  })

  it('T-FE-27.04 la postulación guarda solo la cuenta de GitHub y el consentimiento', async () => {
    const response = await apply(
      applicationBody({ github_username: 'nora-dev', repo_analysis_consent: true }),
    )
    const created = (await response.json()) as Schemas['ApplicationCreated']
    const detail = await fetch(`${API_URL}/v1/recruiter/applications/${created.application_id}`, {
      headers: { Authorization: `Bearer ${MOCK_TOKEN}` },
    })
    const body = (await detail.json()) as Schemas['ApplicationDetail']

    expect(body).toMatchObject({ github_username: 'nora-dev', repo_analysis_consent: true })
    expect(Object.keys(body)).not.toContain('gitlab_username')
  })

  it('si solo falla la disponibilidad responde 503 code_host_unavailable', async () => {
    const response = await apply(
      applicationBody({
        github_username: MOCK_CODE_HOST_USERNAMES.unavailable,
        repo_analysis_consent: true,
      }),
    )

    expect(response.status).toBe(503)
    expect(await errorOf(response)).toMatchObject({
      code: 'code_host_unavailable',
      fields: { github_username: ['unavailable'] },
    })
  })
})

describe('handlers MSW: seguimiento (T-FE-20.06)', () => {
  it('sin cabecera, vacía o con un token desconocido responde siempre 404 application_not_found', async () => {
    for (const token of [undefined, '', 'no-existe']) {
      const response = await track(token)
      expect(response.status).toBe(404)
      expect((await errorOf(response)).code).toBe('application_not_found')
    }
  })

  it('devuelve la etapa visible: interview, offer y un descarte se ven como in_review (H-05)', async () => {
    for (const [stage, visible] of [
      ['received', 'received'],
      ['in_review', 'in_review'],
      ['interview', 'in_review'],
      ['offer', 'in_review'],
      ['rejected', 'in_review'],
    ] as const) {
      const response = await track(seeded(stage).trackingToken)
      const body = (await response.json()) as Schemas['ApplicationTracking']

      expect(response.headers.get('Cache-Control')).toBe('no-store')
      expect(body.stage, stage).toBe(visible)
      // Spec 003 §11.3: el seguimiento añade análisis, código y perfil verificado.
      expect(Object.keys(body).sort()).toEqual([
        'analysis_error',
        'analysis_status',
        'applied_at',
        'declared_skills',
        // F6 · `null` hasta publicar (RF-F6-04.3).
        'feedback',
        'job_opening',
        'ownership_challenge_code',
        'stage',
        'verified_profile',
      ])
      expect(body.feedback, stage).toBeNull()
    }
  })
})

describe('handlers MSW: verificación de propiedad (T-FE-36, RF-F1-06)', () => {
  it('sin cabecera o con un token desconocido responde 404 application_not_found', async () => {
    for (const token of [undefined, '', 'no-existe']) {
      const response = await verifyOwnership(token)
      expect(response.status).toBe(404)
      expect((await errorOf(response)).code).toBe('application_not_found')
    }
  })

  it('sin cuenta responde 409 application_has_no_accounts', async () => {
    const withoutAccounts = MOCK_APPLICATIONS.find((item) => item.verifiedProfile.account === null)
    const response = await verifyOwnership(withoutAccounts?.trackingToken)

    expect(response.status).toBe(409)
    expect((await errorOf(response)).code).toBe('application_has_no_accounts')
  })

  it('guarda la cuenta verificada y devuelve ownership_check', async () => {
    const created = (await (
      await apply(
        applicationBody({
          github_username: MOCK_CODE_HOST_USERNAMES.verified,
          repo_analysis_consent: true,
        }),
      )
    ).json()) as Schemas['ApplicationCreated']

    const response = await verifyOwnership(created.tracking_token)
    const body = (await response.json()) as Schemas['OwnershipVerificationResponse']

    expect(response.status).toBe(200)
    expect(response.headers.get('Cache-Control')).toBe('no-store')
    expect(body.ownership_check).toEqual({ result: 'verified' })
    expect(body.verified_profile?.account).toEqual({ ownership_status: 'verified' })
    expect(
      getMockApplication(created.application_id)?.verifiedProfile.account?.ownershipStatus,
    ).toBe('verified')
  })

  it('con la cuenta ya verificada ownership_check es null y verificar seis veces no da 429', async () => {
    const created = (await (
      await apply(
        applicationBody({
          github_username: MOCK_CODE_HOST_USERNAMES.verified,
          repo_analysis_consent: true,
        }),
      )
    ).json()) as Schemas['ApplicationCreated']
    expect((await verifyOwnership(created.tracking_token)).status).toBe(200)

    for (let attempt = 0; attempt < 6; attempt += 1) {
      const response = await verifyOwnership(created.tracking_token)
      const body = (await response.json()) as Schemas['OwnershipVerificationResponse']

      expect(response.status).toBe(200)
      expect(body.ownership_check).toBeNull()
      expect(body.verified_profile?.account).toEqual({ ownership_status: 'verified' })
    }
  })

  it('code_not_found deja la cuenta not_verified', async () => {
    const created = (await (
      await apply(applicationBody({ github_username: 'nora-dev', repo_analysis_consent: true }))
    ).json()) as Schemas['ApplicationCreated']

    const response = await verifyOwnership(created.tracking_token)
    const body = (await response.json()) as Schemas['OwnershipVerificationResponse']

    expect(response.status).toBe(200)
    expect(body.ownership_check).toEqual({ result: 'code_not_found' })
    expect(body.verified_profile?.account).toEqual({ ownership_status: 'not_verified' })
  })

  it('si GitHub no está disponible responde 503', async () => {
    const now = new Date().toISOString()
    const unavailable: MockApplication = {
      id: crypto.randomUUID(),
      jobOpeningId: PUBLISHED,
      candidateName: 'Host Down',
      candidateEmail: 'host-down@example.com',
      githubUsername: MOCK_CODE_HOST_USERNAMES.unavailable,
      repoAnalysisConsent: true,
      preferredLanguage: 'es',
      stage: 'received',
      declaredSkillIds: [],
      rejectionReasons: [],
      rejectionInternalNote: null,
      createdAt: now,
      updatedAt: now,
      trackingToken: 'mock-tracking-host-down',
      ownershipChallengeCode: 'd00d-0000-00',
      analysisStatus: 'pending',
      analysisError: null,
      analysisFinishedAt: null,
      verifiedProfile: {
        account: {
          username: MOCK_CODE_HOST_USERNAMES.unavailable,
          ownershipStatus: 'not_verified',
          ownershipVerifiedAt: null,
        },
        detectedSkills: [],
        declaredOnlySkills: [],
      },
      fit: null,
      rejectedAt: null,
      feedback: null,
    }
    addMockApplication(unavailable)

    const response = await verifyOwnership(unavailable.trackingToken)

    expect(response.status).toBe(503)
    expect((await errorOf(response)).code).toBe('code_host_unavailable')
  })

  it('tras cinco comprobaciones responde 429 too_many_ownership_checks', async () => {
    const token = MOCK_APPLICATIONS[0]?.trackingToken

    for (let attempt = 0; attempt < 5; attempt += 1) {
      expect((await verifyOwnership(token)).status).toBe(200)
    }

    const response = await verifyOwnership(token)
    expect(response.status).toBe(429)
    expect((await errorOf(response)).code).toBe('too_many_ownership_checks')
  })
})

describe('handlers MSW: relanzar análisis (T-FE-36, CA-F1-01-12)', () => {
  it('sin Bearer responde 401', async () => {
    const response = await relaunch(seeded('offer').id, null)
    expect(response.status).toBe(401)
  })

  it('un análisis failed pasa a running con 202', async () => {
    const failed = MOCK_APPLICATIONS.find((item) => item.analysisStatus === 'failed')
    if (!failed) throw new Error('Falta una postulación failed en el mock')

    const response = await relaunch(failed.id)
    const body = (await response.json()) as Schemas['ApplicationDetail']

    expect(response.status).toBe(202)
    expect(body.analysis_status).toBe('running')
    expect(body.analysis_error).toBeNull()
    expect(body.analysis_finished_at).toBeNull()
    expect(getMockApplication(failed.id)?.analysisStatus).toBe('running')
  })

  it('si el análisis no está failed responde 409 analysis_not_relaunchable', async () => {
    const completed = MOCK_APPLICATIONS.find((item) => item.analysisStatus === 'completed')
    const response = await relaunch(completed?.id ?? '')

    expect(response.status).toBe(409)
    expect((await errorOf(response)).code).toBe('analysis_not_relaunchable')
  })

  it('un id desconocido responde 404', async () => {
    const response = await relaunch(UNKNOWN_ID)

    expect(response.status).toBe(404)
    expect((await errorOf(response)).code).toBe('application_not_found')
  })
})

describe('handlers MSW: panel de postulaciones (T-FE-20.07, T-FE-20.08)', () => {
  it('las rutas del reclutador exigen sesión', async () => {
    const id = seeded('received').id
    const base = `${API_URL}/v1/recruiter/applications/${id}`
    const responses = await Promise.all([
      fetch(`${API_URL}/v1/recruiter/job-openings/${PUBLISHED}/applications`),
      fetch(base),
      fetch(`${base}/stage`, { method: 'POST' }),
      fetch(`${base}/reject`, { method: 'POST' }),
      fetch(`${base}/analysis`, { method: 'POST' }),
    ])

    expect(responses.map((response) => response.status)).toEqual([401, 401, 401, 401, 401])
  })

  it('el listado de una vacante inexistente da 404 y un ?stage= desconocido 422', async () => {
    const headers = { Authorization: `Bearer ${MOCK_TOKEN}` }
    const missing = await fetch(
      `${API_URL}/v1/recruiter/job-openings/${UNKNOWN_ID}/applications`,
      { headers },
    )
    const badStage = await fetch(
      `${API_URL}/v1/recruiter/job-openings/${PUBLISHED}/applications?stage=foo`,
      { headers },
    )

    expect((await errorOf(missing)).code).toBe('job_opening_not_found')
    expect(badStage.status).toBe(422)
  })

  it('el listado no incluye el email de nadie', async () => {
    const response = await fetch(
      `${API_URL}/v1/recruiter/job-openings/${PUBLISHED}/applications`,
      { headers: { Authorization: `Bearer ${MOCK_TOKEN}` } },
    )
    const page = (await response.json()) as Schemas['Page_ApplicationSummary_']

    expect(page.items.length).toBeGreaterThan(0)
    expect(JSON.stringify(page)).not.toContain('@')
  })

  it('el cambio de etapa rechaza una etapa que no está en StageChangeRequest', async () => {
    const response = await recruiterPost(`${seeded('received').id}/stage`, { stage: 'rejected' })

    expect(response.status).toBe(422)
    expect((await errorOf(response)).code).toBe('validation_error')
  })

  it('un descarte con motivos repetidos da validation_error con duplicate_value (P-07)', async () => {
    const response = await recruiterPost(`${seeded('received').id}/reject`, {
      reasons: ['other', 'other'],
      internal_note: null,
    })

    expect(await errorOf(response)).toMatchObject({
      code: 'validation_error',
      fields: { reasons: ['duplicate_value'] },
    })
  })

  it('T-FE-27.04 ni el listado ni el detalle llevan gitlab_username', async () => {
    const headers = { Authorization: `Bearer ${MOCK_TOKEN}` }
    const list = await fetch(`${API_URL}/v1/recruiter/job-openings/${PUBLISHED}/applications`, {
      headers,
    })
    const detail = await fetch(`${API_URL}/v1/recruiter/applications/${seeded('received').id}`, {
      headers,
    })

    expect(JSON.stringify(await list.json())).not.toContain('gitlab')
    expect(JSON.stringify(await detail.json())).not.toContain('gitlab')
  })

  it('T-FE-27.04 un id de postulación mal formado es un 404, no un 422', async () => {
    const response = await fetch(`${API_URL}/v1/recruiter/applications/no-es-un-uuid`, {
      headers: { Authorization: `Bearer ${MOCK_TOKEN}` },
    })

    expect(response.status).toBe(404)
    expect((await errorOf(response)).code).toBe('application_not_found')
  })

  it('T-FE-27.04 un ?stage= desconocido lleva el motivo enum en fields.stage', async () => {
    const response = await fetch(
      `${API_URL}/v1/recruiter/job-openings/${PUBLISHED}/applications?stage=foo`,
      { headers: { Authorization: `Bearer ${MOCK_TOKEN}` } },
    )

    expect(await errorOf(response)).toMatchObject({
      code: 'validation_error',
      fields: { stage: ['enum'] },
    })
  })

  it('T-FE-27.04 HTML en la nota interna da html_not_allowed en internal_note', async () => {
    const response = await recruiterPost(`${seeded('received').id}/reject`, {
      reasons: ['other'],
      internal_note: '<script>alert(1)</script>',
    })

    expect(response.status).toBe(422)
    expect(await errorOf(response)).toMatchObject({
      code: 'html_not_allowed',
      fields: { internal_note: ['html_not_allowed'] },
    })
  })

  it('T-FE-27.04 sin motivos da rejection_reason_required antes de buscar la postulación', async () => {
    const response = await recruiterPost(`${UNKNOWN_ID}/reject`, { reasons: [] })

    expect(response.status).toBe(422)
    expect((await errorOf(response)).code).toBe('rejection_reason_required')
  })

  it('T-FE-27.04 un campo desconocido en /stage o /reject da extra_forbidden', async () => {
    const id = seeded('received').id
    const stage = await recruiterPost(`${id}/stage`, { stage: 'in_review', note: 'x' })
    const reject = await recruiterPost(`${id}/reject`, { reasons: ['other'], extra: true })

    expect((await errorOf(stage)).fields).toEqual({ note: ['extra_forbidden'] })
    expect((await errorOf(reject)).fields).toEqual({ extra: ['extra_forbidden'] })
    expect(getMockApplication(id)?.stage).toBe('received')
  })

  it('los cambios se ven en el detalle y en el listado', async () => {
    const id = seeded('received').id
    expect((await recruiterPost(`${id}/stage`, { stage: 'in_review' })).status).toBe(200)

    const detail = await fetch(`${API_URL}/v1/recruiter/applications/${id}`, {
      headers: { Authorization: `Bearer ${MOCK_TOKEN}` },
    })
    expect(((await detail.json()) as Schemas['ApplicationDetail']).stage).toBe('in_review')
    expect(getMockApplication(id)?.stage).toBe('in_review')
  })
})

describe('handlers MSW: orden, filtro y encaje de F3 (T-FE-83, spec 004 §8)', () => {
  const F3_JOB = '10000000-0000-4000-8000-0000000000f3'
  const HEADERS = { Authorization: `Bearer ${MOCK_TOKEN}` }

  function f3Application(
    n: number,
    createdAt: string,
    fit: MockApplication['fit'],
    stage: MockApplication['stage'] = 'received',
  ): MockApplication {
    const base = structuredClone(MOCK_APPLICATIONS[0] as MockApplication)
    return {
      ...base,
      id: `30000000-0000-4000-8000-00000000000${n}`,
      jobOpeningId: F3_JOB,
      candidateEmail: `f3-${n}@example.com`,
      trackingToken: `mock-tracking-f3-${n}`,
      stage,
      createdAt,
      updatedAt: createdAt,
      fit,
    }
  }

  /** Seis postulaciones con empates de puntuación y de fecha, y una sin calcular. */
  function seedF3Job() {
    const published = MOCK_JOB_POSTING_DETAILS.find((detail) => detail.status === 'published')
    if (!published) throw new Error('Falta una vacante publicada en el mock')
    addMockJobPostingDetail({ ...structuredClone(published), id: F3_JOB })
    addMockApplication(f3Application(1, '2026-11-10T10:00:00.000Z', FIT_A, 'interview'))
    addMockApplication(f3Application(2, '2026-11-12T10:00:00.000Z', FIT_C))
    addMockApplication(f3Application(3, '2026-11-14T10:00:00.000Z', FIT_B))
    addMockApplication(f3Application(4, '2026-11-14T10:00:00.000Z', FIT_B))
    addMockApplication(f3Application(5, '2026-11-20T10:00:00.000Z', null))
    addMockApplication(f3Application(6, '2026-11-11T10:00:00.000Z', FIT_A))
  }

  async function list(query = '') {
    const response = await fetch(
      `${API_URL}/v1/recruiter/job-openings/${F3_JOB}/applications${query}`,
      { headers: HEADERS },
    )
    return { status: response.status, body: (await response.json()) as unknown }
  }

  async function listIds(query = '') {
    const { body } = await list(query)
    const page = body as Schemas['Page_ApplicationSummary_']
    return { ids: page.items.map((item) => item.id.slice(-1)), total: page.total, page }
  }

  it('best_fit ordena por puntuación DESC, nulos al final, y desempata por created_at e id DESC', async () => {
    seedF3Job()

    const { ids, page } = await listIds('?sort=best_fit')

    expect(ids).toEqual(['6', '1', '2', '4', '3', '5'])
    expect(page.items.map((item) => item.fit_score)).toEqual([67.86, 67.86, 57.14, 25, 25, null])
  })

  it('newest ordena por created_at DESC e id DESC, y es el orden por defecto de la API', async () => {
    seedF3Job()

    expect((await listIds('?sort=newest')).ids).toEqual(['5', '4', '3', '2', '6', '1'])
    expect((await listIds()).ids).toEqual(['5', '4', '3', '2', '6', '1'])
  })

  it('only_covering_required_skills=true deja fuera las que no cubren y las sin calcular', async () => {
    seedF3Job()

    const { ids, total, page } = await listIds('?sort=best_fit&only_covering_required_skills=true')

    expect(ids).toEqual(['6', '1'])
    expect(total).toBe(2)
    expect(page.items.every((item) => item.covers_all_required_skills === true)).toBe(true)
  })

  it('la casilla se combina con stage y total cuenta tras los filtros', async () => {
    seedF3Job()

    const combined = await listIds('?only_covering_required_skills=true&stage=interview')
    const unchecked = await listIds('?only_covering_required_skills=false')

    expect(combined).toMatchObject({ ids: ['1'], total: 1 })
    expect(unchecked.total).toBe(6)
  })

  it('pagina después de ordenar y filtrar', async () => {
    seedF3Job()

    const { ids, total, page } = await listIds('?sort=best_fit&page=2&page_size=2')

    expect(ids).toEqual(['2', '4'])
    expect(total).toBe(6)
    expect(page).toMatchObject({ page: 2, page_size: 2 })
  })

  it.each([
    ['?sort=foo', 'sort', 'enum'],
    ['?sort=', 'sort', 'enum'],
    ['?only_covering_required_skills=1', 'only_covering_required_skills', 'literal_error'],
    ['?only_covering_required_skills=yes', 'only_covering_required_skills', 'literal_error'],
  ])('%s responde 422 validation_error con el campo', async (query, field, code) => {
    seedF3Job()

    const { status, body } = await list(query)

    expect(status).toBe(422)
    expect(body).toMatchObject({ code: 'validation_error', fields: { [field]: [code] } })
  })

  it('con los dos valores no válidos informa de los dos campos, como el backend', async () => {
    seedF3Job()

    const { status, body } = await list('?sort=x&only_covering_required_skills=1')

    expect(status).toBe(422)
    expect(body).toMatchObject({
      fields: { sort: ['enum'], only_covering_required_skills: ['literal_error'] },
    })
  })

  it('el resumen lleva fit_score y covers_all_required_skills, null si no está calculado', async () => {
    seedF3Job()

    const { page } = await listIds('?sort=best_fit')
    const summaries = Object.fromEntries(page.items.map((item) => [item.id.slice(-1), item]))

    expect(summaries['1']).toMatchObject({ fit_score: 67.86, covers_all_required_skills: true })
    expect(summaries['3']).toMatchObject({ fit_score: 25, covers_all_required_skills: false })
    expect(summaries['5']).toMatchObject({ fit_score: null, covers_all_required_skills: null })
    expect(summaries['1']).not.toHaveProperty('fit')
  })

  it('el detalle, /stage y /reject devuelven fit', async () => {
    seedF3Job()
    const detail = await fetch(`${API_URL}/v1/recruiter/applications/30000000-0000-4000-8000-000000000001`, {
      headers: HEADERS,
    })
    const staged = await recruiterPost('30000000-0000-4000-8000-000000000002/stage', {
      stage: 'in_review',
    })
    const rejected = await recruiterPost('30000000-0000-4000-8000-000000000003/reject', {
      reasons: ['other'],
      internal_note: null,
    })
    const notComputed = await fetch(
      `${API_URL}/v1/recruiter/applications/30000000-0000-4000-8000-000000000005`,
      { headers: HEADERS },
    )

    const bodies = (await Promise.all(
      [detail, staged, rejected, notComputed].map((response) => response.json()),
    )) as Schemas['ApplicationDetail'][]
    expect(bodies.map((body) => body.fit?.score ?? null)).toEqual([67.86, 57.14, 25, null])
    expect(bodies[0]?.fit?.requirements[0]).toMatchObject({
      requirement_type: 'required',
      status: 'met',
      evidence_count: 7,
    })
    expect(bodies[0]?.fit?.requirements[0]?.evidence).toHaveLength(5)
    expect(bodies[0]).toMatchObject({ fit_score: 67.86, covers_all_required_skills: true })
  })

  it('el seguimiento no incluye nada de F3 (RF-B-08)', async () => {
    seedF3Job()

    const response = await track('mock-tracking-f3-1')
    const body = JSON.stringify(await response.json())

    expect(response.status).toBe(200)
    expect(body).not.toContain('fit')
    expect(body).not.toContain('covers_all_required_skills')
  })

  it('las postulaciones sembradas tienen encaje y la de la vacante cerrada está sin calcular', async () => {
    const seeded = getMockApplicationsOf(PUBLISHED)

    expect(seeded.every((item) => item.fit !== undefined)).toBe(true)
    expect(seeded.some((item) => item.fit?.coversAllRequiredSkills === true)).toBe(true)
    expect(MOCK_APPLICATIONS.find((item) => item.jobOpeningId !== PUBLISHED)?.fit).toBeNull()
  })
})

// ---------------------------------------------------------------------------
// 005 · F6 (T-FE-116 a T-FE-118). Reglas de la spec 005 §10.
// ---------------------------------------------------------------------------

type Detail = Schemas['ApplicationDetail']
type Tracking = Schemas['ApplicationTracking']

function recruiterSend(method: 'PUT' | 'POST', path: string, body: unknown) {
  return fetch(`${API_URL}/v1/recruiter/applications/${path}`, {
    method,
    headers: { Authorization: `Bearer ${MOCK_TOKEN}`, 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
}

async function detailOf(applicationId: string): Promise<Detail> {
  const response = await fetch(`${API_URL}/v1/recruiter/applications/${applicationId}`, {
    headers: { Authorization: `Bearer ${MOCK_TOKEN}` },
  })
  return (await response.json()) as Detail
}

async function rejectSeeded(stage: Schemas['ApplicationStage'] = 'received'): Promise<Response> {
  return recruiterPost(`${seeded(stage).id}/reject`, { reasons: ['other'], internal_note: null })
}

function saveFeedback(applicationId: string, text: unknown) {
  return recruiterSend('PUT', `${applicationId}/feedback`, { text })
}

function publishFeedback(applicationId: string, text: unknown) {
  return recruiterSend('POST', `${applicationId}/feedback/publish`, { text })
}

function generateFeedback(applicationId: string, body: unknown) {
  return recruiterSend('POST', `${applicationId}/feedback/generate`, body)
}

const REJECTED_ID = MOCK_APPLICATIONS.find((item) => item.stage === 'rejected')!.id
const REJECTED_TOKEN = MOCK_APPLICATIONS.find((item) => item.stage === 'rejected')!.trackingToken

describe('handlers MSW: estado de F6 y borrador al descartar (T-FE-116)', () => {
  it('RF-F6-02.1 /reject devuelve el detalle con el borrador fijo del LLM, sin avisos', async () => {
    const response = await rejectSeeded('received')
    const detail = (await response.json()) as Detail

    expect(response.status).toBe(200)
    expect(detail.stage).toBe('rejected')
    expect(detail.feedback).toMatchObject({
      text: MOCK_FEEDBACK_DRAFT_TEXT.es,
      source: 'llm',
      fallback_reason: null,
      generated_without_analysis: false,
      learning_path_shortened: false,
      edited: false,
      published_at: null,
    })
    expect(detail.feedback?.generated_at).toEqual(expect.any(String))
    expect(detail.feedback_overdue).toBe(false)
  })

  it('el borrador sale en el idioma preferido del candidato', async () => {
    setMockFeedbackScenario({ source: 'llm' })
    const english = MOCK_APPLICATIONS.find((item) => item.preferredLanguage === 'en' && item.stage !== 'rejected')!
    const response = await recruiterPost(`${english.id}/reject`, { reasons: ['other'], internal_note: null })

    expect(((await response.json()) as Detail).feedback?.text).toBe(MOCK_FEEDBACK_DRAFT_TEXT.en)
  })

  it('el estado guarda el bloque feedback: el GET devuelve lo mismo que /reject', async () => {
    const rejected = (await (await rejectSeeded('received')).json()) as Detail
    expect((await detailOf(rejected.id)).feedback).toEqual(rejected.feedback)
  })

  it.each(['no_llm_configured', 'llm_error', 'llm_timeout', 'output_rejected'] as const)(
    'CA-F6-02-12 escenario template con %s',
    async (reason) => {
      setMockFeedbackScenario({ source: 'template', fallbackReason: reason })
      const detail = (await (await rejectSeeded('received')).json()) as Detail

      expect(detail.feedback).toMatchObject({
        text: MOCK_FEEDBACK_TEMPLATE_TEXT.es,
        source: 'template',
        fallback_reason: reason,
      })
    },
  )

  it('CA-F6-02-13 escenario withoutAnalysis marca el borrador sin datos de F1', async () => {
    setMockFeedbackScenario({ withoutAnalysis: true })
    const detail = (await (await rejectSeeded('received')).json()) as Detail
    expect(detail.feedback?.generated_without_analysis).toBe(true)
  })

  it('CA-F6-02-13 un análisis en curso marca el borrador sin datos de F1 sin interruptor', async () => {
    // Marco Ruiz (in_review) tiene el análisis `running`.
    const detail = (await (await rejectSeeded('in_review')).json()) as Detail
    expect(detail.feedback?.generated_without_analysis).toBe(true)
  })

  it('CA-F6-03-04 escenario shortened marca la ruta acortada', async () => {
    setMockFeedbackScenario({ shortened: true })
    const detail = (await (await rejectSeeded('received')).json()) as Detail
    expect(detail.feedback?.learning_path_shortened).toBe(true)
  })

  it('CA-F6-02-09 escenario totalFailure responde 200, descartada y con text: null', async () => {
    setMockFeedbackScenario({ totalFailure: true })
    const response = await rejectSeeded('received')
    const detail = (await response.json()) as Detail

    expect(response.status).toBe(200)
    expect(detail.stage).toBe('rejected')
    expect(detail.feedback).toMatchObject({
      text: null,
      source: null,
      fallback_reason: null,
      generated_at: null,
      published_at: null,
    })
  })

  it('escenario delayMs retrasa la respuesta de /reject', async () => {
    setMockFeedbackScenario({ delayMs: 80 })
    const started = performance.now()
    await rejectSeeded('received')
    expect(performance.now() - started).toBeGreaterThanOrEqual(70)
  })

  it('resetMockApplications deja el escenario por defecto', async () => {
    setMockFeedbackScenario({ source: 'template', totalFailure: true, delayMs: 5 })
    resetMockApplications()
    expect(getMockFeedbackScenario()).toEqual({
      source: 'llm',
      fallbackReason: 'no_llm_configured',
      withoutAnalysis: false,
      shortened: false,
      totalFailure: false,
      delayMs: 0,
      publishDuringGenerate: false,
    })
  })

  it('una postulación no descartada tiene feedback: null y feedback_overdue: false', async () => {
    const detail = await detailOf(seeded('received').id)
    expect(detail.feedback).toBeNull()
    expect(detail.feedback_overdue).toBe(false)
  })

  it('CA-F6-05-01 el fixture descartado hace días sin publicar está pendiente en listado y detalle', async () => {
    const response = await fetch(
      `${API_URL}/v1/recruiter/job-openings/${PUBLISHED}/applications`,
      { headers: { Authorization: `Bearer ${MOCK_TOKEN}` } },
    )
    const page = (await response.json()) as Schemas['Page_ApplicationSummary_']
    const overdue = page.items.filter((item) => item.feedback_overdue).map((item) => item.id)

    expect(overdue).toEqual([REJECTED_ID])
    expect((await detailOf(REJECTED_ID)).feedback_overdue).toBe(true)
  })

  it('CA-F6-05-03 el fixture con la retroalimentación publicada no está pendiente', async () => {
    addMockApplication(structuredClone(MOCK_PUBLISHED_FEEDBACK_APPLICATION))
    const detail = await detailOf(MOCK_PUBLISHED_FEEDBACK_APPLICATION.id)

    expect(detail.stage).toBe('rejected')
    expect(detail.feedback?.published_at).toEqual(expect.any(String))
    expect(detail.feedback_overdue).toBe(false)
  })

  it('CA-F6-05-01 la regla de pendiente: N × 24 h no basta, N × 24 h + 1 min sí', () => {
    const rejectedAt = '2026-11-20T10:00:00.000Z'
    const base = Date.parse(rejectedAt)
    const day = 24 * 60 * 60 * 1000
    const application: MockApplication = {
      ...structuredClone(MOCK_APPLICATIONS.find((item) => item.stage === 'rejected')!),
      rejectedAt,
    }

    expect(MOCK_FEEDBACK_OVERDUE_DAYS).toBe(3)
    expect(isMockFeedbackOverdue(application, base + 3 * day)).toBe(false)
    expect(isMockFeedbackOverdue(application, base + 3 * day + 60_000)).toBe(true)
    expect(isMockFeedbackOverdue({ ...application, rejectedAt: null }, base + 10 * day)).toBe(false)
  })
})

describe('handlers MSW: guardar y publicar (T-FE-117, spec 005 §10)', () => {
  const ROUTES = [
    ['PUT …/feedback', saveFeedback],
    ['POST …/feedback/publish', publishFeedback],
  ] as const

  describe.each(ROUTES)('%s', (_label, send) => {
    it('exige sesión', async () => {
      const response = await fetch(`${API_URL}/v1/recruiter/applications/${REJECTED_ID}/feedback`, {
        method: 'PUT',
      })
      const publish = await fetch(
        `${API_URL}/v1/recruiter/applications/${REJECTED_ID}/feedback/publish`,
        { method: 'POST' },
      )
      expect([response.status, publish.status]).toEqual([401, 401])
    })

    it.each([
      ['vacío', ''],
      ['solo espacios', '   \n'],
      ['de 8 001 caracteres', 'a'.repeat(8001)],
      ['con el carácter nulo', 'hola\u0000'],
    ])('CA-F6-04-02 un texto %s da 422 validation_error y conserva el anterior', async (_name, text) => {
      const before = (await detailOf(REJECTED_ID)).feedback
      const response = await send(REJECTED_ID, text)

      expect(response.status).toBe(422)
      expect(await errorOf(response)).toMatchObject({ code: 'validation_error', fields: { text: expect.any(Array) } })
      expect((await detailOf(REJECTED_ID)).feedback).toEqual(before)
    })

    it('un texto que no es una cadena da 422 validation_error', async () => {
      const response = await send(REJECTED_ID, 42)
      expect((await errorOf(response)).code).toBe('validation_error')
    })

    it('CA-F6-04-02 un texto con <b> da 422 html_not_allowed y conserva el anterior', async () => {
      const before = (await detailOf(REJECTED_ID)).feedback
      const response = await send(REJECTED_ID, '<b>hola</b>')

      expect(response.status).toBe(422)
      expect((await errorOf(response)).code).toBe('html_not_allowed')
      expect((await detailOf(REJECTED_ID)).feedback).toEqual(before)
    })

    it('8 000 emojis (más de 8 000 unidades UTF-16) se aceptan', async () => {
      const response = await send(REJECTED_ID, '😀'.repeat(8000))
      expect(response.status).toBe(200)
    })

    it('una postulación desconocida da 404 application_not_found', async () => {
      const response = await send(UNKNOWN_ID, 'Hola')
      expect((await errorOf(response)).code).toBe('application_not_found')
    })

    it('RF-F6-04.6 una postulación no descartada da 409 application_not_rejected', async () => {
      const response = await send(seeded('received').id, 'Hola')
      expect(response.status).toBe(409)
      expect((await errorOf(response)).code).toBe('application_not_rejected')
    })

    it('CA-F6-04-06 una retroalimentación publicada da 409 feedback_already_published sin cambios', async () => {
      addMockApplication(structuredClone(MOCK_PUBLISHED_FEEDBACK_APPLICATION))
      const id = MOCK_PUBLISHED_FEEDBACK_APPLICATION.id
      const before = (await detailOf(id)).feedback

      const response = await send(id, 'Otro texto')

      expect(response.status).toBe(409)
      expect((await errorOf(response)).code).toBe('feedback_already_published')
      expect((await detailOf(id)).feedback).toEqual(before)
    })
  })

  it('CA-F6-04-01 guardar un texto distinto lo guarda con edited = true', async () => {
    const response = await saveFeedback(REJECTED_ID, 'Texto revisado')
    const detail = (await response.json()) as Detail

    expect(response.status).toBe(200)
    expect(detail.feedback).toMatchObject({ text: 'Texto revisado', edited: true, published_at: null })
    expect((await detailOf(REJECTED_ID)).feedback?.text).toBe('Texto revisado')
  })

  it('guardar el mismo texto no marca edited', async () => {
    const current = (await detailOf(REJECTED_ID)).feedback
    const detail = (await (await saveFeedback(REJECTED_ID, current?.text)).json()) as Detail
    expect(detail.feedback?.edited).toBe(false)
  })

  it('CA-F6-02-10 tras el fallo total, guardar un texto propio deja un borrador', async () => {
    setMockFeedbackScenario({ totalFailure: true })
    const rejected = (await (await rejectSeeded('received')).json()) as Detail

    const detail = (await (await saveFeedback(rejected.id, 'Escrito a mano')).json()) as Detail
    expect(detail.feedback).toMatchObject({ text: 'Escrito a mano', edited: true, published_at: null })
  })

  it('RF-F6-04.3 antes de publicar el candidato ve in_review y feedback: null', async () => {
    const tracking = (await (await track(REJECTED_TOKEN)).json()) as Tracking
    expect(tracking.stage).toBe('in_review')
    expect(tracking.feedback).toBeNull()
  })

  it('RF-F6-04.4 publicar guarda el texto enviado, fija la fecha y quita la marca de pendiente', async () => {
    const response = await publishFeedback(REJECTED_ID, 'Texto final sin guardar')
    const detail = (await response.json()) as Detail

    expect(response.status).toBe(200)
    expect(detail.stage).toBe('rejected')
    expect(detail.feedback).toMatchObject({ text: 'Texto final sin guardar', edited: true })
    expect(detail.feedback?.published_at).toEqual(expect.any(String))
    expect(detail.feedback_overdue).toBe(false)
  })

  it('CA-F6-04-08 tras publicar el candidato ve rejected con { text, published_at } y nada más', async () => {
    const published = (await (await publishFeedback(REJECTED_ID, 'Gracias, Iván.')).json()) as Detail
    const tracking = (await (await track(REJECTED_TOKEN)).json()) as Tracking

    expect(tracking.stage).toBe('rejected')
    expect(tracking.feedback).toEqual({
      text: 'Gracias, Iván.',
      published_at: published.feedback?.published_at,
    })
    expect(JSON.stringify(tracking)).not.toContain('No declara PostgreSQL.')
  })

  it('CA-F6-04-06 la segunda publicación da 409 feedback_already_published', async () => {
    await publishFeedback(REJECTED_ID, 'Primera')
    const second = await publishFeedback(REJECTED_ID, 'Segunda')

    expect((await errorOf(second)).code).toBe('feedback_already_published')
    expect((await detailOf(REJECTED_ID)).feedback?.text).toBe('Primera')
  })
})

describe('handlers MSW: generar y regenerar (T-FE-118)', () => {
  it('exige sesión', async () => {
    const response = await fetch(
      `${API_URL}/v1/recruiter/applications/${REJECTED_ID}/feedback/generate`,
      { method: 'POST' },
    )
    expect(response.status).toBe(401)
  })

  it('sin discard_edits booleano da 422 validation_error', async () => {
    const missing = await generateFeedback(REJECTED_ID, {})
    const wrong = await generateFeedback(REJECTED_ID, { discard_edits: 'yes' })
    expect((await errorOf(missing)).code).toBe('validation_error')
    expect((await errorOf(wrong)).code).toBe('validation_error')
  })

  it('una postulación no descartada da 409 application_not_rejected', async () => {
    const response = await generateFeedback(seeded('received').id, { discard_edits: false })
    expect((await errorOf(response)).code).toBe('application_not_rejected')
  })

  it('CA-F6-02-16 con discard_edits: false sobre un borrador editado da 409 feedback_has_edits', async () => {
    await saveFeedback(REJECTED_ID, 'Mis cambios')
    const response = await generateFeedback(REJECTED_ID, { discard_edits: false })

    expect(response.status).toBe(409)
    expect((await errorOf(response)).code).toBe('feedback_has_edits')
    expect((await detailOf(REJECTED_ID)).feedback).toMatchObject({ text: 'Mis cambios', edited: true })
  })

  it('CA-F6-02-15 con discard_edits: true regenera, pone edited = false y actualiza fecha y avisos', async () => {
    await saveFeedback(REJECTED_ID, 'Mis cambios')
    const before = (await detailOf(REJECTED_ID)).feedback
    setMockFeedbackScenario({ source: 'template', fallbackReason: 'llm_error', shortened: true })

    const response = await generateFeedback(REJECTED_ID, { discard_edits: true })
    const detail = (await response.json()) as Detail

    expect(response.status).toBe(200)
    expect(detail.feedback).toMatchObject({
      text: MOCK_FEEDBACK_TEMPLATE_TEXT.es,
      source: 'template',
      fallback_reason: 'llm_error',
      learning_path_shortened: true,
      edited: false,
      published_at: null,
    })
    expect(Date.parse(detail.feedback!.generated_at!)).toBeGreaterThan(
      Date.parse(before!.generated_at!),
    )
  })

  it('sin ediciones, discard_edits: false basta para regenerar', async () => {
    const response = await generateFeedback(REJECTED_ID, { discard_edits: false })
    expect(response.status).toBe(200)
    expect(((await response.json()) as Detail).feedback?.edited).toBe(false)
  })

  it('RF-F6-02.10 tras el fallo total, generar crea el borrador', async () => {
    setMockFeedbackScenario({ totalFailure: true })
    const rejected = (await (await rejectSeeded('received')).json()) as Detail
    setMockFeedbackScenario({ totalFailure: false })

    const detail = (await (await generateFeedback(rejected.id, { discard_edits: false })).json()) as Detail
    expect(detail.feedback?.text).toBe(MOCK_FEEDBACK_DRAFT_TEXT.es)
  })

  it('RF-F6-04.6 sobre una retroalimentación publicada da 409 feedback_already_published', async () => {
    addMockApplication(structuredClone(MOCK_PUBLISHED_FEEDBACK_APPLICATION))
    const response = await generateFeedback(MOCK_PUBLISHED_FEEDBACK_APPLICATION.id, {
      discard_edits: true,
    })
    expect((await errorOf(response)).code).toBe('feedback_already_published')
  })

  it('CA-F6-02-18 publishDuringGenerate: otra pestaña publica durante el retraso y la respuesta es 409', async () => {
    const before = (await detailOf(REJECTED_ID)).feedback
    setMockFeedbackScenario({ publishDuringGenerate: true, delayMs: 20 })

    const response = await generateFeedback(REJECTED_ID, { discard_edits: true })

    expect(response.status).toBe(409)
    expect((await errorOf(response)).code).toBe('feedback_already_published')
    const after = (await detailOf(REJECTED_ID)).feedback
    expect(after?.published_at).toEqual(expect.any(String))
    expect(after?.text).toBe(before?.text)
  })

  it('plan §9 riesgo 2: con totalFailure, regenerar da 503 y conserva el borrador', async () => {
    const before = (await detailOf(REJECTED_ID)).feedback
    setMockFeedbackScenario({ totalFailure: true })

    const response = await generateFeedback(REJECTED_ID, { discard_edits: true })

    expect(response.status).toBe(503)
    expect((await errorOf(response)).code).toBe('service_unavailable')
    expect((await detailOf(REJECTED_ID)).feedback).toEqual(before)
  })
})
