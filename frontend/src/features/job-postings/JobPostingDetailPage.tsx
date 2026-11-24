import { useEffect, useRef, useState } from 'react'
import { Link } from '../../app/Link'
import { matchRoute } from '../../app/routes'
import { useRouter } from '../../app/useRouter'
import { Button } from '../../components/ui/Button'
import { ConfirmDialog } from '../../components/ui/ConfirmDialog'
import { ErrorState } from '../../components/ui/ErrorState'
import { FormError } from '../../components/ui/FormError'
import {
  DateValue,
  DetailField,
  RequirementGroups,
} from '../../components/ui/JobPostingDetailParts'
import { LoadingState } from '../../components/ui/LoadingState'
import { StatusBadge } from '../../components/ui/StatusBadge'
import { normalizeError } from '../../lib/api/errors'
import { useAuth } from '../auth/useAuth'
import type { TranslationKey } from '../i18n/i18n'
import { useTranslation } from '../i18n/useTranslation'
import { BackToPanelLink } from './BackToPanelLink'
import {
  canEditJobPosting,
  jobPostingActions,
  jobPostingErrorKey,
  levelKeys,
  modalityKeys,
} from './jobPostingLabels'
import {
  closeJobPostingRequest,
  deleteJobPostingRequest,
  getJobPostingRequest,
  publishJobPostingRequest,
  type JobPostingDetail,
} from './panelApi'
import { useDocumentTitle } from '../../app/useDocumentTitle'

type LifecycleAction = 'publish' | 'close' | 'delete'

type ActionNotice =
  | { tone: 'success'; key: TranslationKey }
  | { tone: 'error'; key: TranslationKey }

/** Errores tras los que el estado mostrado puede estar desfasado y se recarga. */
const RELOAD_ON_ERROR = new Set([
  'invalid_status_transition',
  'job_opening_not_deletable',
  'job_opening_not_found',
])

interface LoadState {
  detail: JobPostingDetail | null
  errorCode: string | null
}

const SECTION_CLASS =
  'mx-auto max-w-3xl rounded-2xl border border-line bg-surface p-8'

