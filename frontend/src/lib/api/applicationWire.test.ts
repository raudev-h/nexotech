import { describe, expect, expectTypeOf, it } from 'vitest'
import type { components } from './types.gen'
import {
  fromWireApplicationCreated,
  fromWireApplicationDetail,
  fromWireApplicationPage,
  fromWireApplicationSummary,
  fromWireFieldKey,
  fromWireTracking,
  toWireApplicationCreate,
  toWireReject,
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

const wireSummary: Schemas['ApplicationSummary'] = {
  id: 'a-1',
  candidate_name: 'Laura Pérez',
  created_at: '2026-11-18T09:00:00Z',
  stage: 'interview',
  github_username: 'laura-dev',
  analysis_status: 'pending',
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
  analysis_status: 'pending',
  analysis_error: null,
  analysis_finished_at: null,
  verified_profile: {
    account: {
      username: 'laura-dev',
      ownership_status: 'not_verified',
      ownership_verified_at: null,
    },
    detected_skills: [],
    declared_only_skills: [{ slug: 'python', name: 'Python', category: 'language' }],
  },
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
        ownership_challenge_code: 'a1b2-c3d4-e5',
      }),
    ).toEqual({
      applicationId: 'a-1',
      trackingToken: 'tok',
      jobOpening: { id: 'j-1', title: 'Data analyst' },
    })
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
      ownership_challenge_code: 'a1b2-c3d4-e5',
      verified_profile: {
        account: { ownership_status: 'not_verified' },
        detected_skills: [],
        declared_only_skills: [{ slug: 'python', name: 'Python', category: 'language' }],
      },
    })

    expect(tracking).toEqual({
      jobOpening: { id: 'j-1', title: 'Data analyst', status: 'closed' },
      appliedAt: '2026-11-18T09:00:00Z',
      stage: 'in_review',
      declaredSkills: [{ slug: 'python', name: 'Python' }],
    })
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
