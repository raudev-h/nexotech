import { describe, expect, expectTypeOf, it } from 'vitest'
import type { ApiComponents as components } from './pendingContract'
import {
  fromWireApplicationCreated,
  fromWireApplicationDetail,
  fromWireApplicationPage,
  fromWireApplicationSummary,
  fromWireFieldKey,
  fromWireOwnershipVerification,
  fromWireTracking,
  toWireApplicationCreate,
  toWireGenerateFeedback,
  toWirePublishFeedback,
  toWireReject,
  toWireSaveFeedback,
  type ApplicationCreateRequest,
  type ApplicationDetail,
  type ApplicationSummary,
} from './wire'

type Schemas = components['schemas']

const baseRequest: ApplicationCreateRequest = {
  candidateName: 'Laura Pérez',
  candidateEmail: 'laura@example.com',
  githubUsername: '',
  declaredSkillIds: ['s-1'],
  preferredLanguage: 'es',
  repoAnalysisConsent: false,
}

const wireProfile: Schemas['VerifiedProfileRecruiter'] = {
  account: {
    username: 'laura-dev',
    ownership_status: 'verified',
    ownership_verified_at: '2026-11-18T10:02:00Z',
  },
  detected_skills: [
    {
      skill: { slug: 'python', name: 'Python', category: 'language' },
      evidence_level: 'strong',
      verified_evidence_level: 'weak',
      repository_count: 2,
      last_activity_at: '2026-10-02T12:00:00Z',
      evidence: [
        {
          repository_full_name: 'laura-dev/api',
          repository_url: 'https://github.com/laura-dev/api',
          file_path: 'pyproject.toml',
          evidence_url: 'https://github.com/laura-dev/api/blob/main/pyproject.toml',
        },
      ],
    },
  ],
  declared_only_skills: [{ slug: 'docker', name: 'Docker', category: 'tool' }],
}

const wireSummary: Schemas['ApplicationSummary'] = {
  id: 'a-1',
  candidate_name: 'Laura Pérez',
  created_at: '2026-11-18T09:00:00Z',
  stage: 'interview',
  github_username: 'laura-dev',
  analysis_status: 'completed',
  fit_score: null,
  covers_all_required_skills: null,
  feedback_overdue: false,
}

const wireDetail: Schemas['ApplicationDetail'] = {
  id: 'a-1',
  job_opening: { id: 'j-1', title: 'Data analyst', status: 'published' },
  candidate_name: 'Laura Pérez',
  candidate_email: 'laura@example.com',
  github_username: 'laura-dev',
  repo_analysis_consent: true,
  preferred_language: 'en',
  stage: 'rejected',
  declared_skills: [{ slug: 'python', name: 'Python' }],
  rejection_reasons: ['seniority_mismatch', 'other'],
  rejection_internal_note: 'Buscamos más experiencia',
  created_at: '2026-11-18T09:00:00Z',
  updated_at: '2026-11-19T09:00:00Z',
  analysis_status: 'completed',
  analysis_error: null,
  analysis_finished_at: '2026-11-18T10:01:00Z',
  verified_profile: wireProfile,
  fit: null,
  feedback: null,
  feedback_overdue: false,
}

