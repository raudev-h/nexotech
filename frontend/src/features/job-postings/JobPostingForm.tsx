import { useState } from 'react'
import type { FormEvent } from 'react'
import { Button } from '../../components/ui/Button'
import { Field } from '../../components/ui/Field'
import { FormError } from '../../components/ui/FormError'
import type { ApiFailure } from '../../lib/api/errors'
import type { TranslationKey } from '../i18n/i18n'
import { useTranslation } from '../i18n/useTranslation'
import { RequirementsEditor } from './RequirementsEditor'
import {
  hasJobPostingErrors,
  SENIORITY_LEVELS,
  toJobPostingPayload,
  validateJobPosting,
  WORK_MODES,
  type JobPostingFormInput,
  type JobPostingFormValues,
  type JobPostingValidationErrors,
  type SeniorityLevel,
  type WorkMode,
} from './jobPostingValidation'

export interface JobPostingFormProps {
  initialValues?: JobPostingFormInput
  apiError?: ApiFailure | null
  submitting?: boolean
  onSubmit: (values: JobPostingFormValues) => void
  editableFields?: readonly (keyof JobPostingFormInput)[]
  submitLabel?: TranslationKey
  submittingLabel?: TranslationKey
  showSubmit?: boolean
  onValuesChange?: (values: JobPostingFormInput) => void
}

const inputClasses =
  'rounded-lg border border-white/25 bg-slate-950/40 px-3 py-2 text-slate-100 outline-none transition focus:border-blue-300 focus:ring-2 focus:ring-blue-300/40'

const levelKeys: Record<SeniorityLevel, TranslationKey> = {
  junior: 'jobPosting.level.junior',
  semi_senior: 'jobPosting.level.semiSenior',
  senior: 'jobPosting.level.senior',
}

const modalityKeys: Record<WorkMode, TranslationKey> = {
  remote: 'jobPosting.modality.remote',
  onsite: 'jobPosting.modality.onsite',
  hybrid: 'jobPosting.modality.hybrid',
}

function emptyJobPostingForm(): JobPostingFormInput {
  return {
    title: '',
    description: '',
    level: '',
    modality: '',
    location: '',
    requirements: [],
  }
}

function formErrorKey(failure: ApiFailure): TranslationKey | null {
  switch (failure.code) {
    case 'html_not_allowed':
      return 'errors.htmlNotAllowed'
    case 'validation_error':
      return failure.fieldErrors ? null : 'errors.validation'
    case 'invalid_job_requirements':
      return 'errors.invalidRequirements'
    case 'authentication_required':
      return 'errors.authenticationRequired'
    case 'service_unavailable':
      return 'errors.serviceUnavailable'
    case 'network':
      return 'errors.network'
    default:
      return 'errors.unknown'
  }
}

function serverFieldError(
  field: string,
  failure: ApiFailure | null | undefined,
): TranslationKey | null {
  if (!failure?.fieldErrors) {
    return null
  }

  const codes =
    failure.fieldErrors[field] ??
    (field === 'requirements' ? failure.fieldErrors.unknown_skill_ids : undefined)

  if (!codes || codes.length === 0) {
    return null
  }

  if (failure.code === 'html_not_allowed' || codes.includes('html_not_allowed')) {
    return 'validation.htmlNotAllowed'
  }

  if (codes.includes('missing')) {
    return 'validation.required'
  }

  switch (field) {
    case 'title':
      return 'validation.titleLength'
    case 'description':
      return 'validation.descriptionLength'
    case 'location':
      return 'validation.locationRequired'
    case 'requirements':
      return 'errors.invalidRequirements'
    case 'level':
      return 'validation.invalidLevel'
    case 'modality':
      return 'validation.invalidModality'
    default:
      return 'errors.validation'
  }
}

const ALL_FIELDS: readonly (keyof JobPostingFormInput)[] = [
  'title',
  'description',
  'level',
  'modality',
  'location',
  'requirements',
]