export function JobPostingDetailPage() {
  const { t } = useTranslation()
  const { session } = useAuth()
  const { pathname, navigate } = useRouter()
  const jobPostingId = matchRoute(pathname).params.id ?? ''
  const token = session?.token ?? null
  const [state, setState] = useState<LoadState>({ detail: null, errorCode: null })
  const [reloadTick, setReloadTick] = useState(0)
  const [pending, setPending] = useState<LifecycleAction | null>(null)
  const [notice, setNotice] = useState<ActionNotice | null>(null)
  const [confirmingDelete, setConfirmingDelete] = useState(false)
  // Evita una segunda petición antes de que React pinte el botón deshabilitado.
  const pendingRef = useRef(false)

  useEffect(() => {
    if (!token || !jobPostingId) return
    let active = true

    getJobPostingRequest(token, jobPostingId)
      .then((detail) => {
        if (active) setState({ detail, errorCode: null })
      })
      .catch((reason) => {
        if (active) setState({ detail: null, errorCode: normalizeError(reason).code })
      })

    return () => {
      active = false
    }
  }, [token, jobPostingId, reloadTick])

  const { detail, errorCode } = state
  // Si la ruta cambia a otra vacante, no se muestra la anterior mientras carga.
  const current = detail?.id === jobPostingId ? detail : null
  useDocumentTitle(current ? current.title : undefined)

  const retry = () => {
    setState({ detail: null, errorCode: null })
    setReloadTick((tick) => tick + 1)
  }

  // Recarga sin pasar por el estado de carga para no perder el contexto.
  const reloadInPlace = async (sessionToken: string) => {
    try {
      const fresh = await getJobPostingRequest(sessionToken, jobPostingId)
      setState({ detail: fresh, errorCode: null })
    } catch (reason) {
      setState({ detail: null, errorCode: normalizeError(reason).code })
    }
  }

  const runAction = async (action: LifecycleAction) => {
    if (!token || pendingRef.current) return

    pendingRef.current = true
    setPending(action)
    setNotice(null)

    try {
      if (action === 'delete') {
        await deleteJobPostingRequest(token, jobPostingId)
        navigate('/panel')
        return
      }

      // Sin estado optimista: solo se muestra lo que confirma la API.
      const updated =
        action === 'publish'
          ? await publishJobPostingRequest(token, jobPostingId)
          : await closeJobPostingRequest(token, jobPostingId)
      setState({ detail: updated, errorCode: null })
      setNotice({
        tone: 'success',
        key:
          action === 'publish'
            ? 'jobPosting.transitions.published'
            : 'jobPosting.transitions.closed',
      })
    } catch (reason) {
      const { code } = normalizeError(reason)
      if (RELOAD_ON_ERROR.has(code)) await reloadInPlace(token)
      setNotice({ tone: 'error', key: jobPostingErrorKey(code) })
    } finally {
      pendingRef.current = false
      setPending(null)
      setConfirmingDelete(false)
    }
  }

  if (errorCode) {
    return (
      <section data-route="panelJobDetail" className={SECTION_CLASS}>
        <BackToPanelLink />
        <ErrorState
          title={t('common.errorTitle')}
          description={t(jobPostingErrorKey(errorCode))}
          retryLabel={t('common.retry')}
          onRetry={retry}
        />
      </section>
    )
  }

  if (!current) {
    return (
      <section data-route="panelJobDetail" className={SECTION_CLASS}>
        <BackToPanelLink />
        <LoadingState message={t('common.loading')} />
      </section>
    )
  }

  const actions = jobPostingActions(current.status)
  const hasActions = actions.publish || actions.close || actions.delete
  const busy = pending !== null

  return (
    <section data-route="panelJobDetail" className={SECTION_CLASS}>
      <BackToPanelLink />

      <header className="flex flex-wrap items-start justify-between gap-4">
        <h1 className="text-2xl font-bold break-words text-fg">{current.title}</h1>
        <div className="flex flex-wrap gap-3">
          {/* Un borrador no admite postulaciones; una cerrada conserva las suyas (CA-B-09-06). */}
          {current.status !== 'draft' ? (
            <Link
              to={`/panel/jobs/${current.id}/applications`}
              className="rounded-lg border border-line-strong px-4 py-2 font-semibold text-fg hover:bg-hover"
            >
              {t('recruiterApplications.viewApplications')}
            </Link>
          ) : null}
          {canEditJobPosting(current.status) ? (
            <Link
              to={`/panel/jobs/${current.id}/edit`}
              className="rounded-lg bg-brand px-4 py-2 font-semibold text-on-brand hover:bg-brand-hover"
            >
              {t('jobPosting.actions.edit')}
            </Link>
          ) : null}
        </div>
      </header>

      {hasActions ? (
        <div
          role="group"
          aria-label={t('jobPosting.transitions.title')}
          className="mt-6 flex flex-wrap gap-3"
        >
          {actions.publish ? (
            <Button disabled={busy} onClick={() => void runAction('publish')}>
              {pending === 'publish'
                ? t('jobPosting.actions.publishing')
                : t('jobPosting.actions.publish')}
            </Button>
          ) : null}
          {actions.close ? (
            <Button
              variant="secondary"
              disabled={busy}
              onClick={() => void runAction('close')}
            >
              {pending === 'close'
                ? t('jobPosting.actions.closing')
                : t('jobPosting.actions.close')}
            </Button>
          ) : null}
          {actions.delete ? (
            <Button
              variant="danger"
              disabled={busy}
              onClick={() => {
                setNotice(null)
                setConfirmingDelete(true)
              }}
            >
              {t('jobPosting.actions.delete')}
            </Button>
          ) : null}
        </div>
      ) : null}

      {/* Región viva siempre presente para que el cambio se anuncie. */}
      <p role="status" aria-live="polite" className="mt-4 text-success-fg empty:hidden">
        {notice?.tone === 'success' ? t(notice.key) : null}
      </p>
      {notice?.tone === 'error' ? <FormError className="mt-4">{t(notice.key)}</FormError> : null}

      {confirmingDelete ? (
        <ConfirmDialog
          title={t('jobPosting.transitions.deleteTitle')}
          description={t('jobPosting.transitions.deleteDescription')}
          confirmLabel={t('jobPosting.transitions.deleteConfirm')}
          busyLabel={t('jobPosting.actions.deleting')}
          cancelLabel={t('common.cancel')}
          busy={pending === 'delete'}
          onConfirm={() => void runAction('delete')}
          onCancel={() => setConfirmingDelete(false)}
        />
      ) : null}

      <h2 className="mt-8 mb-3 text-lg font-semibold text-fg">
        {t('jobPosting.detail.summary')}
      </h2>
      <dl className="grid gap-4 sm:grid-cols-2">
        <DetailField term="jobPosting.detail.status">
          <StatusBadge status={current.status} />
        </DetailField>
        <DetailField term="jobPosting.form.level">{t(levelKeys[current.level])}</DetailField>
        <DetailField term="jobPosting.form.modality">{t(modalityKeys[current.modality])}</DetailField>
        <DetailField term="jobPosting.form.location">
          {current.location ?? t('jobPosting.detail.noLocation')}
        </DetailField>
        <DetailField term="jobPosting.detail.createdAt">
          <DateValue value={current.createdAt} />
        </DetailField>
        <DetailField term="jobPosting.detail.updatedAt">
          <DateValue value={current.updatedAt} />
        </DetailField>
        {current.publishedAt ? (
          <DetailField term="jobPosting.detail.publishedAt">
            <DateValue value={current.publishedAt} />
          </DetailField>
        ) : null}
        {current.closedAt ? (
          <DetailField term="jobPosting.detail.closedAt">
            <DateValue value={current.closedAt} />
          </DetailField>
        ) : null}
      </dl>

      <h2 className="mt-8 mb-3 text-lg font-semibold text-fg">
        {t('jobPosting.form.description')}
      </h2>
      <p className="break-words whitespace-pre-line text-fg-muted">{current.description}</p>

      <h2 className="mt-8 mb-3 text-lg font-semibold text-fg">
        {t('jobPosting.form.requirements')}
      </h2>
      <RequirementGroups requirements={current.requirements} />
    </section>
  )
}