describe('mapeo de la postulación (T-FE-20.03)', () => {
  it('envía los usuarios vacíos como null y sin cuentas el consentimiento en false', () => {
    expect(toWireApplicationCreate({ ...baseRequest, repoAnalysisConsent: true })).toEqual({
      candidate_name: 'Laura Pérez',
      candidate_email: 'laura@example.com',
      github_username: null,
      declared_skill_ids: ['s-1'],
      preferred_language: 'es',
      repo_analysis_consent: false,
    })
  })

  it('un usuario con solo espacios cuenta como vacío', () => {
    const wire = toWireApplicationCreate({ ...baseRequest, githubUsername: '   ' })
    expect(wire.github_username).toBeNull()
    expect(wire.repo_analysis_consent).toBe(false)
  })

  it('con cuenta envía el usuario recortado y el consentimiento marcado', () => {
    const wire = toWireApplicationCreate({
      ...baseRequest,
      githubUsername: ' laura-dev ',
      repoAnalysisConsent: true,
    })

    expect(wire).toMatchObject({
      github_username: 'laura-dev',
      repo_analysis_consent: true,
    })
  })

  it('no envía nada que el formulario no muestre', () => {
    expect(Object.keys(toWireApplicationCreate(baseRequest)).sort()).toEqual([
      'candidate_email',
      'candidate_name',
      'declared_skill_ids',
      'github_username',
      'preferred_language',
      'repo_analysis_consent',
    ])
  })

  it('traduce ApplicationCreated a nombres de dominio', () => {
    expect(
      fromWireApplicationCreated({
        application_id: 'a-1',
        tracking_token: 'tok',
        job_opening: { id: 'j-1', title: 'Data analyst' },
        ownership_challenge_code: '7f3a-9c0d-a2',
      }),
    ).toEqual({
      applicationId: 'a-1',
      trackingToken: 'tok',
      jobOpening: { id: 'j-1', title: 'Data analyst' },
      ownershipChallengeCode: '7f3a-9c0d-a2',
    })
  })

  it('sin cuentas el código de propiedad llega como null', () => {
    expect(
      fromWireApplicationCreated({
        application_id: 'a-1',
        tracking_token: 'tok',
        job_opening: { id: 'j-1', title: 'Data analyst' },
        ownership_challenge_code: null,
      }).ownershipChallengeCode,
    ).toBeNull()
  })

  it.each([
    ['candidate_name', 'candidateName'],
    ['candidate_email', 'candidateEmail'],
    ['github_username', 'githubUsername'],
    ['declared_skill_ids', 'declaredSkillIds'],
    ['internal_note', 'internalNote'],
  ])('el alias %s → %s funciona', (wire, domain) => {
    expect(fromWireFieldKey(wire)).toBe(domain)
  })

  it('un alias con ruta de Pydantic usa el campo raíz', () => {
    expect(fromWireFieldKey('declared_skill_ids.3')).toBe('declaredSkillIds')
  })

  it('T-FE-27.03 gitlab_username ya no tiene alias: GitLab salió del contrato', () => {
    expect(fromWireFieldKey('gitlab_username')).toBe('gitlab_username')
  })

  it('los alias de 001 siguen igual', () => {
    expect(fromWireFieldKey('seniority_level')).toBe('level')
    expect(fromWireFieldKey('work_mode')).toBe('modality')
  })
})

describe('T-FE-27.03 los mapeos usan los tipos del contrato real', () => {
  it('toWireApplicationCreate devuelve el ApplicationCreate de types.gen.ts', () => {
    expectTypeOf(toWireApplicationCreate).returns.toEqualTypeOf<Schemas['ApplicationCreate']>()
  })

  it('el detalle y el seguimiento reciben la vacante como TrackedJobOpening', () => {
    expectTypeOf<Parameters<typeof fromWireApplicationDetail>[0]>().toEqualTypeOf<
      Schemas['ApplicationDetail']
    >()
    expectTypeOf<Parameters<typeof fromWireTracking>[0]['job_opening']>().toEqualTypeOf<
      Schemas['TrackedJobOpening']
    >()
  })

  it('los tipos de dominio ya no tienen gitlabUsername', () => {
    expectTypeOf<ApplicationCreateRequest>().not.toHaveProperty('gitlabUsername')
    expectTypeOf<ApplicationSummary>().not.toHaveProperty('gitlabUsername')
    expectTypeOf<ApplicationDetail>().not.toHaveProperty('gitlabUsername')
    expect(Object.keys(fromWireApplicationDetail(wireDetail))).not.toContain('gitlabUsername')
  })
})