export function JobPostingForm({
  initialValues,
  apiError,
  submitting = false,
  onSubmit,
  editableFields = ALL_FIELDS,
  submitLabel = 'jobPosting.form.create',
  submittingLabel = 'jobPosting.form.creating',
  showSubmit = true,
  onValuesChange,
}: JobPostingFormProps) {
  const { t } = useTranslation()
  const [values, setValues] = useState<JobPostingFormInput>(
    () => initialValues ?? emptyJobPostingForm(),
  )
  const [localErrors, setLocalErrors] = useState<JobPostingValidationErrors>({})

  const serverErrors: JobPostingValidationErrors = {}
  for (const field of [
    'title',
    'description',
    'level',
    'modality',
    'location',
    'requirements',
  ] as const) {
    const error = serverFieldError(field, apiError)
    if (error) serverErrors[field] = error
  }

  const errors: JobPostingValidationErrors = { ...localErrors, ...serverErrors }
  // Con errores de campo se muestra siempre el mismo resumen, sea cual sea
  // el número o el tipo de error; el detalle va junto a cada campo.
  const hasFieldErrors = hasJobPostingErrors(errors)
  const apiFormError = apiError && !hasFieldErrors ? formErrorKey(apiError) : null

  function isEditable(field: keyof JobPostingFormInput): boolean {
    return editableFields.includes(field)
  }

  function update<Key extends keyof JobPostingFormInput>(
    key: Key,
    value: JobPostingFormInput[Key],
  ) {
    const next = { ...values, [key]: value }
    setValues(next)
    onValuesChange?.(next)
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()

    if (submitting) {
      return
    }

    const validationErrors = validateJobPosting(values)
    setLocalErrors(validationErrors)

    if (hasJobPostingErrors(validationErrors)) {
      return
    }

    onSubmit(toJobPostingPayload(values))
  }

  return (
    <form noValidate onSubmit={handleSubmit} className="flex flex-col gap-5">
      <Field
        id="job-title"
        label={t('jobPosting.form.title')}
        hint={t('jobPosting.form.titleHint')}
        error={errors.title ? t(errors.title) : null}
      >
        <input
          id="job-title"
          name="title"
          type="text"
          value={values.title}
          onChange={(event) => update('title', event.target.value)}
          aria-invalid={Boolean(errors.title)}
          disabled={!isEditable('title')}
          className={inputClasses}
        />
      </Field>

      <Field
        id="job-description"
        label={t('jobPosting.form.description')}
        hint={t('jobPosting.form.descriptionHint')}
        error={errors.description ? t(errors.description) : null}
      >
        <textarea
          id="job-description"
          name="description"
          rows={6}
          value={values.description}
          onChange={(event) => update('description', event.target.value)}
          aria-invalid={Boolean(errors.description)}
          disabled={!isEditable('description')}
          className={inputClasses}
        />
      </Field>

      <Field
        id="job-level"
        label={t('jobPosting.form.level')}
        error={errors.level ? t(errors.level) : null}
      >
        <select
          id="job-level"
          name="level"
          value={values.level}
          onChange={(event) => update('level', event.target.value)}
          aria-invalid={Boolean(errors.level)}
          disabled={!isEditable('level')}
          className={inputClasses}
        >
          <option value="">{t('jobPosting.form.levelPlaceholder')}</option>
          {SENIORITY_LEVELS.map((level) => (
            <option key={level} value={level}>
              {t(levelKeys[level])}
            </option>
          ))}
        </select>
      </Field>

      <Field
        id="job-modality"
        label={t('jobPosting.form.modality')}
        error={errors.modality ? t(errors.modality) : null}
      >
        <select
          id="job-modality"
          name="modality"
          value={values.modality}
          onChange={(event) => update('modality', event.target.value)}
          aria-invalid={Boolean(errors.modality)}
          disabled={!isEditable('modality')}
          className={inputClasses}
        >
          <option value="">{t('jobPosting.form.modalityPlaceholder')}</option>
          {WORK_MODES.map((modality) => (
            <option key={modality} value={modality}>
              {t(modalityKeys[modality])}
            </option>
          ))}
        </select>
      </Field>

      <Field
        id="job-location"
        label={t('jobPosting.form.location')}
        hint={t('jobPosting.form.locationHint')}
        error={errors.location ? t(errors.location) : null}
      >
        <input
          id="job-location"
          name="location"
          type="text"
          value={values.location}
          onChange={(event) => update('location', event.target.value)}
          aria-invalid={Boolean(errors.location)}
          disabled={!isEditable('location')}
          className={inputClasses}
        />
      </Field>

      <RequirementsEditor
        requirements={values.requirements}
        onChange={(requirements) => update('requirements', requirements)}
        error={errors.requirements ? t(errors.requirements) : null}
        disabled={!isEditable('requirements')}
      />

      {hasFieldErrors ? (
        <FormError>{t('errors.validation')}</FormError>
      ) : apiFormError ? (
        <FormError>{t(apiFormError)}</FormError>
      ) : null}

      {showSubmit ? (
        <Button type="submit" disabled={submitting}>
          {submitting ? t(submittingLabel) : t(submitLabel)}
        </Button>
      ) : null}
    </form>
  )
}
