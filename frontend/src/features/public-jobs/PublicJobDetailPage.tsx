import { useEffect, useState } from 'react'
import { Link } from '../../app/Link'
import { matchRoute } from '../../app/routes'
import { useRouter } from '../../app/useRouter'
import { ErrorState } from '../../components/ui/ErrorState'
import { levelKeys, modalityKeys } from '../../components/ui/jobPostingLabelKeys'
import {
  DateValue,
  DetailField,
  RequirementGroups,
} from '../../components/ui/JobPostingDetailParts'
import { LoadingState } from '../../components/ui/LoadingState'
import { normalizeError } from '../../lib/api/errors'
import type { TranslationKey } from '../i18n/i18n'
import { useTranslation } from '../i18n/useTranslation'
import { errorMessageKey, type ErrorMessageCode } from '../i18n/errorMessages'
import { getPublicJobPostingRequest, type PublicJobPostingDetail } from './publicApi'
import { useDocumentTitle } from '../../app/useDocumentTitle'

interface LoadState {
  requestKey: string
  detail: PublicJobPostingDetail | null
  errorCode: string | null
}

const SECTION_CLASS =
  'mx-auto flex max-w-3xl flex-col gap-6 rounded-2xl border border-slate-800 bg-slate-900/60 p-6 sm:p-8'

const LOAD_ERROR_CODES = ['service_unavailable', 'network'] as const satisfies readonly ErrorMessageCode[]

function errorKey(code: string): TranslationKey {
  return errorMessageKey(code, LOAD_ERROR_CODES)
}

function BackToListLink() {
  const { t } = useTranslation()
  return (
    <Link to="/" className="self-start text-blue-300 underline hover:text-blue-200">
      <span aria-hidden="true">← </span>
      {t('publicJobs.backToList')}
    </Link>
  )
}

/** Detalle público de una vacante `published` o `closed` (RF-B-06). */
export function PublicJobDetailPage() {
  const { t } = useTranslation()
  const { pathname } = useRouter()
  const jobPostingId = matchRoute(pathname).params.id ?? ''
  const [attempt, setAttempt] = useState(0)
  const requestKey = `${jobPostingId}#${attempt}`
  const [state, setState] = useState<LoadState | null>(null)

  useEffect(() => {
    let active = true

    getPublicJobPostingRequest(jobPostingId)
      .then((detail) => {
        if (active) setState({ requestKey, detail, errorCode: null })
      })
      .catch((reason: unknown) => {
        if (active) {
          setState({ requestKey, detail: null, errorCode: normalizeError(reason).code })
        }
      })

    return () => {
      active = false
    }
  }, [jobPostingId, requestKey])

  // Al cambiar de vacante no se muestra la anterior mientras carga la nueva.
  const current = state?.requestKey === requestKey ? state : null
  const detail = current?.detail ?? null

  useDocumentTitle(
    detail
      ? detail.title
      : current?.errorCode === 'job_opening_not_found'
        ? t('publicJobs.notFoundTitle')
        : undefined,
  )

  let body
  if (current?.errorCode === 'job_opening_not_found') {
    // Un borrador o un id inexistente: nunca un estado vacío ni reintento (CA-06-03).
    body = (
      <>
        <h1 className="text-2xl font-bold text-slate-100">{t('publicJobs.notFoundTitle')}</h1>
        <p className="text-slate-300">{t('errors.jobPostingNotFound')}</p>
      </>
    )
  } else if (current?.errorCode) {
    body = (
      <ErrorState
        title={t('common.errorTitle')}
        description={t(errorKey(current.errorCode))}
        retryLabel={t('common.retry')}
        onRetry={() => setAttempt((value) => value + 1)}
      />
    )
  } else if (!detail) {
    body = <LoadingState message={t('common.loading')} />
  } else {
    body = (
      <article className="flex flex-col gap-6">
        <h1 className="text-3xl font-bold text-balance break-words text-slate-100">
          {detail.title}
        </h1>

        {detail.status === 'closed' ? (
          // Aviso estático: forma parte del contenido, no es un cambio que anunciar.
          <p className="rounded-lg border border-amber-500/60 bg-amber-500/10 px-4 py-3 font-semibold text-amber-200">
            {t('publicJobs.closedNotice')}
          </p>
        ) : null}

        <div>
          <h2 className="mb-3 text-lg font-semibold text-slate-100">
            {t('jobPosting.detail.summary')}
          </h2>
          <dl className="grid gap-4 sm:grid-cols-2">
            <DetailField term="jobPosting.form.level">{t(levelKeys[detail.level])}</DetailField>
            <DetailField term="jobPosting.form.modality">
              {t(modalityKeys[detail.modality])}
            </DetailField>
            <DetailField term="jobPosting.form.location">
              {detail.location ?? t('jobPosting.detail.noLocation')}
            </DetailField>
            {detail.publishedAt ? (
              <DetailField term="jobPosting.detail.publishedAt">
                <DateValue value={detail.publishedAt} />
              </DetailField>
            ) : null}
            <DetailField term="jobPosting.detail.updatedAt">
              <DateValue value={detail.updatedAt} />
            </DetailField>
            {detail.closedAt ? (
              <DetailField term="jobPosting.detail.closedAt">
                <DateValue value={detail.closedAt} />
              </DetailField>
            ) : null}
          </dl>
        </div>

        <div>
          <h2 className="mb-3 text-lg font-semibold text-slate-100">
            {t('jobPosting.form.description')}
          </h2>
          <p className="break-words whitespace-pre-line text-slate-200">{detail.description}</p>
        </div>

        <div>
          <h2 className="mb-3 text-lg font-semibold text-slate-100">
            {t('jobPosting.form.requirements')}
          </h2>
          <RequirementGroups requirements={detail.requirements} />
        </div>
      </article>
    )
  }

  // El contenedor y el enlace de vuelta son estables entre estados, así no se
  // recrean al terminar la carga y no se pierden el foco ni un clic en curso.
  return (
    <section data-route="publicJobDetail" className={SECTION_CLASS}>
      <BackToListLink />
      {body}
    </section>
  )
}
