import { useEffect, useId, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { Button } from '../../components/ui/Button'
import { Field } from '../../components/ui/Field'
import { FormError } from '../../components/ui/FormError'
import { controlClassName } from '../../components/ui/control'
import { focusFirstInvalid } from '../../components/ui/focusFirstInvalid'
import { normalizeError } from '../../lib/api/errors'
import type { PreferredLanguage } from '../../lib/api/wire'
import { useTranslation } from '../i18n/useTranslation'
import { SkillPicker } from '../skills/SkillPicker'
import {
  createApplicationRequest,
  type ApplicationCreated,
  type ApplicationCreateRequest,
} from './applicationApi'
import {
  hasFieldErrors,
  localErrorKeys,
  serverErrorKeys,
  type ApplicationFieldErrors,
  type ApplicationFormField,
  type ApplicationServerErrors,
} from './applicationFormErrors'
import {
  hasCodeHostAccount,
  MAX_DECLARED_SKILLS,
  validateApplicationForm,
} from './applicationValidation'

export interface ApplicationFormProps {
  jobOpeningId: string
  onCreated: (created: ApplicationCreated) => void
  /** Id del encabezado que da nombre al formulario. */
  'aria-labelledby'?: string
}

const LANGUAGES: readonly PreferredLanguage[] = ['es', 'en']

/** Identificadores, no prosa: sin corrector ni mayúsculas automáticas. */
const IDENTIFIER_INPUT = {
  autoComplete: 'off',
  autoCapitalize: 'none',
  autoCorrect: 'off',
  spellCheck: false,
} as const

/** Qué errores deja de mostrar un cambio en cada valor. */
const CLEARS: Record<keyof ApplicationCreateRequest, readonly ApplicationFormField[]> = {
  candidateName: ['candidateName'],
  candidateEmail: ['candidateEmail'],
  githubUsername: ['githubUsername', 'evidence', 'repoAnalysisConsent'],
  gitlabUsername: ['gitlabUsername', 'evidence', 'repoAnalysisConsent'],
  declaredSkillIds: ['declaredSkillIds', 'evidence'],
  repoAnalysisConsent: ['repoAnalysisConsent'],
  preferredLanguage: [],
}

function withoutFields(errors: ApplicationFieldErrors, fields: readonly ApplicationFormField[]) {
  const next = { ...errors }
  for (const field of fields) delete next[field]
  return next
}

/**
 * Formulario público de postulación (RF-B-07, spec §13.1).
 *
 * La comprobación previa evita envíos que ya se sabe que fallarán; la API
 * decide el resto. Ante un `503` o un error de red no se toca ningún valor
 * (CA-B-07-14): el estado vive aquí y solo se vacía al desmontar.
 */
export function ApplicationForm({
  jobOpeningId,
  onCreated,
  'aria-labelledby': labelledBy,
}: ApplicationFormProps) {
  const { t, locale } = useTranslation()
  const [values, setValues] = useState<ApplicationCreateRequest>(() => ({
    candidateName: '',
    candidateEmail: '',
    githubUsername: '',
    gitlabUsername: '',
    declaredSkillIds: [],
    // El idioma activo es la mejor suposición; el candidato puede cambiarlo.
    preferredLanguage: locale,
    repoAnalysisConsent: false,
  }))
  const [localErrors, setLocalErrors] = useState<ApplicationFieldErrors>({})
  const [server, setServer] = useState<ApplicationServerErrors | null>(null)
  const [submitting, setSubmitting] = useState(false)
  // El estado tarda un render en llegar al botón; el ref corta el doble clic al instante.
  const inFlight = useRef(false)
  const formRef = useRef<HTMLFormElement>(null)
  const [focusRequest, setFocusRequest] = useState(0)
  const ids = {
    name: useId(),
    email: useId(),
    github: useId(),
    gitlab: useId(),
    consent: useId(),
    evidenceError: useId(),
    skillsHelp: useId(),
    skillsError: useId(),
    languageHelp: useId(),
  }

  useEffect(() => {
    if (focusRequest > 0) focusFirstInvalid(formRef.current)
  }, [focusRequest])

  const hasAccount = hasCodeHostAccount(values)
  const errors: ApplicationFieldErrors = { ...localErrors, ...(server?.fields ?? {}) }
  const errorText = (field: ApplicationFormField) =>
    errors[field]?.map((key) => t(key)).join(' ') || null
  const anyFieldError = hasFieldErrors(errors)
  const formMessage = server?.form ?? (anyFieldError ? 'applications.validation.summary' : null)

  function update<Key extends keyof ApplicationCreateRequest>(
    key: Key,
    value: ApplicationCreateRequest[Key],
  ) {
    setValues((current) => {
      const next = { ...current, [key]: value }
      // Sin cuentas la casilla desaparece y no conserva la marca (CA-B-07-03).
      if (!hasCodeHostAccount(next)) next.repoAnalysisConsent = false
      return next
    })
    setLocalErrors((current) => withoutFields(current, CLEARS[key]))
    setServer((current) =>
      current && { ...current, fields: withoutFields(current.fields, CLEARS[key]) },
    )
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (inFlight.current) return

    const found = localErrorKeys(validateApplicationForm(values))
    setLocalErrors(found)
    setServer(null)
    if (hasFieldErrors(found)) {
      setFocusRequest((count) => count + 1)
      return
    }

    inFlight.current = true
    setSubmitting(true)
    try {
      const created = await createApplicationRequest(jobOpeningId, values)
      onCreated(created)
    } catch (reason) {
      const mapped = serverErrorKeys(normalizeError(reason))
      setServer(mapped)
      if (hasFieldErrors(mapped.fields)) setFocusRequest((count) => count + 1)
    } finally {
      inFlight.current = false
      setSubmitting(false)
    }
  }

  const evidenceError = errorText('evidence')
  const consentError = errorText('repoAnalysisConsent')
  const skillsError = errorText('declaredSkillIds')

  return (
    <form
      ref={formRef}
      method="post"
      noValidate
      aria-labelledby={labelledBy}
      onSubmit={handleSubmit}
      className="flex flex-col gap-6"
    >
      <Field id={ids.name} label={t('applications.fields.candidateName')} error={errorText('candidateName')}>
        <input
          id={ids.name}
          name="candidate_name"
          type="text"
          autoComplete="name"
          required
          value={values.candidateName}
          onChange={(event) => update('candidateName', event.target.value)}
          aria-invalid={Boolean(errors.candidateName)}
          className={`${controlClassName} px-3 py-2`}
        />
      </Field>

      <Field id={ids.email} label={t('applications.fields.candidateEmail')} error={errorText('candidateEmail')}>
        <input
          id={ids.email}
          name="candidate_email"
          type="email"
          autoComplete="email"
          spellCheck={false}
          required
          value={values.candidateEmail}
          onChange={(event) => update('candidateEmail', event.target.value)}
          aria-invalid={Boolean(errors.candidateEmail)}
          className={`${controlClassName} px-3 py-2`}
        />
      </Field>

      <fieldset
        aria-describedby={evidenceError ? ids.evidenceError : undefined}
        data-invalid={evidenceError ? 'true' : undefined}
        className="flex min-w-0 flex-col gap-5 rounded-lg border border-line p-4"
      >
        <legend className="px-2 font-semibold text-fg">{t('applications.fields.evidence')}</legend>
        {evidenceError ? (
          <p id={ids.evidenceError} className="text-sm font-medium text-danger-fg">
            {evidenceError}
          </p>
        ) : null}

        <div className="flex flex-col gap-1 rounded-md bg-sunken p-3 text-xs text-fg-muted">
          <p>{t('ownershipVerification.application.pinnedReposNotice')}</p>
          <p>{t('ownershipVerification.application.personalReposNotice')}</p>
        </div>

        <Field
          id={ids.github}
          label={t('applications.fields.githubUsername')}
          hint={t('applications.fields.accountsHelp')}
          error={errorText('githubUsername')}
        >
          <input
            id={ids.github}
            name="github_username"
            type="text"
            {...IDENTIFIER_INPUT}
            value={values.githubUsername}
            onChange={(event) => update('githubUsername', event.target.value)}
            aria-invalid={Boolean(errors.githubUsername)}
            className={`${controlClassName} px-3 py-2`}
          />
        </Field>

        <Field id={ids.gitlab} label={t('applications.fields.gitlabUsername')} error={errorText('gitlabUsername')}>
          <input
            id={ids.gitlab}
            name="gitlab_username"
            type="text"
            {...IDENTIFIER_INPUT}
            value={values.gitlabUsername}
            onChange={(event) => update('gitlabUsername', event.target.value)}
            aria-invalid={Boolean(errors.gitlabUsername)}
            className={`${controlClassName} px-3 py-2`}
          />
        </Field>

        {hasAccount ? (
          <div className="flex flex-col gap-1">
            <div className="flex items-start gap-2">
              <input
                id={ids.consent}
                name="repo_analysis_consent"
                type="checkbox"
                checked={values.repoAnalysisConsent}
                onChange={(event) => update('repoAnalysisConsent', event.target.checked)}
                aria-invalid={Boolean(consentError)}
                aria-describedby={[`${ids.consent}-help`, consentError ? `${ids.consent}-error` : null]
                  .filter(Boolean)
                  .join(' ')}
                className="mt-1 h-4 w-4 shrink-0 accent-brand"
              />
              <label htmlFor={ids.consent} className="text-fg">
                {t('ownershipVerification.application.consentLabel')}
              </label>
            </div>
            <p id={`${ids.consent}-help`} className="text-xs text-fg-subtle">
              {t('applications.consent.help')}
            </p>
            {consentError ? (
              <p id={`${ids.consent}-error`} className="text-sm text-danger-fg">
                {consentError}
              </p>
            ) : null}
          </div>
        ) : null}

        <fieldset
          aria-describedby={[ids.skillsHelp, skillsError ? ids.skillsError : null].filter(Boolean).join(' ')}
          data-invalid={skillsError ? 'true' : undefined}
          className="flex min-w-0 flex-col gap-3"
        >
          <legend className="font-medium text-fg-muted">{t('applications.fields.declaredSkills')}</legend>
          <p id={ids.skillsHelp} className="text-xs text-fg-subtle">
            {t('applications.fields.declaredSkillsHelp')}{' '}
            <span className="tabular-nums">
              {values.declaredSkillIds.length}/{MAX_DECLARED_SKILLS}
            </span>
          </p>
          {skillsError ? (
            <p id={ids.skillsError} className="text-sm text-danger-fg">
              {skillsError}
            </p>
          ) : null}
          <SkillPicker
            selectedSkillIds={values.declaredSkillIds}
            onSelectionChange={(selected) => update('declaredSkillIds', selected)}
            maxSelected={MAX_DECLARED_SKILLS}
            limitReachedMessage={t('applications.fields.declaredSkillsLimit')}
            invalidSkillIds={server?.unknownSkillIds ?? []}
          />
        </fieldset>
      </fieldset>

      <fieldset aria-describedby={ids.languageHelp} className="flex flex-col gap-2">
        <legend className="text-sm font-medium text-fg-muted">
          {t('applications.fields.preferredLanguage')}
        </legend>
        <p id={ids.languageHelp} className="text-xs text-fg-subtle">
          {t('applications.fields.preferredLanguageHelp')}
        </p>
        <div className="flex flex-wrap gap-x-6 gap-y-2">
          {LANGUAGES.map((language) => (
            <div key={language} className="flex items-center gap-2">
              <input
                id={`${ids.languageHelp}-${language}`}
                name="preferred_language"
                type="radio"
                value={language}
                checked={values.preferredLanguage === language}
                onChange={() => update('preferredLanguage', language)}
                className="h-4 w-4 accent-brand"
              />
              <label htmlFor={`${ids.languageHelp}-${language}`} className="text-fg">
                {t(`applications.languages.${language}`)}
              </label>
            </div>
          ))}
        </div>
      </fieldset>

      {formMessage ? <FormError>{t(formMessage)}</FormError> : null}

      {/* Solo se deshabilita tras un envío válido, para evitar el doble envío. */}
      <Button type="submit" disabled={submitting} className="self-start">
        {submitting ? t('applications.submitting') : t('applications.submit')}
      </Button>
    </form>
  )
}
