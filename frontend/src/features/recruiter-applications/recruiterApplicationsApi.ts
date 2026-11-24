import { request } from '../../lib/api/client'
import type { ApiComponents as components } from '../../lib/api/pendingContract'
import {
  fromWireApplicationDetail,
  fromWireApplicationPage,
  toWireReject,
  toWireStageChange,
  type AdvanceStage,
  type ApplicationDetail,
  type ApplicationPage,
  type ApplicationSort,
  type ApplicationStage,
  type ApplicationSummary,
  type RejectApplicationRequest,
  type RejectionReason,
} from '../../lib/api/wire'

type Schemas = components['schemas']

export type {
  AdvanceStage,
  ApplicationDetail,
  ApplicationPage,
  ApplicationSort,
  ApplicationStage,
  ApplicationSummary,
  RejectApplicationRequest,
  RejectionReason,
}

/** Tamaño de página del listado ("Cargar más" pide la siguiente). */
export const APPLICATIONS_PAGE_SIZE = 20

export interface ListApplicationsOptions {
  /** Sin etapa no se envía `?stage=`: se listan todas. */
  stage?: ApplicationStage | null
  page?: number
  /**
   * Se envía siempre: la API sigue con `newest` por defecto y el panel abre con
   * `best_fit` (D-FE-49, Q-05).
   */
  sort?: ApplicationSort
  /** Solo con `true` se envía `only_covering_required_skills=true`; nunca `false`. */
  onlyCoveringRequiredSkills?: boolean
}

function applicationPath(applicationId: string) {
  return `/v1/recruiter/applications/${encodeURIComponent(applicationId)}`
}

/** Postulaciones de una vacante en el orden pedido (CA-B-09-02, RF-F3-03). */
export async function listApplicationsRequest(
  token: string,
  jobOpeningId: string,
  {
    stage = null,
    page = 1,
    sort = 'best_fit',
    onlyCoveringRequiredSkills = false,
  }: ListApplicationsOptions = {},
): Promise<ApplicationPage> {
  const params = new URLSearchParams({
    page: String(page),
    page_size: String(APPLICATIONS_PAGE_SIZE),
    sort,
  })
  if (onlyCoveringRequiredSkills) params.set('only_covering_required_skills', 'true')
  if (stage) params.set('stage', stage)

  return fromWireApplicationPage(
    await request<Schemas['Page_ApplicationSummary_']>(
      `/v1/recruiter/job-openings/${encodeURIComponent(jobOpeningId)}/applications?${params.toString()}`,
      { token },
    ),
  )
}

export async function getApplicationRequest(
  token: string,
  applicationId: string,
): Promise<ApplicationDetail> {
  return fromWireApplicationDetail(
    await request<Schemas['ApplicationDetail']>(applicationPath(applicationId), { token }),
  )
}

/**
 * Avanza la etapa (CA-B-09-03). El backend decide: retroceder o mover una
 * postulación descartada da `409 invalid_stage_transition`.
 */
export async function changeStageRequest(
  token: string,
  applicationId: string,
  stage: AdvanceStage,
): Promise<ApplicationDetail> {
  return fromWireApplicationDetail(
    await request<Schemas['ApplicationDetail']>(`${applicationPath(applicationId)}/stage`, {
      method: 'POST',
      token,
      body: toWireStageChange(stage),
    }),
  )
}

/** Descarta con motivos y nota interna opcional (CA-F6-01-01). No se puede deshacer. */
export async function rejectRequest(
  token: string,
  applicationId: string,
  body: RejectApplicationRequest,
): Promise<ApplicationDetail> {
  return fromWireApplicationDetail(
    await request<Schemas['ApplicationDetail']>(`${applicationPath(applicationId)}/reject`, {
      method: 'POST',
      token,
      body: toWireReject(body),
    }),
  )
}

/**
 * Relanza un análisis `failed` (CA-F1-01-12). El `202` trae el detalle en
 * `running`; el backend responde `409 analysis_not_relaunchable` en el resto.
 */
export async function relaunchAnalysisRequest(
  token: string,
  applicationId: string,
): Promise<ApplicationDetail> {
  return fromWireApplicationDetail(
    await request<Schemas['ApplicationDetail']>(`${applicationPath(applicationId)}/analysis`, {
      method: 'POST',
      token,
    }),
  )
}
