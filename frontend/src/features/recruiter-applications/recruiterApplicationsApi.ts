import { request } from '../../lib/api/client'
import type { ApiComponents as components } from '../../lib/api/pendingContract'
import {
  fromWireApplicationDetail,
  fromWireApplicationPage,
  toWireGenerateFeedback,
  toWirePublishFeedback,
  toWireReject,
  toWireSaveFeedback,
  toWireStageChange,
  type AdvanceStage,
  type ApplicationDetail,
  type ApplicationPage,
  type ApplicationSort,
  type ApplicationStage,
  type ApplicationSummary,
  type GenerateFeedbackRequest,
  type PublishFeedbackRequest,
  type RejectApplicationRequest,
  type SaveFeedbackRequest,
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

/**
 * Espera de `/reject` y `/feedback/generate` (D-FE-57): el backend puede esperar
 * al LLM 15 s (RNF-BE-14) más la plantilla y la escritura. El resto sigue con
 * los 10 s por defecto del cliente.
 */
export const LONG_REQUEST_TIMEOUT_MS = 30000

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

/**
 * Descarta con motivos y nota interna opcional (CA-F6-01-01). No se puede
 * deshacer. Desde la 005 la respuesta trae ya el borrador de F6 (RF-F6-02.1).
 */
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
      timeoutMs: LONG_REQUEST_TIMEOUT_MS,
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

/** Guarda el borrador (RF-F6-04.1). Responde el detalle completo (D-FE-58). */
export async function saveFeedbackRequest(
  token: string,
  applicationId: string,
  body: SaveFeedbackRequest,
): Promise<ApplicationDetail> {
  return fromWireApplicationDetail(
    await request<Schemas['ApplicationDetail']>(`${applicationPath(applicationId)}/feedback`, {
      method: 'PUT',
      token,
      body: toWireSaveFeedback(body),
    }),
  )
}

/**
 * Genera o regenera el borrador (RF-F6-02.20). Con `discardEdits: false` sobre
 * un borrador editado, el backend responde `409 feedback_has_edits` (RF-F6-02.21).
 */
export async function generateFeedbackRequest(
  token: string,
  applicationId: string,
  body: GenerateFeedbackRequest,
): Promise<ApplicationDetail> {
  return fromWireApplicationDetail(
    await request<Schemas['ApplicationDetail']>(
      `${applicationPath(applicationId)}/feedback/generate`,
      {
        method: 'POST',
        token,
        body: toWireGenerateFeedback(body),
        timeoutMs: LONG_REQUEST_TIMEOUT_MS,
      },
    ),
  )
}

/** Publica el texto enviado, sin guardarlo antes (RF-F6-04.4, D-FE-59). Irreversible. */
export async function publishFeedbackRequest(
  token: string,
  applicationId: string,
  body: PublishFeedbackRequest,
): Promise<ApplicationDetail> {
  return fromWireApplicationDetail(
    await request<Schemas['ApplicationDetail']>(
      `${applicationPath(applicationId)}/feedback/publish`,
      {
        method: 'POST',
        token,
        body: toWirePublishFeedback(body),
      },
    ),
  )
}
