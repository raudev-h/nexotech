import { describe, expect, it } from 'vitest'
import {
  containsHtmlTag,
  normalizeJobPostingInput,
  validateJobPosting,
  type JobPostingFormInput,
  type JobRequirementDraft,
} from './jobPostingValidation'

function requirement(
  skillId: string,
  kind: JobRequirementDraft['kind'] = 'required',
): JobRequirementDraft {
  return { skillId, kind }
}

function validInput(
  overrides: Partial<JobPostingFormInput> = {},
): JobPostingFormInput {
  return {
    title: 'Backend engineer',
    description: 'Buscamos una persona para construir servicios con Python.',
    level: 'semi_senior',
    modality: 'remote',
    location: '',
    requirements: [requirement('python')],
    ...overrides,
  }
}

describe('validadores puros de vacante (CA-03-02 a CA-03-06, CA-03-10)', () => {
  it('acepta una vacante válida y recorta los espacios (CA-03-05)', () => {
    const input = validInput({
      title: '  Backend engineer  ',
      description: '  Buscamos una persona para construir servicios.  ',
      location: '  Madrid  ',
      modality: 'hybrid',
    })

    const normalized = normalizeJobPostingInput(input)

    expect(normalized.title).toBe('Backend engineer')
    expect(normalized.description).toBe('Buscamos una persona para construir servicios.')
    expect(normalized.location).toBe('Madrid')
    expect(validateJobPosting(normalized)).toEqual({})
  })

  it('exige título, descripción, nivel, modalidad y requisitos (CA-03-02)', () => {
    const errors = validateJobPosting({
      title: '   ',
      description: '   ',
      level: '',
      modality: '',
      location: '',
      requirements: [],
    })

    expect(errors.title).toBe('validation.required')
    expect(errors.description).toBe('validation.required')
    expect(errors.level).toBe('validation.required')
    expect(errors.modality).toBe('validation.required')
    expect(errors.requirements).toBe('validation.requirementsRequired')
  })

  it('aplica longitudes tras recortar (CA-03-05)', () => {
    const errors = validateJobPosting(
      validInput({
        title: 'ab',
        description: 'demasiado corta',
      }),
    )

    expect(errors.title).toBe('validation.titleLength')
    expect(errors.description).toBe('validation.descriptionLength')

    expect(
      validateJobPosting(validInput({ title: 'a'.repeat(121) })).title,
    ).toBe('validation.titleLength')
    expect(
      validateJobPosting(validInput({ description: 'a'.repeat(5001) })).description,
    ).toBe('validation.descriptionLength')
    expect(
      validateJobPosting(validInput({ location: 'a'.repeat(121), modality: 'onsite' }))
        .location,
    ).toBe('validation.locationLength')
  })

  it('solo acepta los niveles y modalidades del contrato (CA-03-03)', () => {
    const errors = validateJobPosting(
      validInput({ level: 'mid', modality: 'flying' }),
    )

    expect(errors.level).toBe('validation.invalidLevel')
    expect(errors.modality).toBe('validation.invalidModality')
  })

  it('exige ubicación con onsite y hybrid, pero no con remote (CA-03-04)', () => {
    expect(
      validateJobPosting(validInput({ modality: 'onsite', location: '   ' })).location,
    ).toBe('validation.locationRequired')
    expect(
      validateJobPosting(validInput({ modality: 'hybrid', location: '' })).location,
    ).toBe('validation.locationRequired')
    expect(
      validateJobPosting(validInput({ modality: 'remote', location: '' })).location,
    ).toBeUndefined()
  })

  it('rechaza etiquetas HTML conocidas y deja pasar comparaciones y genéricos (CA-03-10)', () => {
    expect(containsHtmlTag('<div>hola</div>')).toBe(true)
    expect(containsHtmlTag('hola </span>')).toBe(true)
    expect(containsHtmlTag('<!DOCTYPE html>')).toBe(true)
    expect(containsHtmlTag('<SCRIPT>alert(1)</SCRIPT>')).toBe(true)

    expect(containsHtmlTag('List<String>')).toBe(false)
    expect(containsHtmlTag('a < b y 1<2')).toBe(false)

    expect(
      validateJobPosting(validInput({ title: '<b>Backend</b>' })).title,
    ).toBe('validation.htmlNotAllowed')
    expect(
      validateJobPosting(validInput({ description: '<p>hola mundo, texto largo</p>' }))
        .description,
    ).toBe('validation.htmlNotAllowed')
  })

  it('exige al menos un requisito obligatorio y deseables opcionales (CA-03-06)', () => {
    expect(
      validateJobPosting(
        validInput({ requirements: [requirement('python', 'preferred')] }),
      ).requirements,
    ).toBe('validation.requirementsRequired')

    expect(
      validateJobPosting(
        validInput({
          requirements: [
            requirement('python', 'preferred'),
            requirement('react', 'required'),
          ],
        }),
      ).requirements,
    ).toBeUndefined()
  })

  it('limita la vacante a 20 requisitos (CA-03-06)', () => {
    const requirements = Array.from({ length: 21 }, (_, index) =>
      requirement(`skill-${index}`),
    )

    expect(validateJobPosting(validInput({ requirements })).requirements).toBe(
      'validation.requirementsMax',
    )
  })

  it('impide repetir una habilidad (CA-03-06)', () => {
    expect(
      validateJobPosting(
        validInput({
          requirements: [
            requirement('python', 'required'),
            requirement('python', 'preferred'),
          ],
        }),
      ).requirements,
    ).toBe('validation.requirementsDuplicate')
  })
})