describe('mapeo del seguimiento (T-FE-20.06)', () => {
  it('traduce ApplicationTracking sin añadir datos personales', () => {
    const tracking = fromWireTracking({
      job_opening: { id: 'j-1', title: 'Data analyst', status: 'closed' },
      applied_at: '2026-11-18T09:00:00Z',
      stage: 'in_review',
      declared_skills: [{ slug: 'python', name: 'Python' }],
      analysis_status: 'completed',
      analysis_error: null,
      ownership_challenge_code: '7f3a-9c0d-a2',
      verified_profile: {
        account: { ownership_status: 'verified' },
        detected_skills: [
          {
            skill: { slug: 'python', name: 'Python', category: 'language' },
            evidence_level: 'strong',
            verified_evidence_level: 'weak',
            repository_count: 2,
            last_activity_at: null,
          },
        ],
        declared_only_skills: [{ slug: 'docker', name: 'Docker', category: 'tool' }],
      },
      feedback: null,
    })

    expect(tracking).toEqual({
      jobOpening: { id: 'j-1', title: 'Data analyst', status: 'closed' },
      appliedAt: '2026-11-18T09:00:00Z',
      stage: 'in_review',
      declaredSkills: [{ slug: 'python', name: 'Python' }],
      analysisStatus: 'completed',
      analysisError: null,
      ownershipChallengeCode: '7f3a-9c0d-a2',
      verifiedProfile: {
        account: { ownershipStatus: 'verified' },
        detectedSkills: [
          {
            skill: { slug: 'python', name: 'Python', category: 'language' },
            evidenceLevel: 'strong',
            verifiedEvidenceLevel: 'weak',
            repositoryCount: 2,
            lastActivityAt: null,
          },
        ],
        declaredOnlySkills: [{ slug: 'docker', name: 'Docker', category: 'tool' }],
      },
      feedback: null,
    })
    expect(JSON.stringify(tracking)).not.toContain('laura-dev')
  })

  it('el error de análisis se conserva y puede ser null', () => {
    const tracking = fromWireTracking({
      job_opening: { id: 'j-1', title: 'Data analyst', status: 'closed' },
      applied_at: '2026-11-18T09:00:00Z',
      stage: 'in_review',
      declared_skills: [],
      analysis_status: 'failed',
      analysis_error: 'rate_limited',
      ownership_challenge_code: null,
      verified_profile: { account: null, detected_skills: [], declared_only_skills: [] },
      feedback: null,
    })
    expect(tracking.analysisStatus).toBe('failed')
    expect(tracking.analysisError).toBe('rate_limited')
  })

  it('la verificación de propiedad añade los resultados por proveedor', () => {
    const response = fromWireOwnershipVerification({
      job_opening: { id: 'j-1', title: 'Data analyst', status: 'closed' },
      applied_at: '2026-11-18T09:00:00Z',
      stage: 'in_review',
      declared_skills: [],
      analysis_status: 'pending',
      analysis_error: null,
      ownership_challenge_code: '7f3a-9c0d-a2',
      verified_profile: {
        account: { ownership_status: 'verified' },
        detected_skills: [],
        declared_only_skills: [],
      },
      ownership_check: { result: 'verified' },
      feedback: null,
    })
    expect(response.ownershipCheck).toEqual({ result: 'verified' })
    expect(response.verifiedProfile.account?.ownershipStatus).toBe('verified')
  })
})

