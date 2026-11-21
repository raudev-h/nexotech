import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { Button } from '../../components/ui/Button'
import { Field } from '../../components/ui/Field'
import { FormError } from '../../components/ui/FormError'
import { focusFirstInvalid } from '../../components/ui/focusFirstInvalid'
import type { ApiFailure } from '../../lib/api/errors'
import { errorMessageKey, type ErrorMessageCode } from '../i18n/errorMessages'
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
  TITLE_MAX,
  DESCRIPTION_MAX,
} from './jobPostingValidation'
import { controlClassName } from '../../components/ui/control'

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

/** Encabezado de cada sección del formulario (T-FE-17.10). */
const SECTION_HEADING = 'border-b border-line pb-2 text-lg font-semibold text-fg'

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

const FORM_ERROR_CODES = [
  'html_not_allowed',
  'validation_error',
  'invalid_job_requirements',
  'authentication_required',
  'service_unavailable',
  'network',
] as const satisfies readonly ErrorMessageCode[]

function formErrorKey(failure: ApiFailure): TranslationKey | null {
  // Con errores por campo, el resumen genérico lo pinta el propio formulario.
  if (failure.code === 'validation_error' && failure.fieldErrors) {
    return null
  }

  return errorMessageKey(failure.code, FORM_ERROR_CODES)
}

const FIELD_ERROR_CODES: ReadonlySet<string> = new Set([
  'validation_error',
  'html_not_allowed',
  'invalid_job_requirements',
])

function serverFieldError(
  field: string,
  failure: ApiFailure | null | undefined,
): TranslationKey | null {
  // Solo los errores de validación señalan campos. El 409 real de edición
  // también trae `fields` (los campos bloqueados), pero no son errores de entrada.
  if (
    !failure ||
    (!failure.fieldErrors && !failure.unknownSkillIds) ||
    !FIELD_ERROR_CODES.has(failure.code)
  ) {
    return null
  }

  const codes =
    failure.fieldErrors?.[field] ??
    (field === 'requirements' ? failure.unknownSkillIds : undefined)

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
  const formRef = useRef<HTMLFormElement>(null)
  // Cada envío fallido pide mover el foco al primer error (T-FE-12.02).
  const [focusRequest, setFocusRequest] = useState(0)

  useEffect(() => {
    if (focusRequest > 0) focusFirstInvalid(formRef.current)
  }, [focusRequest])

  // Los errores por campo del servidor también llevan el foco al primero.
  useEffect(() => {
    if (apiError?.fieldErrors) focusFirstInvalid(formRef.current)
  }, [apiError])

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

  // Contador «actual/máximo»; al pasarse, también lo dice con texto (no solo color).
  function counter(length: number, max: number) {
    const over = length > max
    return { text: `${length}/${max}${over ? ` · ${t('jobPosting.form.overLimit')}` : ''}`, over }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()

    if (submitting) {
      return
    }

    const validationErrors = validateJobPosting(values)
    setLocalErrors(validationErrors)

    if (hasJobPostingErrors(validationErrors)) {
      setFocusRequest((count) => count + 1)
      return
    }

    onSubmit(toJobPostingPayload(values))
  }

  return (
    <form ref={formRef} noValidate onSubmit={handleSubmit} className="flex flex-col gap-8">
      <section className="flex flex-col gap-5">
        <h2 className={SECTION_HEADING}>
          {t('jobPosting.form.sectionDetails')}
        </h2>
      <Field
        id="job-title"
        label={t('jobPosting.form.title')}
        hint={t('jobPosting.form.titleHint')}
        counter={counter(values.title.length, TITLE_MAX)}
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
          className={`${controlClassName} px-3 py-2`}
        />
      </Field>

      <Field
        id="job-description"
        label={t('jobPosting.form.description')}
        hint={t('jobPosting.form.descriptionHint')}
        counter={counter(values.description.length, DESCRIPTION_MAX)}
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
          className={`${controlClassName} px-3 py-2`}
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
          className={`${controlClassName} px-3 py-2`}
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
          className={`${controlClassName} px-3 py-2`}
        >
          <option value="">{t('jobPosting.form.modalityPlaceholder')}</option>
          {WORK_MODES.map((modality) => (
            <option key={modality} value={modality}>
              {t(modalityKeys[modality])}
            </option>
          ))}
        </select>
      </Field>
      </section>

      <section className="flex flex-col gap-5">
        <h2 className={SECTION_HEADING}>
          {t('jobPosting.form.sectionLocation')}
        </h2>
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
          className={`${controlClassName} px-3 py-2`}
        />
      </Field>
      </section>

      <section className="flex flex-col gap-5">
        <h2 className={SECTION_HEADING}>
          {t('jobPosting.form.sectionRequirements')}
        </h2>
        <RequirementsEditor
          requirements={values.requirements}
          onChange={(requirements) => update('requirements', requirements)}
          error={errors.requirements ? t(errors.requirements) : null}
          disabled={!isEditable('requirements')}
          legendHidden
        />
      </section>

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
