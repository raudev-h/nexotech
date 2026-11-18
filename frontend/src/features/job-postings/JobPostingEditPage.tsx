import { useCallback, useEffect, useRef, useState } from 'react'
import { ErrorState } from '../../components/ui/ErrorState'
import { LoadingState } from '../../components/ui/LoadingState'
import { normalizeError } from '../../lib/api/errors'
import { useAuth } from '../auth/useAuth'
import { useTranslation } from '../i18n/useTranslation'
import type { TranslationKey } from '../i18n/i18n'
import { matchRoute } from '../../app/routes'
import { useRouter } from '../../app/useRouter'
import { BackToPanelLink } from './BackToPanelLink'
import { JobPostingForm } from './JobPostingForm'
import { StatusBadge } from '../../components/ui/StatusBadge'
import {
  clearEditorDraft,
  readEditorDraft,
  saveEditorDraft,
  registerActiveEditorDraftProvider,
  type EditorDraftForm,
} from './editorDraftStorage'
import { getJobPostingRequest, updateJobPostingRequest, type JobPostingDetail, type JobPostingUpdateRequest, type JobPostingStatus } from './panelApi'
import { type JobPostingField, type JobPostingFormInput, type JobPostingFormValues } from './jobPostingValidation'

const DRAFT_FIELDS: readonly JobPostingField[] = [
  'title',
  'description',
  'level',
  'modality',
  'location',
  'requirements',
]

const PUBLISHED_FIELDS: readonly JobPostingField[] = ['title', 'description']

const CLOSED_FIELDS: readonly JobPostingField[] = []

function editableFieldsForStatus(status: JobPostingStatus): readonly JobPostingField[] {
  switch (status) {
    case 'draft':
      return DRAFT_FIELDS
    case 'published':
      return PUBLISHED_FIELDS
    case 'closed':
      return CLOSED_FIELDS
    default:
      return CLOSED_FIELDS
  }
}

function formFromDetail(detail: JobPostingDetail): JobPostingFormInput {
  return {
    title: detail.title,
    description: detail.description,
    level: detail.level,
    modality: detail.modality,
    location: detail.location ?? '',
    requirements: detail.requirements.map((requirement) => ({
      skillId: requirement.skill.id,
      kind: requirement.kind,
    })),
  }
}

function formFromDraft(draftForm: EditorDraftForm): JobPostingFormInput {
  return {
    title: draftForm.title,
    description: draftForm.description,
    level: draftForm.level,
    modality: draftForm.modality,
    location: draftForm.location,
    requirements: draftForm.requirements,
  }
}

function formToEditorDraftForm(values: JobPostingFormInput): EditorDraftForm {
  return {
    title: values.title,
    description: values.description,
    level: values.level,
    modality: values.modality,
    location: values.location,
    requirements: values.requirements,
  }
}

function isDirty(values: JobPostingFormInput, detail: JobPostingDetail): boolean {
  const base = formFromDetail(detail)
  if (
    values.title !== base.title ||
    values.description !== base.description ||
    values.level !== base.level ||
    values.modality !== base.modality ||
    values.location !== base.location ||
    values.requirements.length !== base.requirements.length
  ) {
    return true
  }

  for (let i = 0; i < values.requirements.length; i++) {
    const a = values.requirements[i]
    const b = base.requirements[i]
    if (a.skillId !== b.skillId || a.kind !== b.kind) {
      return true
    }
  }

  return false
}

function buildUpdatePayload(
  status: JobPostingStatus,
  values: JobPostingFormValues,
): JobPostingUpdateRequest {
  if (status === 'draft') {
    return {
      title: values.title,
      description: values.description,
      level: values.level,
      modality: values.modality,
      location: values.location,
      requirements: values.requirements,
    }
  }

  if (status === 'published') {
    return {
      title: values.title,
      description: values.description,
    }
  }

  return {}
}

function errorKeyFromCode(code: string): TranslationKey {
  switch (code) {
    case 'job_posting_not_found':
      return 'errors.jobPostingNotFound'
    case 'job_posting_not_editable':
      return 'errors.jobPostingNotEditable'
    case 'service_unavailable':
      return 'errors.serviceUnavailable'
    case 'network':
      return 'errors.network'
    case 'authentication_required':
      return 'errors.authenticationRequired'
    default:
      return 'errors.unknown'
  }
}

