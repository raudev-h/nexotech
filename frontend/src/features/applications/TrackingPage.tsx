import { useEffect, useState, type ReactNode } from 'react'
import { useDocumentTitle } from '../../app/useDocumentTitle'
import { ErrorState } from '../../components/ui/ErrorState'
import { LoadingState } from '../../components/ui/LoadingState'
import { normalizeError } from '../../lib/api/errors'
import { errorMessageKey, type ErrorMessageCode } from '../i18n/errorMessages'
import { useTranslation } from '../i18n/useTranslation'
import { getTrackingRequest, type ApplicationTracking } from './applicationApi'
import { readTrackingToken } from './trackingLink'

/** Errores con reintento; `application_not_found` es «enlace no válido» y no se reintenta. */
const RETRY_ERROR_CODES = ['service_unavailable', 'network'] as const satisfies readonly ErrorMessageCode[]

type TrackingState =
  | { requestKey: string; kind: 'loaded'; tracking: ApplicationTracking }
  | { requestKey: string; kind: 'invalidLink' }
  | { requestKey: string; kind: 'error'; code: string }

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
 */
export function TrackingPage() {
  const { t, formatDate } = useTranslation()
  const token = readTrackingToken(useLocationHash())
  const [attempt, setAttempt] = useState(0)
  const requestKey = `${token ?? ''}#${attempt}`
  const [state, setState] = useState<TrackingState | null>(null)

  // Título genérico en todos los estados: ni la vacante ni el token (RNF-FE-09).
  useDocumentTitle(t('tracking.title'))

  useEffect(() => {
    if (!token) return
    let active = true

    getTrackingRequest(token)
      .then((tracking) => {
        if (active) setState({ requestKey, kind: 'loaded', tracking })
      })
      .catch((reason: unknown) => {
        if (!active) return
        const { code } = normalizeError(reason)
        setState(
          code === 'application_not_found'
            ? { requestKey, kind: 'invalidLink' }
            : { requestKey, kind: 'error', code },
        )
      })

    return () => {
      active = false
    }
  }, [token, requestKey])

  // Al cambiar de token no se muestra el seguimiento anterior mientras carga.
  const current = state?.requestKey === requestKey ? state : null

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