describe('mapeo del panel (T-FE-20.07, T-FE-20.08)', () => {
  it('traduce un resumen', () => {
    expect(fromWireApplicationSummary(wireSummary)).toEqual({
      id: 'a-1',
      candidateName: 'Laura Pérez',
      createdAt: '2026-11-18T09:00:00Z',
      stage: 'interview',
      githubUsername: 'laura-dev',
      analysisStatus: 'completed',
      fitScore: null,
      coversAllRequiredSkills: null,
      feedbackOverdue: false,
    })
  })

  it('traduce el detalle con motivos y nota', () => {
    expect(fromWireApplicationDetail(wireDetail)).toEqual({
      id: 'a-1',
      jobOpening: { id: 'j-1', title: 'Data analyst', status: 'published' },
      candidateName: 'Laura Pérez',
      candidateEmail: 'laura@example.com',
      githubUsername: 'laura-dev',
      repoAnalysisConsent: true,
      preferredLanguage: 'en',
      stage: 'rejected',
      declaredSkills: [{ slug: 'python', name: 'Python' }],
      rejectionReasons: ['seniority_mismatch', 'other'],
      rejectionInternalNote: 'Buscamos más experiencia',
      createdAt: '2026-11-18T09:00:00Z',
      updatedAt: '2026-11-19T09:00:00Z',
      analysisStatus: 'completed',
      analysisError: null,
      analysisFinishedAt: '2026-11-18T10:01:00Z',
      fitScore: null,
      coversAllRequiredSkills: null,
      fit: null,
      verifiedProfile: {
        account: {
          username: 'laura-dev',
          ownershipStatus: 'verified',
          ownershipVerifiedAt: '2026-11-18T10:02:00Z',
        },
        detectedSkills: [
          {
            skill: { slug: 'python', name: 'Python', category: 'language' },
            evidenceLevel: 'strong',
            verifiedEvidenceLevel: 'weak',
            repositoryCount: 2,
            lastActivityAt: '2026-10-02T12:00:00Z',
            evidence: [
              {
                repositoryFullName: 'laura-dev/api',
                repositoryUrl: 'https://github.com/laura-dev/api',
                filePath: 'pyproject.toml',
                evidenceUrl: 'https://github.com/laura-dev/api/blob/main/pyproject.toml',
              },
            ],
          },
        ],
        declaredOnlySkills: [{ slug: 'docker', name: 'Docker', category: 'tool' }],
      },
      feedbackOverdue: false,
      feedback: null,
    })
  })

  it('traduce la página', () => {
    expect(
      fromWireApplicationPage({ items: [wireSummary], page: 2, page_size: 20, total: 21 }),
    ).toEqual({
      items: [fromWireApplicationSummary(wireSummary)],
      page: 2,
      pageSize: 20,
      total: 21,
    })
  })

  it('el descarte envía la nota vacía como null y los motivos sin repetir', () => {
    expect(toWireReject({ reasons: ['other', 'other'], internalNote: '   ' })).toEqual({
      reasons: ['other'],
      internal_note: null,
    })
    expect(
      toWireReject({ reasons: ['position_filled'], internalNote: 'Puesto cubierto' }),
    ).toEqual({ reasons: ['position_filled'], internal_note: 'Puesto cubierto' })
  })

  it('T-FE-25.07 el descarte envía la nota recortada', () => {
    expect(
      toWireReject({ reasons: ['other'], internalNote: '  Sin experiencia en Python \n' }),
    ).toEqual({ reasons: ['other'], internal_note: 'Sin experiencia en Python' })
  })
})

const wireFit: Schemas['FitDetail'] = {
  score: 67.86,
  covers_all_required_skills: true,
  computed_at: '2026-11-25T10:00:00Z',
  required: { covered: 2, total: 2 },
  preferred: { covered: 0, total: 1 },
  requirements: [
    {
      skill: { slug: 'fastapi', name: 'FastAPI', category: 'framework' },
      requirement_type: 'required',
      status: 'met',
      repository_count: 3,
      latest_activity_at: '2026-10-02T08:00:00Z',
      evidence_count: 7,
      evidence: [
        {
          repository_full_name: 'laura-dev/tasks-api',
          repository_url: 'https://github.com/laura-dev/tasks-api',
          file_path: 'pyproject.toml',
          evidence_url: 'https://github.com/laura-dev/tasks-api/blob/main/pyproject.toml',
        },
      ],
    },
    {
      skill: { slug: 'docker', name: 'Docker', category: 'tool' },
      requirement_type: 'preferred',
      status: 'declared',
      repository_count: 0,
      latest_activity_at: null,
      evidence_count: 0,
      evidence: [],
    },
  ],
}

