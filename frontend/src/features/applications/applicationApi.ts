import { request } from '../../lib/api/client'
import type { ApiComponents as components } from '../../lib/api/pendingContract'
import {
  fromWireApplicationCreated,
  fromWireOwnershipVerification,
  fromWireTracking,
  toWireApplicationCreate,
  type ApplicationCreated,
  type ApplicationCreateRequest,
  type ApplicationTracking,
  type OwnershipVerificationResponse,
} from '../../lib/api/wire'

type Schemas = components['schemas']

export type {
  ApplicationCreated,
  ApplicationCreateRequest,
  ApplicationTracking,
  OwnershipVerificationResponse,
}

/**
 * Cabecera del token de seguimiento. El token nunca va en la ruta ni en la
 * query: así no acaba en logs, historiales ni en `Referer` (RF-B-08).
 */
export const TRACKING_TOKEN_HEADER = 'X-Tracking-Token'

/**
 * Postularse (RF-B-07). Es público: no lleva sesión, así que un `401` no
 * puede expulsar a nadie.
 */
export async function createApplicationRequest(
  jobOpeningId: string,
  body: ApplicationCreateRequest,
): Promise<ApplicationCreated> {
  return fromWireApplicationCreated(
    await request<Schemas['ApplicationCreated']>(
      `/v1/job-openings/${encodeURIComponent(jobOpeningId)}/applications`,
      { method: 'POST', body: toWireApplicationCreate(body) },
    ),
  )
}

/** Seguimiento del candidato con el token del enlace (RF-B-08). */
export async function getTrackingRequest(token: string): Promise<ApplicationTracking> {
  return fromWireTracking(
    await request<Schemas['ApplicationTracking']>('/v1/applications/tracking', {
      headers: { [TRACKING_TOKEN_HEADER]: token },
    }),
  )
}

/**
 * Verificación de propiedad (RF-F1-06). Público: viaja con el token de
 * seguimiento, sin `Bearer`, y el token nunca se añade a la ruta ni a la query.
 */
export async function verifyOwnershipRequest(
  token: string,
): Promise<OwnershipVerificationResponse> {
  return fromWireOwnershipVerification(
    await request<Schemas['OwnershipVerificationResponse']>(
      '/v1/applications/tracking/ownership-verification',
      {
        method: 'POST',
        headers: { [TRACKING_TOKEN_HEADER]: token },
      },
    ),
  )
}
