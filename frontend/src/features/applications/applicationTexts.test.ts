import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { cwd } from 'node:process'
import { describe, expect, it } from 'vitest'
import { translate, type Locale, type TranslationKey } from '../i18n/i18n'

/**
 * Textos del lado del candidato (T-FE-19.06). La paridad general ya la vigila
 * `dictionaryParity.test.ts`; aquí se fija que existan los que necesitan las
 * pantallas de 002 (spec §13.1–§13.3), para que una tarea posterior no tenga
 * que inventarlos.
 */
const REQUIRED_KEYS: TranslationKey[] = [
  'applications.title',
  'applications.fields.candidateName',
  'applications.fields.candidateEmail',
  'applications.fields.githubUsername',
  'applications.fields.accountsHelp',
  'applications.fields.declaredSkills',
  'applications.fields.declaredSkillsHelp',
  'applications.fields.preferredLanguage',
  'applications.fields.preferredLanguageHelp',
  'applications.languages.es',
  'applications.languages.en',
  'applications.consent.label',
  'applications.consent.help',
  'applications.submit',
  'applications.submitting',
  'applications.validation.requiresEvidenceSource',
  'applications.validation.consentRequired',
  'applications.validation.nameRequired',
  'applications.validation.nameTooLong',
  'applications.validation.emailInvalid',
  'applications.validation.tooManySkills',
  'applications.validation.duplicateSkill',
  'applications.validation.unknownSkill',
  'applications.validation.userNotFound',
  'applications.validation.accountIsOrganization',
  'applications.validation.accountUnavailable',
  'applications.errors.codeHostUnavailable',
  'applications.errors.alreadyExists',
  'applications.errors.notAcceptingApplications',
  'applications.confirmation.title',
  'applications.confirmation.description',
  'applications.confirmation.linkLabel',
  'applications.confirmation.copy',
  'applications.confirmation.copied',
  'applications.confirmation.copyFailed',
  'applications.confirmation.notRecoverable',
  'tracking.title',
  'tracking.intro',
  'tracking.jobOpening',
  'tracking.appliedAt',
  'tracking.stage',
  'tracking.declaredSkills',
  'tracking.noDeclaredSkills',
  'tracking.stages.received',
  'tracking.stages.in_review',
  'tracking.stages.rejected',
  'tracking.stageDescriptions.received',
  'tracking.stageDescriptions.in_review',
  'tracking.stageDescriptions.rejected',
  'tracking.invalidLinkTitle',
  'tracking.invalidLink',
]

const LOCALES: Locale[] = ['es', 'en']

describe('textos del candidato (T-FE-19.06)', () => {
  for (const locale of LOCALES) {
    it(`existen en ${locale}`, () => {
      const missing = REQUIRED_KEYS.filter((key) => translate(locale, key) === key)
      expect(missing).toEqual([])
    })
  }

  it('el aviso de enlace irrecuperable se redacta en cada idioma, no se copia', () => {
    expect(translate('es', 'applications.confirmation.notRecoverable')).not.toBe(
      translate('en', 'applications.confirmation.notRecoverable'),
    )
  })
})

// Pausado en la rama de la 003: el contrato simulado de la 003 aún tiene
// `CodeHostProvider = github | gitlab` y su etiqueta `verifiedProfile.provider.gitlab`.
// Se reactiva al adaptar el frontend de la 003 a su spec v0.4 (una sola cuenta,
// sin `provider`), a más tardar en la Fase 6 de su tasks.md.
describe.skip('textos sin GitLab (T-FE-27.03, spec 002 v0.5)', () => {
  for (const locale of LOCALES) {
    it(`ningún texto de ${locale} nombra GitLab ni tiene clave gitlab`, () => {
      const dictionary = readFileSync(resolve(cwd(), `src/locales/${locale}.json`), 'utf8')
      expect(dictionary.toLowerCase()).not.toContain('gitlab')
    })
  }
})
