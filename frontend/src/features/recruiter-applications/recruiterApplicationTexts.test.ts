import { describe, expect, it } from 'vitest'
import { translate, type Locale, type TranslationKey } from '../i18n/i18n'

/** Textos del panel de postulaciones (T-FE-19.07, spec §13.4). */
const REQUIRED_KEYS: TranslationKey[] = [
  'recruiterApplications.title',
  'recruiterApplications.viewApplications',
  'recruiterApplications.backToList',
  'recruiterApplications.sort.label',
  'recruiterApplications.pagination.label',
  'recruiterApplications.pagination.previous',
  'recruiterApplications.pagination.next',
  'recruiterApplications.pagination.pageOf',
  'recruiterApplications.notFound',
  'recruiterApplications.filter.label',
  'recruiterApplications.filter.all',
  'recruiterApplications.columns.candidate',
  'recruiterApplications.columns.appliedAt',
  'recruiterApplications.columns.stage',
  'recruiterApplications.columns.accounts',
  'recruiterApplications.stages.received',
  'recruiterApplications.stages.in_review',
  'recruiterApplications.stages.interview',
  'recruiterApplications.stages.offer',
  'recruiterApplications.stages.rejected',
  'recruiterApplications.rejectionReasons.missing_required_skills',
  'recruiterApplications.rejectionReasons.seniority_mismatch',
  'recruiterApplications.rejectionReasons.position_filled',
  'recruiterApplications.rejectionReasons.other',
  'recruiterApplications.detail.candidate',
  'recruiterApplications.detail.email',
  'recruiterApplications.detail.githubUsername',
  'recruiterApplications.detail.gitlabUsername',
  'recruiterApplications.detail.noAccount',
  'recruiterApplications.detail.repoAnalysisConsent',
  'recruiterApplications.detail.consentGiven',
  'recruiterApplications.detail.consentNotGiven',
  'recruiterApplications.detail.preferredLanguage',
  'recruiterApplications.detail.declaredSkills',
  'recruiterApplications.detail.noDeclaredSkills',
  'recruiterApplications.detail.stage',
  'recruiterApplications.detail.rejectionReasons',
  'recruiterApplications.detail.internalNote',
  'recruiterApplications.detail.noInternalNote',
  'recruiterApplications.detail.createdAt',
  'recruiterApplications.detail.updatedAt',
  'recruiterApplications.detail.fitTitle',
  'recruiterApplications.actions.title',
  'recruiterApplications.actions.advanceTo.in_review',
  'recruiterApplications.actions.advanceTo.interview',
  'recruiterApplications.actions.advanceTo.offer',
  'recruiterApplications.actions.advancing',
  'recruiterApplications.actions.reject',
  'recruiterApplications.skipConfirm.title',
  'recruiterApplications.skipConfirm.description',
  'recruiterApplications.skipConfirm.confirm',
  'recruiterApplications.rejectDialog.title',
  'recruiterApplications.rejectDialog.description',
  'recruiterApplications.rejectDialog.irreversible',
  'recruiterApplications.rejectDialog.reasons',
  'recruiterApplications.rejectDialog.internalNote',
  'recruiterApplications.rejectDialog.internalNoteHelp',
  'recruiterApplications.rejectDialog.confirm',
  'recruiterApplications.rejectDialog.rejecting',
  'recruiterApplications.rejectDialog.reasonRequired',
  'recruiterApplications.rejectDialog.noteTooLong',
  'recruiterApplications.transitions.stageChanged',
  'recruiterApplications.transitions.rejected',
  'recruiterApplications.transitions.conflict',
]

const LOCALES: Locale[] = ['es', 'en']

describe('textos del panel de postulaciones (T-FE-19.07)', () => {
  for (const locale of LOCALES) {
    it(`existen en ${locale}`, () => {
      const missing = REQUIRED_KEYS.filter((key) => translate(locale, key) === key)
      expect(missing).toEqual([])
    })
  }

  it('el diálogo de descarte avisa de que no se puede deshacer (CA-F6-01-03)', () => {
    expect(translate('es', 'recruiterApplications.rejectDialog.irreversible')).toMatch(/deshacer/i)
    expect(translate('en', 'recruiterApplications.rejectDialog.irreversible')).toMatch(/undo/i)
  })
})