export function JobPostingEditPage() {
  const { t } = useTranslation()
  const { session } = useAuth()
  const { pathname } = useRouter()
  const match = matchRoute(pathname)
  const jobPostingId = match.params.id ?? ''
  const token = session?.token ?? null

  interface EditState {
    requestId: number
    detail: JobPostingDetail | null
    errorCode: string | null
  }

  const [state, setState] = useState<EditState>({
    requestId: 0,
    detail: null,
    errorCode: null,
  })
  const [initialValues, setInitialValues] = useState<JobPostingFormInput | null>(null)
  const [apiError, setApiError] = useState<ReturnType<typeof normalizeError> | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [saved, setSaved] = useState(false)
  const [formVersion, setFormVersion] = useState(0)
  const [draftAvailable, setDraftAvailable] = useState(false)
  const [reloadTick, setReloadTick] = useState(0)

  const latestValuesRef = useRef<JobPostingFormInput | null>(null)

  const applyLoaded = useCallback((loaded: JobPostingDetail) => {
    setState((prev) => ({ ...prev, detail: loaded, errorCode: null }))
    const form = formFromDetail(loaded)
    setInitialValues(form)
    latestValuesRef.current = form
    setFormVersion((v) => v + 1)
    setDraftAvailable(readEditorDraft(loaded.id) !== null)
  }, [])

  const reload = useCallback(async () => {
    if (!token || !jobPostingId) return
    try {
      const loaded = await getJobPostingRequest(token, jobPostingId)
      applyLoaded(loaded)
      setDraftAvailable(readEditorDraft(loaded.id) !== null)
    } catch (reason) {
      setState((prev) => ({ ...prev, errorCode: normalizeError(reason).code }))
    }
  }, [token, jobPostingId, applyLoaded])

  useEffect(() => {
    if (!token || !jobPostingId) return
    let active = true

    getJobPostingRequest(token, jobPostingId)
      .then((loaded) => {
        if (active) {
          applyLoaded(loaded)
        }
      })
      .catch((reason) => {
        if (active) {
          setState((prev) => ({
            ...prev,
            errorCode: normalizeError(reason).code,
          }))
        }
      })

    return () => {
      active = false
    }
  }, [token, jobPostingId, reloadTick, applyLoaded])

  const detail = state.detail
  const errorCode = state.errorCode
  const loading = !detail && !errorCode

  useEffect(() => {
    if (!detail) return
    const unregister = registerActiveEditorDraftProvider(() => {
      const values = latestValuesRef.current
      if (!values) return null
      if (!isDirty(values, detail)) return null
      return {
        jobPostingId: detail.id,
        returnTo: `/panel/jobs/${detail.id}/edit`,
        form: formToEditorDraftForm(values),
      }
    })
    return unregister
  }, [detail])

  const handleValuesChange = (values: JobPostingFormInput) => {
    latestValuesRef.current = values
    if (!detail || detail.status === 'closed') return
    if (isDirty(values, detail)) {
      saveEditorDraft({
        jobPostingId: jobPostingId,
        returnTo: `/panel/jobs/${jobPostingId}/edit`,
        form: formToEditorDraftForm(values),
      })
      setDraftAvailable(false)
    } else {
      clearEditorDraft(jobPostingId)
      setDraftAvailable(false)
    }
  }

  const handleRestoreDraft = () => {
    if (!detail) return
    const draft = readEditorDraft(jobPostingId)
    if (!draft) {
      setDraftAvailable(false)
      return
    }
    const values = formFromDraft(draft.form)
    setInitialValues(values)
    latestValuesRef.current = values
    setFormVersion((v) => v + 1)
    setDraftAvailable(false)
    setSaved(false)
  }

  const handleDiscardDraft = () => {
    clearEditorDraft(jobPostingId)
    if (detail) {
      const form = formFromDetail(detail)
      setInitialValues(form)
      latestValuesRef.current = form
      setFormVersion((v) => v + 1)
    }
    setDraftAvailable(false)
  }

  async function handleSubmit(values: JobPostingFormValues) {
    if (!token || !detail || submitting) return
    setSubmitting(true)
    setApiError(null)
    setSaved(false)

    try {
      const updated = await updateJobPostingRequest(
        token,
        detail.id,
        buildUpdatePayload(detail.status, values),
      )
      clearEditorDraft(detail.id)
      setDraftAvailable(false)
      applyLoaded(updated)
      setSaved(true)
    } catch (error) {
      const failure = normalizeError(error)
      setApiError(failure)
      if (failure.code === 'job_posting_not_editable') {
        await reload()
      }
    } finally {
      setSubmitting(false)
    }
  }

  if (loading) {
    return (
      <section
        data-route="panelJobEdit"
        className="mx-auto max-w-2xl rounded-2xl border border-slate-800 bg-slate-900/60 p-8"
      >
        <BackToPanelLink />
        <LoadingState message={t('common.loading')} />
      </section>
    )
  }

  if (errorCode || !detail || !initialValues) {
    return (
      <section
        data-route="panelJobEdit"
        className="mx-auto max-w-2xl rounded-2xl border border-slate-800 bg-slate-900/60 p-8"
      >
        <BackToPanelLink />
        <ErrorState
          title={t('common.errorTitle')}
          description={t(errorKeyFromCode(errorCode ?? 'unknown'))}
          retryLabel={t('common.retry')}
          onRetry={() => setReloadTick((t) => t + 1)}
        />
      </section>
    )
  }

  const editableFields = editableFieldsForStatus(detail.status)
  const showSubmit = detail.status !== 'closed'

  return (
    <section
      data-route="panelJobEdit"
      className="mx-auto max-w-2xl rounded-2xl border border-slate-800 bg-slate-900/60 p-8"
    >
      <BackToPanelLink />
      <div className="flex items-center justify-between gap-4 mb-6">
        <h1 className="text-2xl font-bold text-slate-100">
          {t('jobPosting.form.editTitle')}
        </h1>
        <StatusBadge status={detail.status} />
      </div>
      <p className="mb-6 text-slate-300">
        {t('jobPosting.form.editDescription')}
      </p>

      {detail.status === 'closed' ? (
        <p className="mb-4 rounded-lg border border-red-600/50 bg-red-900/20 p-4 text-red-300">
          {t('jobPosting.form.closedNotice')}
        </p>
      ) : null}

      {draftAvailable ? (
        <div
          className="mb-4 rounded-lg border border-white/20 bg-slate-950/40 p-3 text-sm text-slate-100"
          role="alert"
        >
          <p>{t('jobPosting.form.draftFound')}</p>
          <div className="mt-3 flex gap-2">
            <button
              type="button"
              onClick={handleRestoreDraft}
              className="rounded-lg bg-blue-800 px-3 py-1.5 font-semibold text-white hover:bg-blue-700"
            >
              {t('jobPosting.form.restoreDraft')}
            </button>
            <button
              type="button"
              onClick={handleDiscardDraft}
              className="rounded-lg border border-slate-500 px-3 py-1.5 font-semibold text-slate-100 hover:bg-slate-800"
            >
              {t('jobPosting.form.discardDraft')}
            </button>
          </div>
        </div>
      ) : null}

      {saved ? (
        <div
          className="mb-4 rounded-lg border border-emerald-600/50 bg-emerald-900/20 p-3 text-sm text-emerald-300"
          role="status"
        >
          {t('jobPosting.form.saved')}
        </div>
      ) : null}

      {apiError ? (
        <div
          className="mb-4 rounded-lg border border-red-600/50 bg-red-900/20 p-3 text-sm text-red-300"
          role="alert"
        >
          {t(errorKeyFromCode(apiError.code as string))}
        </div>
      ) : null}

      <JobPostingForm
        key={`${detail.id}:${formVersion}`}
        initialValues={initialValues}
        apiError={apiError ?? undefined}
        submitting={submitting}
        onSubmit={handleSubmit}
        editableFields={editableFields}
        submitLabel="jobPosting.form.save"
        submittingLabel="jobPosting.form.saving"
        showSubmit={showSubmit}
        onValuesChange={handleValuesChange}
      />
    </section>
  )
}