describe('mapeo de F3 (T-FE-82, spec 004 §8)', () => {
  it('el resumen traduce fit_score y covers_all_required_skills', () => {
    const summary = fromWireApplicationSummary({
      ...wireSummary,
      fit_score: 25.0,
      covers_all_required_skills: false,
    })

    expect(summary.fitScore).toBe(25)
    expect(summary.coversAllRequiredSkills).toBe(false)
    expect(summary).not.toHaveProperty('fit_score')
  })

  it('el resumen sin calcular conserva los null (no los convierte en 0 ni false)', () => {
    const summary = fromWireApplicationSummary(wireSummary)

    expect(summary.fitScore).toBeNull()
    expect(summary.coversAllRequiredSkills).toBeNull()
  })

  it('el detalle traduce fit completo de snake_case a camelCase, en el orden recibido', () => {
    // La puntuación del detalle solo viene dentro de `fit` (backend plan §6.3).
    const detail = fromWireApplicationDetail({ ...wireDetail, fit: wireFit })

    expect(detail.fitScore).toBe(67.86)
    expect(detail.coversAllRequiredSkills).toBe(true)
    expect(detail.fit).toEqual({
      score: 67.86,
      coversAllRequiredSkills: true,
      computedAt: '2026-11-25T10:00:00Z',
      required: { covered: 2, total: 2 },
      preferred: { covered: 0, total: 1 },
      requirements: [
        {
          skill: { slug: 'fastapi', name: 'FastAPI', category: 'framework' },
          requirementType: 'required',
          status: 'met',
          repositoryCount: 3,
          lastActivityAt: '2026-10-02T08:00:00Z',
          evidenceCount: 7,
          evidence: [
            {
              repositoryFullName: 'laura-dev/tasks-api',
              repositoryUrl: 'https://github.com/laura-dev/tasks-api',
              filePath: 'pyproject.toml',
              evidenceUrl: 'https://github.com/laura-dev/tasks-api/blob/main/pyproject.toml',
            },
          ],
        },
        {
          skill: { slug: 'docker', name: 'Docker', category: 'tool' },
          requirementType: 'preferred',
          status: 'declared',
          repositoryCount: 0,
          lastActivityAt: null,
          evidenceCount: 0,
          evidence: [],
        },
      ],
    })
  })

  it('el detalle con fit: null lo deja en null, y la puntuación y la cobertura también', () => {
    const detail = fromWireApplicationDetail(wireDetail)

    expect(detail.fit).toBeNull()
    expect(detail.fitScore).toBeNull()
    expect(detail.coversAllRequiredSkills).toBeNull()
  })

  it('latest_activity_at del contrato se lee como lastActivityAt, igual que en la 003', () => {
    const detail = fromWireApplicationDetail({ ...wireDetail, fit: wireFit })

    expect(detail.fit?.requirements[0]).toHaveProperty('lastActivityAt', '2026-10-02T08:00:00Z')
    expect(detail.fit?.requirements[0]).not.toHaveProperty('latestActivityAt')
    expect(detail.fit?.requirements[0]).not.toHaveProperty('unverifiedEvidenceCount')
  })

  it('el seguimiento no tiene campos de F3 aunque la API los enviara por error', () => {
    const tracking = fromWireTracking({
      job_opening: { id: 'j-1', title: 'Data analyst', status: 'published' },
      applied_at: '2026-11-18T09:00:00Z',
      stage: 'in_review',
      declared_skills: [],
      analysis_status: 'completed',
      analysis_error: null,
      ownership_challenge_code: null,
      verified_profile: { account: null, detected_skills: [], declared_only_skills: [] },
      ...({ fit_score: 67.86, covers_all_required_skills: true, fit: wireFit } as object),
      feedback: null,
    } as Schemas['ApplicationTracking'])

    expect(tracking).not.toHaveProperty('fitScore')
    expect(tracking).not.toHaveProperty('coversAllRequiredSkills')
    expect(tracking).not.toHaveProperty('fit')
    expect(JSON.stringify(tracking)).not.toContain('67.86')
  })
})

