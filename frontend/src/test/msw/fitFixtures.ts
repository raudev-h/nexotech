import type {
  ApplicationFit,
  FitRequirement,
  JobRequirementKind,
  MatchExplanation,
  SkillEvidence,
  VerifiedProfileSkill,
} from '../../lib/api/wire'

/**
 * Candidatos A a E de la spec §7.1 con la vacante de demo "Backend Python
 * semi-senior": FastAPI y PostgreSQL obligatorios, Docker deseable (máximo 7).
 * Datos de dominio provisionales hasta el contrato real (T-FE-82).
 */

export const COMPUTED_AT = '2026-11-20T10:00:00Z'
const LAST_ACTIVITY_AT = '2026-10-02T12:00:00Z'

const FASTAPI: VerifiedProfileSkill = { slug: 'fastapi', name: 'FastAPI', category: 'framework' }
const POSTGRESQL: VerifiedProfileSkill = {
  slug: 'postgresql',
  name: 'PostgreSQL',
  category: 'database',
}
const DOCKER: VerifiedProfileSkill = { slug: 'docker', name: 'Docker', category: 'tool' }

function evidenceFor(skill: string, count: number): SkillEvidence[] {
  return Array.from({ length: count }, (_, index) => ({
    provider: 'github',
    repositoryFullName: `laura-dev/${skill}-${index + 1}`,
    repositoryUrl: `https://github.com/laura-dev/${skill}-${index + 1}`,
    filePath: 'pyproject.toml',
    evidenceUrl: `https://github.com/laura-dev/${skill}-${index + 1}/blob/main/pyproject.toml`,
  }))
}

function requirement(
  skill: VerifiedProfileSkill,
  requirementType: JobRequirementKind,
  status: MatchExplanation,
  extra: Partial<FitRequirement> = {},
): FitRequirement {
  return {
    skill,
    requirementType,
    status,
    repositoryCount: 0,
    lastActivityAt: null,
    evidenceCount: 0,
    unverifiedEvidenceCount: 0,
    evidence: [],
    ...extra,
  }
}

function fit(
  score: number,
  requiredCovered: number,
  preferredCovered: number,
  requirements: FitRequirement[],
): ApplicationFit {
  return {
    score,
    coversAllRequiredSkills: requiredCovered === 2,
    computedAt: COMPUTED_AT,
    required: { covered: requiredCovered, total: 2 },
    preferred: { covered: preferredCovered, total: 1 },
    requirements,
  }
}

/** A: FastAPI `met` (7 evidencias, 5 enlaces), PostgreSQL `partial`, Docker `declared`. */
export const FIT_A = fit(67.86, 2, 0, [
  requirement(FASTAPI, 'required', 'met', {
    repositoryCount: 4,
    lastActivityAt: LAST_ACTIVITY_AT,
    evidenceCount: 7,
    evidence: evidenceFor('fastapi', 5),
  }),
  requirement(POSTGRESQL, 'required', 'partial', {
    repositoryCount: 1,
    lastActivityAt: LAST_ACTIVITY_AT,
    evidenceCount: 1,
    evidence: evidenceFor('postgresql', 1),
  }),
  requirement(DOCKER, 'preferred', 'declared'),
])

/** B: las tres declaradas, sin código. */
export const FIT_B = fit(25.0, 0, 0, [
  requirement(FASTAPI, 'required', 'declared'),
  requirement(POSTGRESQL, 'required', 'declared'),
  requirement(DOCKER, 'preferred', 'declared'),
])

/** C: FastAPI y Docker `met`, PostgreSQL sin evidencia. */
export const FIT_C = fit(57.14, 1, 1, [
  requirement(FASTAPI, 'required', 'met', {
    repositoryCount: 3,
    lastActivityAt: LAST_ACTIVITY_AT,
    evidenceCount: 3,
    evidence: evidenceFor('fastapi', 3),
  }),
  requirement(POSTGRESQL, 'required', 'no_evidence'),
  requirement(DOCKER, 'preferred', 'met', {
    repositoryCount: 2,
    lastActivityAt: LAST_ACTIVITY_AT,
    evidenceCount: 2,
    evidence: evidenceFor('docker', 2),
  }),
])

/** D: nada declarado ni detectado. */
export const FIT_D = fit(0.0, 0, 0, [
  requirement(FASTAPI, 'required', 'no_evidence'),
  requirement(POSTGRESQL, 'required', 'no_evidence'),
  requirement(DOCKER, 'preferred', 'no_evidence'),
])

/** E: el código de A en una cuenta sin verificar; solo Docker declarado. */
export const FIT_E = fit(3.57, 0, 0, [
  requirement(FASTAPI, 'required', 'no_evidence', { unverifiedEvidenceCount: 2 }),
  requirement(POSTGRESQL, 'required', 'no_evidence', { unverifiedEvidenceCount: 1 }),
  requirement(DOCKER, 'preferred', 'declared'),
])

export const FIT_CANDIDATES = { A: FIT_A, B: FIT_B, C: FIT_C, D: FIT_D, E: FIT_E } as const

/** Postulación sin encaje calculado todavía (CA-F3-02-05). */
export const FIT_NOT_COMPUTED: ApplicationFit | null = null

/** Vacante sin deseables: el resumen omite ese segmento (CA-F3-02-11). */
export const FIT_WITHOUT_PREFERRED: ApplicationFit = {
  score: 50.0,
  coversAllRequiredSkills: false,
  computedAt: COMPUTED_AT,
  required: { covered: 1, total: 2 },
  preferred: { covered: 0, total: 0 },
  requirements: [
    requirement(FASTAPI, 'required', 'met', {
      repositoryCount: 2,
      lastActivityAt: LAST_ACTIVITY_AT,
      evidenceCount: 2,
      evidence: evidenceFor('fastapi', 2),
    }),
    requirement(POSTGRESQL, 'required', 'no_evidence'),
  ],
}
