import { useState } from 'react'
import { useRouter } from '../../app/useRouter'
import { normalizeError, type ApiFailure } from '../../lib/api/errors'
import { useAuth } from '../auth/useAuth'
import { useTranslation } from '../i18n/useTranslation'
import { BackToPanelLink } from './BackToPanelLink'
import { JobPostingForm } from './JobPostingForm'
import type { JobPostingFormValues } from './jobPostingValidation'
import { createJobPostingRequest } from './panelApi'
import { useDocumentTitle } from '../../app/useDocumentTitle'

export function JobPostingFormPage() {
  const { t } = useTranslation()
  useDocumentTitle(t('jobPosting.form.createTitle'))
  const { session } = useAuth()
  const { navigate } = useRouter()
  const [apiError, setApiError] = useState<ApiFailure | null>(null)
  const [submitting, setSubmitting] = useState(false)

  async function handleSubmit(values: JobPostingFormValues) {
    if (!session?.token || submitting) {
      return
    }

    setSubmitting(true)
    setApiError(null)

    try {
      const created = await createJobPostingRequest(session.token, values)
      navigate(`/panel/jobs/${created.id}`)
    } catch (error) {
      setApiError(normalizeError(error))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <section
      data-route="panelJobNew"
      className="mx-auto max-w-2xl rounded-2xl border border-slate-800 bg-slate-900/60 p-8"
    >
      <BackToPanelLink />
      <h1 className="text-2xl font-bold text-slate-100">
        {t('jobPosting.form.createTitle')}
      </h1>
      <p className="mt-2 mb-6 text-slate-300">
        {t('jobPosting.form.createDescription')}
      </p>
      <JobPostingForm
        apiError={apiError}
        submitting={submitting}
        onSubmit={handleSubmit}
      />
    </section>
  )
}