describe('mapeo de F6 (T-FE-114)', () => {
  const wireFeedback: Schemas['RecruiterFeedback'] = {
    text: 'Gracias por postularte.\nTu fortaleza: Python.',
    source: 'template',
    fallback_reason: 'llm_timeout',
    generated_without_analysis: true,
    learning_path_shortened: false,
    generated_at: '2026-11-24T10:00:00Z',
    edited: true,
    published_at: null,
  }

  const wireTracking: Schemas['ApplicationTracking'] = {
    job_opening: { id: 'j-1', title: 'Data analyst', status: 'published' },
    applied_at: '2026-11-18T09:00:00Z',
    stage: 'rejected',
    declared_skills: [],
    analysis_status: 'completed',
    analysis_error: null,
    ownership_challenge_code: null,
    verified_profile: { account: null, detected_skills: [], declared_only_skills: [] },
    feedback: null,
  }

  it('el detalle traduce el bloque feedback y feedback_overdue a camelCase', () => {
    const detail = fromWireApplicationDetail({
      ...wireDetail,
      feedback_overdue: true,
      feedback: wireFeedback,
    })

    expect(detail.feedbackOverdue).toBe(true)
    expect(detail.feedback).toEqual({
      text: 'Gracias por postularte.\nTu fortaleza: Python.',
      source: 'template',
      fallbackReason: 'llm_timeout',
      generatedWithoutAnalysis: true,
      learningPathShortened: false,
      generatedAt: '2026-11-24T10:00:00Z',
      edited: true,
      publishedAt: null,
    })
  })

  it('el detalle con feedback: null lo deja en null', () => {
    const detail = fromWireApplicationDetail({ ...wireDetail, feedback: null, feedback_overdue: false })
    expect(detail.feedback).toBeNull()
    expect(detail.feedbackOverdue).toBe(false)
  })

  it('RF-F6-02.10 conserva el fallo total: text, source y generated_at nulos', () => {
    const detail = fromWireApplicationDetail({
      ...wireDetail,
      feedback: {
        ...wireFeedback,
        text: null,
        source: null,
        fallback_reason: null,
        generated_at: null,
        edited: false,
      },
    })
    expect(detail.feedback).toMatchObject({ text: null, source: null, generatedAt: null })
  })

  it('el resumen traduce feedback_overdue', () => {
    expect(fromWireApplicationSummary({ ...wireSummary, feedback_overdue: true }).feedbackOverdue).toBe(
      true,
    )
    expect(fromWireApplicationSummary({ ...wireSummary, feedback_overdue: false }).feedbackOverdue).toBe(
      false,
    )
  })

  it('sin los campos de F6 (backend anterior) quedan en false y null', () => {
    expect(fromWireApplicationSummary(wireSummary).feedbackOverdue).toBe(false)
    expect(fromWireApplicationDetail(wireDetail)).toMatchObject({
      feedbackOverdue: false,
      feedback: null,
    })
    expect(fromWireTracking(wireTracking).feedback).toBeNull()
  })

  it('el seguimiento traduce la retroalimentación publicada', () => {
    const tracking = fromWireTracking({
      ...wireTracking,
      feedback: { text: 'Gracias.\nhttps://a.dev', published_at: '2026-11-24T12:00:00Z' },
    })
    expect(tracking.feedback).toEqual({
      text: 'Gracias.\nhttps://a.dev',
      publishedAt: '2026-11-24T12:00:00Z',
    })
  })

  it('CA-F6-04-10 el seguimiento copia solo text y publishedAt aunque la API mande más', () => {
    const tracking = fromWireTracking({
      ...wireTracking,
      feedback: {
        text: 'Gracias.',
        published_at: '2026-11-24T12:00:00Z',
        ...({
          source: 'template',
          fallback_reason: 'output_rejected',
          internal_note: 'NOTA-SECRETA',
          fit_score: 42.5,
        } as object),
      } as Schemas['PublishedFeedback'],
    })

    expect(tracking.feedback).toEqual({ text: 'Gracias.', publishedAt: '2026-11-24T12:00:00Z' })
    expect(Object.keys(tracking.feedback ?? {}).sort()).toEqual(['publishedAt', 'text'])
    const serialized = JSON.stringify(tracking)
    expect(serialized).not.toContain('NOTA-SECRETA')
    expect(serialized).not.toContain('output_rejected')
    expect(serialized).not.toContain('42.5')
    expect(serialized).not.toContain('template')
  })

  it('la verificación de propiedad también lleva el feedback filtrado', () => {
    const response = fromWireOwnershipVerification({
      ...wireTracking,
      feedback: {
        text: 'Gracias.',
        published_at: '2026-11-24T12:00:00Z',
        ...({ internal_note: 'NOTA-SECRETA' } as object),
      } as Schemas['PublishedFeedback'],
      ownership_check: null,
    })
    expect(response.feedback).toEqual({ text: 'Gracias.', publishedAt: '2026-11-24T12:00:00Z' })
  })

  it('guardar y publicar envían { text } tal cual, sin recortar', () => {
    expect(toWireSaveFeedback({ text: '  Hola\n' })).toEqual({ text: '  Hola\n' })
    expect(toWirePublishFeedback({ text: 'Adiós' })).toEqual({ text: 'Adiós' })
  })

  it('generar envía { discard_edits }', () => {
    expect(toWireGenerateFeedback({ discardEdits: true })).toEqual({ discard_edits: true })
    expect(toWireGenerateFeedback({ discardEdits: false })).toEqual({ discard_edits: false })
  })
})
