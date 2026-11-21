import { useEffect, useRef, useState } from 'react'
import { Link } from '../../app/Link'
import { matchRoute } from '../../app/routes'
import { useRouter } from '../../app/useRouter'
import { withSwapTransition } from '../../app/viewTransition'
import { CTA_PILL_CLASS } from '../../components/ui/cta'
import { ArrowRightIcon } from '../../components/ui/icons'
import { ApplicationSection } from '../applications/ApplicationSection'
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
import { CategoryPill } from '../../components/ui/CategoryPill'
import { MetaRow } from '../../components/ui/MetaRow'
import { PhotoScreen } from '../../components/ui/PhotoScreen'
import { BannerTitle } from './BannerTitle'
import { filtersFromSearch, searchFromFilters } from './filterParams'

interface LoadState {
  requestKey: string
  detail: PublicJobPostingDetail | null
  errorCode: string | null
}


const LOAD_ERROR_CODES = ['service_unavailable', 'network'] as const satisfies readonly ErrorMessageCode[]

function errorKey(code: string): TranslationKey {
  return errorMessageKey(code, LOAD_ERROR_CODES)
}

/** Vuelve a la landing con los filtros con los que se llegó (T-FE-17.06). */
function BackToListLink() {
  const { t } = useTranslation()
  const { search } = useRouter()
  return (
    <Link
      to={`/${searchFromFilters(filtersFromSearch(search))}`}
      className="self-start text-fg-soft underline underline-offset-4 hover:text-fg"
    >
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
  // Vacante cuyo formulario se ve, y vacante cuyo formulario ya se abrió: tras
  // abrirlo una vez sigue montado (oculto) para no perder lo escrito.
  const [applyingTo, setApplyingTo] = useState<string | null>(null)
  const [formOpenedFor, setFormOpenedFor] = useState<string | null>(null)
  const applyButtonRef = useRef<HTMLButtonElement>(null)
  const formHeadingRef = useRef<HTMLHeadingElement>(null)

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

  const showingForm = detail !== null && applyingTo === detail.id

  // Descripción → formulario: la descripción se oculta y el foco va al título
  // del formulario al terminar la transición (sin foco perdido en lo oculto).
  function openForm() {
    if (!detail) return
    const id = detail.id
    withSwapTransition(
      'forward',
      () => {
        setFormOpenedFor(id)
        setApplyingTo(id)
      },
      () => formHeadingRef.current?.focus(),
    )
  }

  function closeForm() {
    withSwapTransition('backward', () => setApplyingTo(null), () => applyButtonRef.current?.focus())
  }

  let body
  if (current?.errorCode === 'job_opening_not_found') {
    // Un borrador o un id inexistente: nunca un estado vacío ni reintento (CA-06-03).
    body = (
      <>
        <h1 className="text-2xl font-bold text-fg">{t('publicJobs.notFoundTitle')}</h1>
        <p className="text-fg-muted">{t('errors.jobPostingNotFound')}</p>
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
      <article className="flex flex-col gap-8">
        {/* Cabecera estilo banner (T-FE-17b.06), como la vacante de la landing. */}
        {/* En la pantalla del formulario solo quedan su título y el formulario. */}
        <div hidden={showingForm}>
          <div className="flex flex-col gap-6">
            <CategoryPill label={t('publicJobs.level')}>{t(levelKeys[detail.level])}</CategoryPill>
            <BannerTitle
              as="h1"
              title={detail.title}
              skills={detail.requirements
                .filter((item) => item.kind === 'required')
                .map((item) => item.skill)}
            />
            <MetaRow modality={detail.modality} location={detail.location} publishedAt={detail.publishedAt} />
          </div>
        </div>

        {detail.status === 'closed' ? (
          // Aviso estático: forma parte del contenido, no es un cambio que anunciar.
          // Sin color propio: se distingue por el icono, el borde y la negrita (T-FE-17.06).
          <p className="flex items-center gap-3 rounded-lg border border-line-strong px-4 py-3 font-semibold text-fg">
            <svg
              aria-hidden="true"
              viewBox="0 0 24 24"
              className="h-5 w-5 shrink-0"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
            >
              <circle cx="12" cy="12" r="9" />
              <path d="M12 7.5v5.5M12 16.5h.01" />
            </svg>
            {t('publicJobs.closedNotice')}
          </p>
        ) : null}

        {/* El atributo `hidden` va en un contenedor sin clases de `display`:
            una utilidad como `flex` lo anularía. */}
        <div hidden={showingForm}>
          <div className="flex flex-col gap-8">
            <div>
              <h2 className="mb-3 text-lg font-semibold text-fg">
                {t('jobPosting.form.description')}
              </h2>
              <p className="max-w-[65ch] text-lg leading-relaxed break-words whitespace-pre-line text-fg-soft">
                {detail.description}
              </p>
            </div>

            <div>
              <h2 className="mb-3 text-lg font-semibold text-fg">
                {t('jobPosting.form.requirements')}
              </h2>
              <RequirementGroups requirements={detail.requirements} />
            </div>

            <div>
              <h2 className="mb-3 text-lg font-semibold text-fg">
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

            {/* Solo una vacante publicada admite postulaciones (RF-B-07); la cerrada
                ya muestra su aviso arriba. */}
            {detail.status === 'published' ? (
              <button ref={applyButtonRef} type="button" onClick={openForm} className={CTA_PILL_CLASS}>
                {t('applications.apply')}
                <span className="sr-only"> {detail.title}</span>
                <ArrowRightIcon className="h-5 w-5" />
              </button>
            ) : null}
          </div>
        </div>

        {detail.status === 'published' && formOpenedFor === detail.id ? (
          <div hidden={!showingForm}>
            <div className="flex flex-col gap-6">
              <button
                type="button"
                onClick={closeForm}
                className="self-start text-fg-soft underline underline-offset-4 hover:text-fg"
              >
                <span aria-hidden="true">← </span>
                {t('applications.backToDescription')}
              </button>
              <ApplicationSection jobOpeningId={detail.id} headingRef={formHeadingRef} />
            </div>
          </div>
        ) : null}
      </article>
    )
  }

  // El contenedor y el enlace de vuelta son estables entre estados, así no se
  // recrean al terminar la carga y no se pierden el foco ni un clic en curso.
  return (
    <PhotoScreen background="descripcionVacante" scrim="left">
      <section data-route="publicJobDetail" className="px-4 pt-36 pb-24 sm:pt-28 lg:px-10">
        {/* Sin caja, sobre el velo y a la izquierda: la derecha de la foto queda
            a la vista en escritorio (T-FE-17b.06). */}
        <div className="flex max-w-[46rem] flex-col gap-8">
          <div hidden={showingForm}>
            <BackToListLink />
          </div>
          {body}
        </div>
      </section>
    </PhotoScreen>
  )
}
