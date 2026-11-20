import { describe, expect, it } from 'vitest'
import type { components } from './types.gen'
import {
  fromWireDetail,
  fromWirePage,
  fromWireSession,
  fromWireSummary,
  toWireCreate,
  toWireUpdate,
} from './wire'

type Schemas = components['schemas']

const python = { id: 's-1', slug: 'python', name: 'Python' }
const docker = { id: 's-2', slug: 'docker', name: 'Docker' }

const wireSummary: Schemas['JobOpeningSummary'] = {
  id: 'j-1',
  title: 'Backend',
  seniority_level: 'semi_senior',
  work_mode: 'remote',
  location: null,
  status: 'published',
  published_at: '2026-11-01T09:00:00Z',
  updated_at: '2026-11-02T09:00:00Z',
  required_skills: [python],
}

const wireDetail: Schemas['JobOpeningDetail'] = {
  ...wireSummary,
  description: 'Una descripción suficientemente larga.',
  preferred_skills: [docker],
  created_at: '2026-10-30T09:00:00Z',
  closed_at: null,
}

describe('adaptadores del contrato real (T-FE-13.02)', () => {
  it('traduce un resumen a nombres de dominio', () => {
    expect(fromWireSummary(wireSummary)).toEqual({
      id: 'j-1',
      title: 'Backend',
      level: 'semi_senior',
      modality: 'remote',
      location: null,
      status: 'published',
      publishedAt: '2026-11-01T09:00:00Z',
      updatedAt: '2026-11-02T09:00:00Z',
      requiredSkills: [python],
    })
  })

  it('une required_skills y preferred_skills en requisitos con su tipo', () => {
    const detail = fromWireDetail(wireDetail)

    expect(detail).toMatchObject({
      description: 'Una descripción suficientemente larga.',
      level: 'semi_senior',
      modality: 'remote',
      createdAt: '2026-10-30T09:00:00Z',
      updatedAt: '2026-11-02T09:00:00Z',
      closedAt: null,
    })
    expect(detail.requirements).toEqual([
      { skill: python, kind: 'required' },
      { skill: docker, kind: 'preferred' },
    ])
  })

  it('traduce la página con page_size', () => {
    expect(fromWirePage({ items: [wireSummary], page: 2, page_size: 10, total: 11 })).toEqual({
      items: [fromWireSummary(wireSummary)],
      page: 2,
      pageSize: 10,
      total: 11,
    })
  })

  it('traduce la sesión del login y usa full_name como nombre visible', () => {
    expect(
      fromWireSession({
        token: 'tok',
        expires_at: '2026-11-19T18:00:00Z',
        recruiter: { id: 'r-1', email: 'a@b.dev', full_name: 'Ana' },
      }),
    ).toEqual({
      token: 'tok',
      expiresAt: '2026-11-19T18:00:00Z',
      recruiter: { id: 'r-1', email: 'a@b.dev', displayName: 'Ana' },
    })
  })

  it('GET /auth/session no trae token: conserva el que ya tenía la sesión', () => {
    const session = fromWireSession(
      {
        expires_at: '2026-11-19T18:00:00Z',
        recruiter: { id: 'r-1', email: 'a@b.dev', full_name: 'Ana' },
      },
      'stored-token',
    )

    expect(session.token).toBe('stored-token')
  })

  it('el alta viaja con seniority_level, work_mode y requirement_type', () => {
    expect(
      toWireCreate({
        title: 'Backend',
        description: 'Una descripción suficientemente larga.',
        level: 'senior',
        modality: 'onsite',
        location: 'Madrid',
        requirements: [{ skillId: 's-1', kind: 'preferred' }],
      }),
    ).toEqual({
      title: 'Backend',
      description: 'Una descripción suficientemente larga.',
      seniority_level: 'senior',
      work_mode: 'onsite',
      location: 'Madrid',
      requirements: [{ skill_id: 's-1', requirement_type: 'preferred' }],
    })
  })

  it('la edición solo envía los campos presentes', () => {
    expect(toWireUpdate({ title: 'Nuevo título' })).toEqual({ title: 'Nuevo título' })
    expect(toWireUpdate({ level: 'junior', location: null })).toEqual({
      seniority_level: 'junior',
      location: null,
    })
    expect(toWireUpdate({ requirements: [{ skillId: 's-2', kind: 'required' }] })).toEqual({
      requirements: [{ skill_id: 's-2', requirement_type: 'required' }],
    })
  })
})
