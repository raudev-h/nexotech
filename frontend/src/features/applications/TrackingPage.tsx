import { useEffect, useRef, useState, type ReactNode } from 'react'
import { useDocumentTitle } from '../../app/useDocumentTitle'
import { Button } from '../../components/ui/Button'
import { ErrorState } from '../../components/ui/ErrorState'
import { LoadingState } from '../../components/ui/LoadingState'
import { normalizeError } from '../../lib/api/errors'
import type { OwnershipCheck } from '../../lib/api/wire'
import { errorMessageKey, type ErrorMessageCode } from '../i18n/errorMessages'
import type { TranslationKey } from '../i18n/i18n'
import { useTranslation } from '../i18n/useTranslation'
import { VerifiedProfileView } from '../verified-profile/VerifiedProfileView'
import { useAnalysisPolling } from '../verified-profile/useAnalysisPolling'
import {
  getTrackingRequest,
  verifyOwnershipRequest,
  type ApplicationTracking,
} from './applicationApi'
import { OwnershipVerificationBlock } from './OwnershipVerificationBlock'
import { PublishedFeedback } from './PublishedFeedback'
import { readTrackingToken } from './trackingLink'

/** Errores con reintento; `application_not_found` es «enlace no válido» y no se reintenta. */
const RETRY_ERROR_CODES = ['service_unavailable', 'network'] as const satisfies readonly ErrorMessageCode[]

/** Errores de la verificación que se avisan en el bloque; el `404` es enlace no válido. */
const VERIFY_ERROR_CODES = [
  'too_many_ownership_checks',
  'application_has_no_accounts',
  'code_host_unavailable',
  'network',
] as const satisfies readonly ErrorMessageCode[]

type TrackingState =
  | { requestKey: string; kind: 'loaded'; tracking: ApplicationTracking }
  | { requestKey: string; kind: 'invalidLink' }
  | { requestKey: string; kind: 'error'; code: string }

interface VerificationState {
  check: OwnershipCheck | null
  submitting: boolean
  rateLimited: boolean
  errorKey: TranslationKey | null
}

/** Estado de una carga fallida: un `404` es «enlace no válido», el resto se reintenta. */
function loadErrorState(requestKey: string, reason: unknown): TrackingState {
  const { code } = normalizeError(reason)
  return code === 'application_not_found'
    ? { requestKey, kind: 'invalidLink' }
    : { requestKey, kind: 'error', code }
}

const INITIAL_VERIFICATION: VerificationState = {
  check: null,
  submitting: false,
  rateLimited: false,
  errorKey: null,
}

/**
 * Fragmento actual (`#<token>`). El router no lo expone porque nunca sale del
 * navegador: el token no viaja en la ruta ni en la query (RF-B-08).
 */
function useLocationHash(): string {
  const [hash, setHash] = useState(() => window.location.hash)

  useEffect(() => {
    const update = () => setHash(window.location.hash)
    window.addEventListener('hashchange', update)
    return () => window.removeEventListener('hashchange', update)
  }, [])

  return hash
}

/**
 * Un par término/valor del resumen. Va directamente dentro del `dl`: un `div`
 * más en medio rompe la lista para los lectores de pantalla (T-FE-26.04).
 */
function SummaryField({
  term,
  children,
  className = '',
}: {
  term: string
  children: ReactNode
  className?: string
}) {
  return (
    <div className={`flex flex-col gap-1 ${className}`.trim()}>
      <dt className="text-sm font-medium text-fg-muted">{term}</dt>
      <dd className="text-lg text-fg">{children}</dd>
    </div>
  )
}

/**
 * Seguimiento del candidato (`/tracking#<token>`, spec §13.3). Sin fragmento
 * no se llama a la API; un `404` también es «enlace no válido», sin reintento;
 * la red o un `5xx` dan un error que se puede reintentar.
 *
 * Añade F1: el estado del análisis con sondeo cada 5 s (D-FE-37), el perfil
 * del candidato y el bloque de verificación explícita (D-FE-36). Y F6: la
 * retroalimentación publicada, justo debajo de la etapa que la anuncia.
 */
