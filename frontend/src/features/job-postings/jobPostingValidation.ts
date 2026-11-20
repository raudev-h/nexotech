import type { TranslationKey } from '../i18n/i18n'

export type SeniorityLevel = 'junior' | 'semi_senior' | 'senior'
export type WorkMode = 'remote' | 'onsite' | 'hybrid'
export type JobRequirementKind = 'required' | 'preferred'

export const SENIORITY_LEVELS: readonly SeniorityLevel[] = [
  'junior',
  'semi_senior',
  'senior',
]

export const WORK_MODES: readonly WorkMode[] = ['remote', 'onsite', 'hybrid']

export const MAX_REQUIREMENTS = 20

export interface JobRequirementDraft {
  skillId: string
  kind: JobRequirementKind
}

export interface JobPostingFormInput {
  title: string
  description: string
  level: string
  modality: string
  location: string
  requirements: JobRequirementDraft[]
}

export interface JobPostingFormValues {
  title: string
  description: string
  level: SeniorityLevel
  modality: WorkMode
  location: string | null
  requirements: JobRequirementDraft[]
}

export type JobPostingField =
  | 'title'
  | 'description'
  | 'level'
  | 'modality'
  | 'location'
  | 'requirements'

export type JobPostingValidationErrors = Partial<
  Record<JobPostingField, TranslationKey>
>

const TITLE_MIN = 3
export const TITLE_MAX = 120
const DESCRIPTION_MIN = 20
export const DESCRIPTION_MAX = 5000
const LOCATION_MAX = 120

const HTML_ELEMENTS = [
  'html',
  'head',
  'body',
  'title',
  'meta',
  'link',
  'style',
  'script',
  'base',
  'div',
  'span',
  'p',
  'a',
  'img',
  'ul',
  'ol',
  'li',
  'table',
  'thead',
  'tbody',
  'tfoot',
  'tr',
  'td',
  'th',
  'form',
  'input',
  'button',
  'select',
  'option',
  'textarea',
  'label',
  'fieldset',
  'legend',
  'h1',
  'h2',
  'h3',
  'h4',
  'h5',
  'h6',
  'header',
  'footer',
  'nav',
  'main',
  'section',
  'article',
  'aside',
  'strong',
  'b',
  'i',
  'em',
  'u',
  's',
  'br',
  'hr',
  'pre',
  'code',
  'blockquote',
  'iframe',
  'object',
  'embed',
  'video',
  'audio',
  'source',
  'picture',
  'canvas',
  'svg',
  'math',
  'details',
  'summary',
  'dialog',
  'template',
  'slot',
  'noscript',
  'figure',
  'figcaption',
  'dl',
  'dt',
  'dd',
  'mark',
  'small',
  'sub',
  'sup',
  'time',
  'area',
  'map',
  'track',
  'col',
  'colgroup',
  'caption',
  'output',
  'progress',
  'meter',
  'q',
  'cite',
  'abbr',
  'address',
  'ins',
  'del',
  'kbd',
  'samp',
  'var',
  'ruby',
  'rt',
  'rp',
  'bdi',
  'bdo',
  'param',
  'marquee',
  'font',
  'center',
  'big',
  'strike',
  'tt',
]

const HTML_TAG_PATTERN = new RegExp(
  `<(${HTML_ELEMENTS.join('|')})(?:[\\s/>]|$)`,
  'i',
)
const HTML_CLOSING_PATTERN = /<\/[a-z]/i
const HTML_DECLARATION_PATTERN = /<!/i

export function containsHtmlTag(value: string): boolean {
  return (
    HTML_TAG_PATTERN.test(value) ||
    HTML_CLOSING_PATTERN.test(value) ||
    HTML_DECLARATION_PATTERN.test(value)
  )
}

function trimmed(value: string): string {
  return value.trim()
}

export function normalizeJobPostingInput(
  input: JobPostingFormInput,
): JobPostingFormInput {
  return {
    title: trimmed(input.title),
    description: trimmed(input.description),
    level: input.level,
    modality: input.modality,
    location: trimmed(input.location),
    requirements: input.requirements,
  }
}

export function isSeniorityLevel(value: string): value is SeniorityLevel {
  return (SENIORITY_LEVELS as readonly string[]).includes(value)
}

export function isWorkMode(value: string): value is WorkMode {
  return (WORK_MODES as readonly string[]).includes(value)
}

function validateTitle(title: string): TranslationKey | undefined {
  if (!title) return 'validation.required'
  if (containsHtmlTag(title)) return 'validation.htmlNotAllowed'
  if (title.length < TITLE_MIN || title.length > TITLE_MAX) {
    return 'validation.titleLength'
  }
  return undefined
}

function validateDescription(description: string): TranslationKey | undefined {
  if (!description) return 'validation.required'
  if (containsHtmlTag(description)) return 'validation.htmlNotAllowed'
  if (description.length < DESCRIPTION_MIN || description.length > DESCRIPTION_MAX) {
    return 'validation.descriptionLength'
  }
  return undefined
}

function validateLocation(
  location: string,
  requiresLocation: boolean,
): TranslationKey | undefined {
  if (requiresLocation && !location) return 'validation.locationRequired'
  if (location.length > LOCATION_MAX) return 'validation.locationLength'
  return undefined
}

function validateRequirements(
  requirements: JobRequirementDraft[],
): TranslationKey | undefined {
  if (
    requirements.length === 0 ||
    !requirements.some((requirement) => requirement.kind === 'required')
  ) {
    return 'validation.requirementsRequired'
  }

  if (requirements.length > MAX_REQUIREMENTS) {
    return 'validation.requirementsMax'
  }

  const uniqueSkillIds = new Set(requirements.map((requirement) => requirement.skillId))

  if (uniqueSkillIds.size !== requirements.length) {
    return 'validation.requirementsDuplicate'
  }

  return undefined
}

export function validateJobPosting(
  input: JobPostingFormInput,
): JobPostingValidationErrors {
  const normalized = normalizeJobPostingInput(input)
  const errors: JobPostingValidationErrors = {}

  const titleError = validateTitle(normalized.title)
  if (titleError) errors.title = titleError

  const descriptionError = validateDescription(normalized.description)
  if (descriptionError) errors.description = descriptionError

  if (!normalized.level) {
    errors.level = 'validation.required'
  } else if (!isSeniorityLevel(normalized.level)) {
    errors.level = 'validation.invalidLevel'
  }

  if (!normalized.modality) {
    errors.modality = 'validation.required'
  } else if (!isWorkMode(normalized.modality)) {
    errors.modality = 'validation.invalidModality'
  }

  const locationError = validateLocation(
    normalized.location,
    normalized.modality === 'onsite' || normalized.modality === 'hybrid',
  )
  if (locationError) errors.location = locationError

  const requirementsError = validateRequirements(normalized.requirements)
  if (requirementsError) errors.requirements = requirementsError

  return errors
}

export function hasJobPostingErrors(
  errors: JobPostingValidationErrors,
): boolean {
  return Object.keys(errors).length > 0
}

export function toJobPostingPayload(
  input: JobPostingFormInput,
): JobPostingFormValues {
  const normalized = normalizeJobPostingInput(input)

  return {
    title: normalized.title,
    description: normalized.description,
    level: normalized.level as SeniorityLevel,
    modality: normalized.modality as WorkMode,
    location: normalized.location ? normalized.location : null,
    requirements: normalized.requirements,
  }
}
