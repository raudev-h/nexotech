import { useEffect, useId, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { Link } from '../../app/Link'
import { matchRoute } from '../../app/routes'
import { useDocumentTitle } from '../../app/useDocumentTitle'
import { useRouter } from '../../app/useRouter'
import { Button } from '../../components/ui/Button'
import { Chip } from '../../components/ui/Chip'
import { ConfirmDialog } from '../../components/ui/ConfirmDialog'
import { ErrorState } from '../../components/ui/ErrorState'
import { FormError } from '../../components/ui/FormError'
import { DateValue } from '../../components/ui/JobPostingDetailParts'
import { LoadingState } from '../../components/ui/LoadingState'
import { normalizeError } from '../../lib/api/errors'
import { useAuth } from '../auth/useAuth'
import { DiscardEditsDialog } from '../feedback/DiscardEditsDialog'
import type { FeedbackAction, FeedbackGenerateRequest } from '../feedback/FeedbackEditor'
import { FeedbackOverdueBadge } from '../feedback/FeedbackOverdueBadge'
import { FeedbackSection } from '../feedback/FeedbackSection'
import { PublishFeedbackDialog } from '../feedback/PublishFeedbackDialog'
import { FitExplanation } from '../fit/FitExplanation'
import type { TranslationKey } from '../i18n/i18n'
import { errorMessageKey, type ErrorMessageCode } from '../i18n/errorMessages'
import { useTranslation } from '../i18n/useTranslation'
import { BackToPanelLink } from '../job-postings/BackToPanelLink'
import { AnalysisRelaunchButton } from '../verified-profile/AnalysisRelaunchButton'
import { useAnalysisPolling } from '../verified-profile/useAnalysisPolling'
import { VerifiedProfileView } from '../verified-profile/VerifiedProfileView'
import { listSearchFromReturnState } from './applicationListParams'
import { RejectDialog } from './RejectDialog'
import {
  changeStageRequest,
  generateFeedbackRequest,
  getApplicationRequest,
  publishFeedbackRequest,
  rejectRequest,
  relaunchAnalysisRequest,
  saveFeedbackRequest,
  type AdvanceStage,
  type ApplicationDetail,
  type RejectApplicationRequest,
} from './recruiterApplicationsApi'
import { StageBadge } from './StageBadge'
import { REJECTION_REASON_KEYS, STAGE_LABEL_KEYS } from './stageLabels'
import { rejectErrorKey as actionErrorKey } from './rejectErrors'
import { reachableStages, skipsStages } from './stageTransitions'

/** Errores tras los que lo mostrado puede estar desfasado: se recarga en su sitio (D-FE-28). */
const RELOAD_ON_ERROR = new Set(['invalid_stage_transition', 'application_not_found'])

const RELAUNCH_ERROR_CODES = [
  'analysis_not_relaunchable',
  'service_unavailable',
  'network',
] as const satisfies readonly ErrorMessageCode[]

/**
 * F6 · conflictos tras los que el detalle está desfasado: se recarga en su sitio
 * y se avisa (D-FE-58). `application_not_found` acaba en "no encontrada".
 */
const FEEDBACK_RELOAD_ON_ERROR = new Set([
  'feedback_already_published',
  'application_not_rejected',
  'application_not_found',
])

/** Errores de F6 que se muestran junto al editor, conservando lo escrito. */
const FEEDBACK_ERROR_CODES = [
  'feedback_already_published',
  'feedback_has_edits',
  'application_not_rejected',
  'application_not_found',
  'validation_error',
  'html_not_allowed',
  'service_unavailable',
  'network',
] as const satisfies readonly ErrorMessageCode[]

const FEEDBACK_SUCCESS_KEYS: Record<FeedbackAction, TranslationKey> = {
  save: 'feedback.saved',
  publish: 'feedback.published',
  generate: 'feedback.regenerated',
}

type StageAction = AdvanceStage | 'reject'
type Pending = StageAction | 'relaunch' | FeedbackAction | null

const FEEDBACK_ACTIONS: readonly string[] = ['save', 'publish', 'generate']

function isFeedbackAction(value: Pending): value is FeedbackAction {
  return value !== null && FEEDBACK_ACTIONS.includes(value)
}

type Notice = { tone: 'success' | 'error'; key: TranslationKey }

interface LoadState {
  key: string
  detail: ApplicationDetail | null
  errorCode: string | null
}

const SECTION_CLASS = 'mx-auto flex max-w-3xl flex-col gap-6 rounded-2xl border border-line bg-surface p-8'

function DetailItem({ term, children }: { term: TranslationKey; children: ReactNode }) {
  const { t } = useTranslation()
  return (
    <div className="flex flex-col gap-1">
      <dt className="text-sm text-fg-subtle">{t(term)}</dt>
      <dd className="break-words text-fg">{children}</dd>
    </div>
  )
}

/**
 * Detalle de una postulación del panel (RF-B-09) con avance de etapa
 * (CA-B-09-03/07) y descarte (RF-F6-01). Sin estado optimista: lo que se ve
 * es lo que devuelve la API, y un `409` recarga en su sitio y avisa (D-FE-28).
 * Incluye el perfil verificado (RF-F1-04), el relanzamiento de un análisis
 * `failed` (CA-F1-01-12) y el sondeo mientras el análisis no termina
 * (CA-F1-04-07). La verificación de propiedad nunca se lanza desde aquí.
 * El bloque de encaje (004, D-FE-44) sale del mismo detalle: se sustituye con
 * la respuesta de `/stage` y `/reject` (D-FE-53) y con cada sondeo (D-FE-54).
 * La retroalimentación (005) también: `/reject` ya trae el borrador y cada
 * acción de F6 devuelve el detalle completo (D-FE-58).
 */
export function ApplicationDetailPage() {
  const { t } = useTranslation()
  const { session } = useAuth()
  const token = session?.token ?? null
  const { pathname, state: routerState } = useRouter()
  const listSearch = listSearchFromReturnState(routerState)
  const applicationId = matchRoute(pathname).params.id ?? ''
  const [attempt, setAttempt] = useState(0)
  const loadKey = `${applicationId}#${attempt}`
  const [state, setState] = useState<LoadState | null>(null)
  const [pending, setPending] = useState<Pending>(null)
  const [notice, setNotice] = useState<Notice | null>(null)
  const [confirmingStage, setConfirmingStage] = useState<AdvanceStage | null>(null)
  const [rejecting, setRejecting] = useState(false)
  const [rejectErrorKey, setRejectErrorKey] = useState<TranslationKey | null>(null)
  const [focusTick, setFocusTick] = useState(0)
  // F6 · texto que se va a publicar (diálogo abierto), diálogo de descartar
  // cambios, error junto al editor y acciones propias terminadas (D-FE-62).
  const [publishingText, setPublishingText] = useState<string | null>(null)
  const [confirmingDiscard, setConfirmingDiscard] = useState(false)
  const [feedbackErrorKey, setFeedbackErrorKey] = useState<TranslationKey | null>(null)
  const [feedbackActionCount, setFeedbackActionCount] = useState(0)
  // Evita una segunda petición antes de que React pinte los botones deshabilitados.
  const pendingRef = useRef(false)
  // Cada acción invalida las respuestas de sondeo que ya estaban en vuelo.
  const actionSeqRef = useRef(0)
  const headingRef = useRef<HTMLHeadingElement>(null)
  const skillsId = useId()
  const profileId = useId()
  const fitId = useId()

  useEffect(() => {
    if (!token || !applicationId) return
    let active = true
    getApplicationRequest(token, applicationId)
      .then((detail) => {
        if (active) setState({ key: loadKey, detail, errorCode: null })
      })
      .catch((reason: unknown) => {
        if (active) setState({ key: loadKey, detail: null, errorCode: normalizeError(reason).code })
      })
    return () => {
      active = false
    }
  }, [token, applicationId, loadKey])

  // Tras un cambio, el botón pulsado puede desaparecer: el foco vuelve al título.
  useEffect(() => {
    if (focusTick > 0) headingRef.current?.focus()
  }, [focusTick])

  const current = state?.key === loadKey ? state : null
  const detail = current?.detail ?? null
  useDocumentTitle(detail ? `${detail.candidateName} · ${t('recruiterApplications.title')}` : undefined)

  // Sin detalle cargado el estado es terminal: solo se sondea con datos.
  const pollingState = useAnalysisPolling({
    status: detail?.analysisStatus ?? 'not_applicable',
    onPoll: () => void pollInPlace(),
  })

  function showDetail(next: ApplicationDetail) {
    setState({ key: loadKey, detail: next, errorCode: null })
  }

  // Recarga sin pasar por el estado de carga para no perder el contexto.
  async function reloadInPlace(sessionToken: string) {
    try {
      showDetail(await getApplicationRequest(sessionToken, applicationId))
    } catch (reason) {
      setState({ key: loadKey, detail: null, errorCode: normalizeError(reason).code })
    }
  }

  // Un fallo puntual del sondeo no tapa el detalle: el siguiente tick reintenta.
  async function pollInPlace() {
    if (!token || pendingRef.current) return
    const seq = actionSeqRef.current
    try {
      const next = await getApplicationRequest(token, applicationId)
      if (seq === actionSeqRef.current && !pendingRef.current) showDetail(next)
    } catch {
      // Se ignora a propósito.
    }
  }

  async function relaunch() {
    if (!token || pendingRef.current) return
    pendingRef.current = true
    actionSeqRef.current += 1
    setPending('relaunch')
    setNotice(null)

    try {
      showDetail(await relaunchAnalysisRequest(token, applicationId))
      setNotice({ tone: 'success', key: 'analysis.relaunched' })
      setFocusTick((tick) => tick + 1)
    } catch (reason) {
      const { code } = normalizeError(reason)
      if (code === 'application_not_found') {
        setState({ key: loadKey, detail: null, errorCode: code })
      } else {
        // Con `409` el estado ya cambió en el servidor: se recarga en su sitio.
        if (code === 'analysis_not_relaunchable') await reloadInPlace(token)
        setNotice({ tone: 'error', key: errorMessageKey(code, RELAUNCH_ERROR_CODES) })
        setFocusTick((tick) => tick + 1)
      }
    } finally {
      pendingRef.current = false
      setPending(null)
    }
  }

  async function run(action: StageAction, body?: RejectApplicationRequest) {
    if (!token || pendingRef.current) return
    pendingRef.current = true
    actionSeqRef.current += 1
    setPending(action)
    setNotice(null)
    setRejectErrorKey(null)

    try {
      const updated =
        action === 'reject' && body
          ? await rejectRequest(token, applicationId, body)
          : await changeStageRequest(token, applicationId, action as AdvanceStage)
      showDetail(updated)
      setNotice({
        tone: 'success',
        key:
          action === 'reject'
            ? 'recruiterApplications.transitions.rejected'
            : 'recruiterApplications.transitions.stageChanged',
      })
      setRejecting(false)
      setFocusTick((tick) => tick + 1)
    } catch (reason) {
      const failure = normalizeError(reason)
      const { code } = failure
      const key = actionErrorKey(failure)
      if (RELOAD_ON_ERROR.has(code)) {
        await reloadInPlace(token)
        setRejecting(false)
        setNotice({ tone: 'error', key })
        setFocusTick((tick) => tick + 1)
      } else if (action === 'reject') {
        // Se conserva lo escrito en el diálogo.
        setRejectErrorKey(key)
      } else {
        setNotice({ tone: 'error', key })
      }
    } finally {
      pendingRef.current = false
      setPending(null)
      setConfirmingStage(null)
    }
  }

  /**
   * Guardar, publicar y generar comparten el cerrojo de las acciones de etapa
   * (D-FE-55, D-FE-67) y sustituyen el detalle por la respuesta (D-FE-58).
   */
  async function runFeedback(
    action: FeedbackAction,
    send: (sessionToken: string) => Promise<ApplicationDetail>,
  ) {
    if (!token || pendingRef.current) return
    pendingRef.current = true
    actionSeqRef.current += 1
    setPending(action)
    setNotice(null)
    setFeedbackErrorKey(null)

    try {
      showDetail(await send(token))
      setFeedbackActionCount((count) => count + 1)
      setNotice({ tone: 'success', key: FEEDBACK_SUCCESS_KEYS[action] })
      setPublishingText(null)
      setConfirmingDiscard(false)
      // Tras publicar desaparecen los botones: el foco vuelve al título.
      if (action === 'publish') setFocusTick((tick) => tick + 1)
    } catch (reason) {
      const { code } = normalizeError(reason)
      setPublishingText(null)
      if (code === 'feedback_has_edits') {
        // RF-F6-02.21: se pide confirmación y se repite con `discard_edits: true`.
        setConfirmingDiscard(true)
      } else if (FEEDBACK_RELOAD_ON_ERROR.has(code)) {
        setConfirmingDiscard(false)
        await reloadInPlace(token)
        setFeedbackActionCount((count) => count + 1)
        setNotice({ tone: 'error', key: errorMessageKey(code, FEEDBACK_ERROR_CODES) })
        setFocusTick((tick) => tick + 1)
      } else {
        // 422, 503 o red: el error va junto al campo y el editor no cambia.
        setConfirmingDiscard(false)
        setFeedbackErrorKey(errorMessageKey(code, FEEDBACK_ERROR_CODES))
      }
    } finally {
      pendingRef.current = false
      setPending(null)
    }
  }

  function saveFeedback(text: string) {
    void runFeedback('save', (sessionToken) =>
      saveFeedbackRequest(sessionToken, applicationId, { text }),
    )
  }

  /** Publicar envía el texto del editor tal cual, tras confirmar (D-FE-59, D-FE-66). */
  function publishFeedback(text: string) {
    void runFeedback('publish', (sessionToken) =>
      publishFeedbackRequest(sessionToken, applicationId, { text }),
    )
  }

  function generateFeedback(discardEdits: boolean) {
    void runFeedback('generate', (sessionToken) =>
      generateFeedbackRequest(sessionToken, applicationId, { discardEdits }),
    )
  }

  /** D-FE-61: con cambios sin guardar se confirma antes; si no, se prueba sin descartar. */
  function requestGenerate({ hasUnsavedChanges }: FeedbackGenerateRequest) {
    setNotice(null)
    setFeedbackErrorKey(null)
    if (hasUnsavedChanges) setConfirmingDiscard(true)
    else generateFeedback(false)
  }

  function advance(stage: AdvanceStage) {
    if (!detail) return
    setNotice(null)
    if (skipsStages(detail.stage, stage)) setConfirmingStage(stage)
    else void run(stage)
  }

  if (current?.errorCode) {
    const notFound = current.errorCode === 'application_not_found'
    // Un fallo de carga nunca se presenta como "encaje sin calcular" (CA-F3-02-09).
    return (
      <section data-route="panelApplicationDetail" className={SECTION_CLASS}>
        <BackToPanelLink />
        <ErrorState
          title={notFound ? t('common.notFoundTitle') : t('common.errorTitle')}
          description={notFound ? t('recruiterApplications.notFound') : t('fit.errorState')}
          retryLabel={notFound ? t('common.retry') : t('fit.retry')}
          onRetry={() => {
            setNotice(null)
            setAttempt((value) => value + 1)
          }}
        />
      </section>
    )
  }

  if (!detail) {
    return (
      <section data-route="panelApplicationDetail" className={SECTION_CLASS}>
        <BackToPanelLink />
        <LoadingState message={t('common.loading')} />
      </section>
    )
  }

  const nextStages = reachableStages(detail.stage) as AdvanceStage[]
  const canReject = detail.stage !== 'rejected'
  const busy = pending !== null

  return (
    <section data-route="panelApplicationDetail" className={SECTION_CLASS}>
      <Link
        to={`/panel/jobs/${detail.jobOpening.id}/applications${listSearch}`}
        className="self-start text-link underline hover:text-link-hover"
      >
        <span aria-hidden="true">← </span>
        {t('recruiterApplications.backToList')}
      </Link>

      <header className="flex flex-col gap-2">
        <p className="text-sm font-semibold tracking-wide text-fg-muted uppercase">
          {t('recruiterApplications.title')} · {detail.jobOpening.title}
        </p>
        <h1
          ref={headingRef}
          tabIndex={-1}
          className="rounded text-2xl font-bold break-words text-fg focus:outline-none focus-visible:ring-2 focus-visible:ring-focus"
        >
          {detail.candidateName}
        </h1>
        <div className="flex flex-wrap items-center gap-2">
          <StageBadge stage={detail.stage} />
          <FeedbackOverdueBadge overdue={detail.feedbackOverdue} />
        </div>
      </header>

      {nextStages.length > 0 || canReject ? (
        <div role="group" aria-label={t('recruiterApplications.actions.title')} className="flex flex-wrap gap-3">
          {nextStages.map((stage, index) => (
            <Button
              key={stage}
              variant={index === 0 ? 'primary' : 'secondary'}
              disabled={busy}
              onClick={() => advance(stage)}
            >
              {pending === stage
                ? t('recruiterApplications.actions.advancing')
                : t(`recruiterApplications.actions.advanceTo.${stage}` as TranslationKey)}
            </Button>
          ))}
          {canReject ? (
            <Button
              variant="danger"
              disabled={busy}
              onClick={() => {
                setNotice(null)
                setRejectErrorKey(null)
                setRejecting(true)
              }}
            >
              {t('recruiterApplications.actions.reject')}
            </Button>
          ) : null}
        </div>
      ) : null}

      {/* Región viva siempre presente para que el cambio se anuncie. */}
      <p role="status" aria-live="polite" className="text-success-fg empty:hidden">
        {notice?.tone === 'success' ? t(notice.key) : null}
      </p>
      {notice?.tone === 'error' ? <FormError>{t(notice.key)}</FormError> : null}

      <dl className="grid gap-4 sm:grid-cols-2">
        <DetailItem term="recruiterApplications.detail.email">
          <a href={`mailto:${detail.candidateEmail}`} className="text-link underline hover:text-link-hover">
            {detail.candidateEmail}
          </a>
        </DetailItem>
        <DetailItem term="recruiterApplications.detail.stage">
          {t(STAGE_LABEL_KEYS[detail.stage])}
        </DetailItem>
        <DetailItem term="recruiterApplications.detail.githubUsername">
          {detail.githubUsername ? (
            <span className="font-mono">{detail.githubUsername}</span>
          ) : (
            <span className="text-fg-muted">{t('recruiterApplications.detail.noAccount')}</span>
          )}
        </DetailItem>
        <DetailItem term="recruiterApplications.detail.repoAnalysisConsent">
          {t(
            detail.repoAnalysisConsent
              ? 'recruiterApplications.detail.consentGiven'
              : 'recruiterApplications.detail.consentNotGiven',
          )}
        </DetailItem>
        <DetailItem term="recruiterApplications.detail.preferredLanguage">
          {t(`applications.languages.${detail.preferredLanguage}` as TranslationKey)}
        </DetailItem>
        <DetailItem term="recruiterApplications.detail.createdAt">
          <DateValue value={detail.createdAt} />
        </DetailItem>
        <DetailItem term="recruiterApplications.detail.updatedAt">
          <DateValue value={detail.updatedAt} />
        </DetailItem>
        {detail.stage === 'rejected' ? (
          <>
            <DetailItem term="recruiterApplications.detail.rejectionReasons">
              <ul className="list-inside list-disc">
                {detail.rejectionReasons.map((reason) => (
                  <li key={reason}>{t(REJECTION_REASON_KEYS[reason])}</li>
                ))}
              </ul>
            </DetailItem>
            <DetailItem term="recruiterApplications.detail.internalNote">
              {detail.rejectionInternalNote ? (
                <span className="whitespace-pre-line">{detail.rejectionInternalNote}</span>
              ) : (
                <span className="text-fg-muted">{t('recruiterApplications.detail.noInternalNote')}</span>
              )}
            </DetailItem>
          </>
        ) : null}
      </dl>

      {detail.stage === 'rejected' && detail.feedback ? (
        <FeedbackSection
          feedback={detail.feedback}
          actionCount={feedbackActionCount}
          busy={busy}
          pendingAction={isFeedbackAction(pending) ? pending : null}
          errorKey={feedbackErrorKey}
          onSave={saveFeedback}
          onPublish={(text) => {
            setNotice(null)
            setFeedbackErrorKey(null)
            setPublishingText(text)
          }}
          onGenerate={requestGenerate}
        />
      ) : null}

      <div>
        <h2 id={skillsId} className="mb-2 text-lg font-semibold text-fg">
          {t('recruiterApplications.detail.declaredSkills')}
        </h2>
        {detail.declaredSkills.length > 0 ? (
          <ul aria-labelledby={skillsId} className="flex flex-wrap gap-2">
            {detail.declaredSkills.map((skill) => (
              <li key={skill.slug}>
                <Chip>{skill.name}</Chip>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-fg-muted">{t('recruiterApplications.detail.noDeclaredSkills')}</p>
        )}
      </div>

      <section aria-labelledby={fitId} className="flex flex-col gap-4">
        <h2 id={fitId} className="text-lg font-semibold text-fg">
          {t('recruiterApplications.detail.fitTitle')}
        </h2>
        <FitExplanation fit={detail.fit} analysisStatus={detail.analysisStatus} />
      </section>

      <section aria-labelledby={profileId} className="flex flex-col gap-4">
        <h2 id={profileId} className="text-lg font-semibold text-fg">
          {t('recruiterApplications.detail.verifiedProfileTitle')}
        </h2>
        <VerifiedProfileView
          variant="recruiter"
          analysisStatus={detail.analysisStatus}
          analysisError={detail.analysisError}
          profile={detail.verifiedProfile}
        />
        <div className="self-start">
          <AnalysisRelaunchButton
            status={detail.analysisStatus}
            busy={pending === 'relaunch'}
            onRelaunch={() => void relaunch()}
          />
        </div>
        {pollingState === 'timedOut' ? (
          <div className="flex flex-wrap items-center gap-3">
            <p className="text-sm text-fg-muted">{t('analysis.polling.timedOut')}</p>
            <Button variant="secondary" onClick={() => token && void reloadInPlace(token)}>
              {t('analysis.polling.reload')}
            </Button>
          </div>
        ) : null}
      </section>

      {confirmingStage ? (
        <ConfirmDialog
          title={t('recruiterApplications.skipConfirm.title')}
          description={t('recruiterApplications.skipConfirm.description')}
          confirmLabel={t('recruiterApplications.skipConfirm.confirm')}
          busyLabel={t('recruiterApplications.actions.advancing')}
          cancelLabel={t('common.cancel')}
          confirmVariant="primary"
          busy={pending === confirmingStage}
          onConfirm={() => void run(confirmingStage)}
          onCancel={() => setConfirmingStage(null)}
        >
          <p className="mt-4 flex flex-wrap items-center gap-2 text-fg">
            {t('recruiterApplications.skipConfirm.target')}
            <StageBadge stage={confirmingStage} />
          </p>
        </ConfirmDialog>
      ) : null}

      {publishingText !== null ? (
        <PublishFeedbackDialog
          busy={pending === 'publish'}
          onConfirm={() => publishFeedback(publishingText)}
          onCancel={() => setPublishingText(null)}
        />
      ) : null}

      {confirmingDiscard ? (
        <DiscardEditsDialog
          busy={pending === 'generate'}
          onConfirm={() => generateFeedback(true)}
          onCancel={() => setConfirmingDiscard(false)}
        />
      ) : null}

      {rejecting ? (
        <RejectDialog
          busy={pending === 'reject'}
          errorKey={rejectErrorKey}
          onConfirm={(body) => void run('reject', body)}
          onCancel={() => setRejecting(false)}
        />
      ) : null}
    </section>
  )
}
