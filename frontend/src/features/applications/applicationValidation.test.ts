import { describe, expect, it } from 'vitest'
import {
  hasApplicationErrors,
  MAX_DECLARED_SKILLS,
  validateApplicationForm,
  type ApplicationFormInput,
} from './applicationValidation'

function input(overrides: Partial<ApplicationFormInput> = {}): ApplicationFormInput {
  return {
    candidateName: 'Laura Pérez',
    candidateEmail: 'laura@example.com',
    githubUsername: '',
    gitlabUsername: '',
    declaredSkillIds: ['skill-1'],
    repoAnalysisConsent: false,
    ...overrides,
  }
}

describe('validateApplicationForm (T-FE-19.05)', () => {
  it('un formulario válido no tiene errores', () => {
    const errors = validateApplicationForm(input())
    expect(errors).toEqual({})
    expect(hasApplicationErrors(errors)).toBe(false)
  })

  describe('fuente de evidencia (CA-B-07-02)', () => {
    it('sin cuenta ni habilidad → application_requires_evidence_source', () => {
      const errors = validateApplicationForm(input({ declaredSkillIds: [] }))
      expect(errors.evidence).toBe('application_requires_evidence_source')
      expect(hasApplicationErrors(errors)).toBe(true)
    })

    it('un usuario con solo espacios cuenta como ausente', () => {
      const errors = validateApplicationForm(
        input({ declaredSkillIds: [], githubUsername: '   ', gitlabUsername: ' ' }),
      )
      expect(errors.evidence).toBe('application_requires_evidence_source')
    })

    it('basta con una cuenta (y su consentimiento)', () => {
      const errors = validateApplicationForm(
        input({ declaredSkillIds: [], gitlabUsername: 'laura', repoAnalysisConsent: true }),
      )
      expect(errors).toEqual({})
    })
  })

  describe('consentimiento (CA-B-07-03)', () => {
    it('con cuenta y sin consentimiento → repo_analysis_consent_required', () => {
      const errors = validateApplicationForm(input({ githubUsername: 'laura-dev' }))
      expect(errors.repoAnalysisConsent).toBe('repo_analysis_consent_required')
    })

    it('sin cuentas no se exige el consentimiento', () => {
      const errors = validateApplicationForm(input({ repoAnalysisConsent: false }))
      expect(errors.repoAnalysisConsent).toBeUndefined()
    })
  })

  describe('nombre (CA-API-23)', () => {
    it('vacío tras recortar → string_too_short', () => {
      expect(validateApplicationForm(input({ candidateName: '   ' })).candidateName).toBe(
        'string_too_short',
      )
    })

    it('101 caracteres → string_too_long', () => {
      expect(
        validateApplicationForm(input({ candidateName: 'a'.repeat(101) })).candidateName,
      ).toBe('string_too_long')
    })

    it('100 caracteres con espacios en los extremos es válido', () => {
      expect(
        validateApplicationForm(input({ candidateName: `  ${'a'.repeat(100)}  ` })).candidateName,
      ).toBeUndefined()
    })
  })

  describe('email', () => {
    it('vacío → value_error', () => {
      expect(validateApplicationForm(input({ candidateEmail: '' })).candidateEmail).toBe(
        'value_error',
      )
    })

    it('sin dominio → value_error', () => {
      expect(validateApplicationForm(input({ candidateEmail: 'laura@' })).candidateEmail).toBe(
        'value_error',
      )
    })

    it('con espacios y mayúsculas es válido: la API lo normaliza', () => {
      expect(
        validateApplicationForm(input({ candidateEmail: '  Laura@Example.COM ' })).candidateEmail,
      ).toBeUndefined()
    })
  })

  describe('habilidades declaradas (CA-F1-07-02)', () => {
    it(`el máximo es ${MAX_DECLARED_SKILLS}`, () => {
      expect(MAX_DECLARED_SKILLS).toBe(15)
    })

    it('15 habilidades es válido', () => {
      const ids = Array.from({ length: 15 }, (_, index) => `skill-${index}`)
      expect(validateApplicationForm(input({ declaredSkillIds: ids })).declaredSkillIds).toBeUndefined()
    })

    it('16 habilidades → too_many_declared_skills', () => {
      const ids = Array.from({ length: 16 }, (_, index) => `skill-${index}`)
      expect(validateApplicationForm(input({ declaredSkillIds: ids })).declaredSkillIds).toBe(
        'too_many_declared_skills',
      )
    })
  })

  it('acumula todos los errores a la vez', () => {
    const errors = validateApplicationForm(
      input({
        candidateName: '',
        candidateEmail: 'x',
        githubUsername: 'laura-dev',
        declaredSkillIds: [],
      }),
    )
    expect(errors).toEqual({
      candidateName: 'string_too_short',
      candidateEmail: 'value_error',
      repoAnalysisConsent: 'repo_analysis_consent_required',
    })
  })
})
