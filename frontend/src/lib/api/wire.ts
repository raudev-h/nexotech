import type { components } from './types.gen'

/**
 * Frontera con el contrato real (`openapi/openapi.json`, T-FE-13.02).
 *
 * La API habla `snake_case` y nombres de columna (`seniority_level`,
 * `work_mode`, `requirement_type`…). La interfaz trabaja con nombres de dominio
 * estables (`level`, `modality`, `kind`…). Solo este módulo conoce ambos: así un
 * cambio de contrato se absorbe aquí y no en cada pantalla.
 */

type Schemas = components['schemas']

export type SeniorityLevel = Schemas['SeniorityLevel']
export type WorkMode = Schemas['WorkMode']
export type JobPostingStatus = Schemas['JobOpeningStatus']
export type JobRequirementKind = Schemas['RequirementType']
export type SkillCategory = Schemas['SkillCategory']
export type SkillRef = Schemas['SkillRef']
export type Skill = Schemas['SkillOut']

export interface JobRequirement {
  skill: SkillRef
  kind: JobRequirementKind
}

export interface JobRequirementInput {
  skillId: string
  kind: JobRequirementKind
}

export interface JobPostingSummary {
  id: string
  title: string
  level: SeniorityLevel
  modality: WorkMode
  status: JobPostingStatus
  requiredSkills: SkillRef[]
  publishedAt: string | null
  location?: string | null
  updatedAt?: string
}

export interface JobPostingDetail {
  id: string
  title: string
  description: string
  level: SeniorityLevel
  modality: WorkMode
  location: string | null
  status: JobPostingStatus
  requirements: JobRequirement[]
  createdAt: string
  updatedAt: string
  publishedAt: string | null
  closedAt: string | null
}

export interface JobPostingCreateRequest {
  title: string
  description: string
  level: SeniorityLevel
  modality: WorkMode
  location?: string | null
  requirements: JobRequirementInput[]
}

export type JobPostingUpdateRequest = Partial<JobPostingCreateRequest>

export interface JobPostingPage {
  items: JobPostingSummary[]
  page: number
  pageSize: number
  total: number
}

export interface Recruiter {
  id: string
  email: string
  displayName?: string
}

export interface SessionResponse {
  token: string
  expiresAt: string
  recruiter: Recruiter
}

export function fromWireSummary(summary: Schemas['JobOpeningSummary']): JobPostingSummary {
  return {
    id: summary.id,
    title: summary.title,
    level: summary.seniority_level,
    modality: summary.work_mode,
    location: summary.location ?? null,
    status: summary.status,
    publishedAt: summary.published_at ?? null,
    updatedAt: summary.updated_at,
    requiredSkills: summary.required_skills,
  }
}

/** Une `required_skills` y `preferred_skills` en una sola lista con su tipo. */
export function fromWireDetail(detail: Schemas['JobOpeningDetail']): JobPostingDetail {
  return {
    id: detail.id,
    title: detail.title,
    description: detail.description,
    level: detail.seniority_level,
    modality: detail.work_mode,
    location: detail.location ?? null,
    status: detail.status,
    requirements: [
      ...detail.required_skills.map((skill): JobRequirement => ({ skill, kind: 'required' })),
      ...detail.preferred_skills.map((skill): JobRequirement => ({ skill, kind: 'preferred' })),
    ],
    createdAt: detail.created_at,
    updatedAt: detail.updated_at,
    publishedAt: detail.published_at ?? null,
    closedAt: detail.closed_at ?? null,
  }
}

export function fromWirePage(page: Schemas['Page_JobOpeningSummary_']): JobPostingPage {
  return {
    items: page.items.map(fromWireSummary),
    page: page.page,
    pageSize: page.page_size,
    total: page.total,
  }
}

/**
 * `POST /auth/login` devuelve el token; `GET /auth/session` no, así que se
 * conserva el que ya tenía la sesión.
 */
export function fromWireSession(
  session: Schemas['SessionOut'] | Schemas['SessionInfo'],
  currentToken?: string,
): SessionResponse {
  const token = 'token' in session ? session.token : currentToken

  return {
    token: token ?? '',
    expiresAt: session.expires_at,
    recruiter: {
      id: session.recruiter.id,
      email: session.recruiter.email,
      ...(session.recruiter.full_name ? { displayName: session.recruiter.full_name } : {}),
    },
  }
}

function toWireRequirements(requirements: JobRequirementInput[]): Schemas['RequirementIn'][] {
  return requirements.map((requirement) => ({
    skill_id: requirement.skillId,
    requirement_type: requirement.kind,
  }))
}

export function toWireCreate(body: JobPostingCreateRequest): Schemas['JobOpeningCreate'] {
  return {
    title: body.title,
    description: body.description,
    seniority_level: body.level,
    work_mode: body.modality,
    location: body.location ?? null,
    requirements: toWireRequirements(body.requirements),
  }
}

/** Un `PATCH` parcial: solo viajan los campos presentes (C-07). */
export function toWireUpdate(body: JobPostingUpdateRequest): Schemas['JobOpeningUpdate'] {
  const update: Schemas['JobOpeningUpdate'] = {}
  if (body.title !== undefined) update.title = body.title
  if (body.description !== undefined) update.description = body.description
  if (body.level !== undefined) update.seniority_level = body.level
  if (body.modality !== undefined) update.work_mode = body.modality
  if (body.location !== undefined) update.location = body.location
  if (body.requirements !== undefined) update.requirements = toWireRequirements(body.requirements)
  return update
}

/** Nombres de campo del contrato → nombres del formulario. */
const FIELD_ALIASES: Record<string, string> = {
  seniority_level: 'level',
  work_mode: 'modality',
}

/**
 * `fields` usa rutas de Pydantic (`requirements.0.skill_id`): el formulario
 * solo necesita el campo raíz, con su nombre de dominio.
 */
export function fromWireFieldKey(key: string): string {
  const root = key.split('.')[0] ?? key
  return FIELD_ALIASES[root] ?? root
}