export function TrackingPage() {
  const { t, formatDate } = useTranslation()
  const token = readTrackingToken(useLocationHash())
  const [attempt, setAttempt] = useState(0)
  const requestKey = `${token ?? ''}#${attempt}`
  const [state, setState] = useState<TrackingState | null>(null)
  // Los resultados de verificación pertenecen a una carga concreta: al cambiar
  // de token o recargar, se descartan sin efecto de reseteo.
  const [verificationStore, setVerificationStore] = useState<{
    key: string
    value: VerificationState
  } | null>(null)
  const verification =
    verificationStore?.key === requestKey ? verificationStore.value : INITIAL_VERIFICATION
  // Evita una segunda verificación antes de que React pinte el botón deshabilitado.
  const verifyingRef = useRef(false)
  // Cada verificación invalida las respuestas de sondeo que ya estaban en vuelo.
  const actionSeqRef = useRef(0)

  // Título genérico en todos los estados: ni la vacante ni el token (RNF-FE-09).
  useDocumentTitle(t('tracking.title'))

  function updateVerification(update: (value: VerificationState) => VerificationState) {
    setVerificationStore((prev) => ({
      key: requestKey,
      value: update(prev?.key === requestKey ? prev.value : INITIAL_VERIFICATION),
    }))
  }

  useEffect(() => {
    if (!token) return
    let active = true

    getTrackingRequest(token)
      .then((tracking) => {
        if (active) setState({ requestKey, kind: 'loaded', tracking })
      })
      .catch((reason: unknown) => {
        if (active) setState(loadErrorState(requestKey, reason))
      })

    return () => {
      active = false
    }
  }, [token, requestKey])

  // Al cambiar de token no se muestra el seguimiento anterior mientras carga.
  const current = state?.requestKey === requestKey ? state : null
  const loadedTracking = current?.kind === 'loaded' ? current.tracking : null

  // Sin datos cargados el estado es terminal: el sondeo solo corre con perfil.
  const pollingState = useAnalysisPolling({
    status: loadedTracking?.analysisStatus ?? 'not_applicable',
    onPoll: () => void pollInPlace(),
  })

  /**
   * Un tick del sondeo: actualiza en su sitio. Un fallo puntual (red, `5xx`)
   * se ignora y lo reintenta el siguiente tick; solo un `404` cambia la página,
   * porque el enlace ya no es válido. Una respuesta que salió antes de una
   * verificación se descarta para no pisar su resultado.
   */
  async function pollInPlace() {
    if (!token || verifyingRef.current) return
    const seq = actionSeqRef.current
    try {
      const tracking = await getTrackingRequest(token)
      if (seq === actionSeqRef.current && !verifyingRef.current) {
        setState({ requestKey, kind: 'loaded', tracking })
      }
    } catch (reason) {
      if (normalizeError(reason).code === 'application_not_found') {
        setState({ requestKey, kind: 'invalidLink' })
      }
    }
  }

  /**
   * «Volver a cargar» tras el fin del sondeo: misma carga, sin cambiar de
   * `requestKey`, así se conserva el estado de la verificación (un `429`
   * sigue bloqueando el botón).
   */
  async function reloadInPlace() {
    if (!token) return
    const seq = actionSeqRef.current
    try {
      const tracking = await getTrackingRequest(token)
      if (seq === actionSeqRef.current) setState({ requestKey, kind: 'loaded', tracking })
    } catch (reason) {
      setState(loadErrorState(requestKey, reason))
    }
  }

  async function handleVerify() {
    if (!token || verifyingRef.current || verification.rateLimited) return
    verifyingRef.current = true
    actionSeqRef.current += 1
    updateVerification((value) => ({ ...value, submitting: true, errorKey: null }))

    try {
      const response = await verifyOwnershipRequest(token)
      // La respuesta es el seguimiento actualizado: se pinta sin recargar.
      setState({ requestKey, kind: 'loaded', tracking: response })
      setVerificationStore({
        key: requestKey,
        value: {
          check: response.ownershipCheck,
          submitting: false,
          rateLimited: false,
          errorKey: null,
        },
      })
    } catch (reason) {
      const { code } = normalizeError(reason)
      if (code === 'application_not_found') {
        setState({ requestKey, kind: 'invalidLink' })
      } else {
        updateVerification((value) => ({
          ...value,
          submitting: false,
          rateLimited: code === 'too_many_ownership_checks',
          errorKey: errorMessageKey(code, VERIFY_ERROR_CODES),
        }))
      }
    } finally {
      verifyingRef.current = false
    }
  }

  let body: ReactNode
  if (!token || current?.kind === 'invalidLink') {
    body = (
      <>
        <h1 className="text-3xl font-bold text-fg">{t('tracking.invalidLinkTitle')}</h1>
        <p className="max-w-[65ch] text-fg-soft">{t('tracking.invalidLink')}</p>
      </>
    )
  } else if (current?.kind === 'error') {
    body = (
      <>
        <h1 className="text-3xl font-bold text-fg">{t('tracking.title')}</h1>
        <ErrorState
          title={t('common.errorTitle')}
          description={t(errorMessageKey(current.code, RETRY_ERROR_CODES))}
          retryLabel={t('common.retry')}
          onRetry={() => setAttempt((value) => value + 1)}
        />
      </>
    )
  } else if (current?.kind === 'loaded') {
    const { tracking } = current
    body = (
      <>
        <h1 className="text-3xl font-bold text-fg">{t('tracking.title')}</h1>
        <p className="max-w-[65ch] text-fg-soft">{t('tracking.intro')}</p>
        <dl className="grid gap-6 sm:grid-cols-2">
          {/* El título de la vacante es un dato: no se traduce. */}
          <SummaryField term={t('tracking.jobOpening')}>{tracking.jobOpening.title}</SummaryField>
          <SummaryField term={t('tracking.appliedAt')}>
            <time dateTime={tracking.appliedAt}>{formatDate(tracking.appliedAt)}</time>
          </SummaryField>
          <SummaryField term={t('tracking.stage')} className="sm:col-span-2">
            <span className="font-semibold">{t(`tracking.stages.${tracking.stage}`)}</span>
            <span className="mt-1 block text-base text-fg-soft">
              {t(`tracking.stageDescriptions.${tracking.stage}`)}
            </span>
          </SummaryField>
          <SummaryField term={t('tracking.declaredSkills')} className="sm:col-span-2">
            {tracking.declaredSkills.length > 0 ? (
              <ul className="flex flex-wrap gap-2">
                {tracking.declaredSkills.map((skill) => (
                  <li
                    key={skill.slug}
                    className="rounded-full border border-line-strong px-3 py-1 text-sm text-fg"
                  >
                    {skill.name}
                  </li>
                ))}
              </ul>
            ) : (
              <span className="text-base text-fg-soft">{t('tracking.noDeclaredSkills')}</span>
            )}
          </SummaryField>
        </dl>

        {/* F6 · solo con la retroalimentación publicada (RF-F6-04.3). */}
        {tracking.feedback ? <PublishedFeedback feedback={tracking.feedback} /> : null}

        <h2 className="text-xl font-semibold text-fg">{t('tracking.analysisTitle')}</h2>
        <VerifiedProfileView
          variant="candidate"
          analysisStatus={tracking.analysisStatus}
          analysisError={tracking.analysisError}
          profile={tracking.verifiedProfile}
        />
        {pollingState === 'timedOut' ? (
          <div className="flex flex-wrap items-center gap-3">
            <p className="text-sm text-fg-muted">{t('analysis.polling.timedOut')}</p>
            <Button variant="secondary" onClick={() => void reloadInPlace()}>
              {t('analysis.polling.reload')}
            </Button>
          </div>
        ) : null}

        {tracking.ownershipChallengeCode ? (
          <OwnershipVerificationBlock
            code={tracking.ownershipChallengeCode}
            account={tracking.verifiedProfile.account}
            check={verification.check}
            submitting={verification.submitting}
            rateLimited={verification.rateLimited}
            errorKey={verification.errorKey}
            onVerify={() => void handleVerify()}
          />
        ) : null}
      </>
    )
  } else {
    body = <LoadingState message={t('common.loading')} />
  }

  return (
    <section data-route="tracking" className="mx-auto flex max-w-3xl flex-col gap-6 px-4 py-12">
      {body}
    </section>
  )
}
