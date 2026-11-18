export const EDITOR_DRAFT_KEY_PREFIX = 'nexotech.editorDraft'

export type JobRequirementKind = 'required' | 'preferred'

export interface EditorDraftRequirement {
  skillId: string
  kind: JobRequirementKind
}

export interface EditorDraftForm {
  title: string
  description: string
  level: string
  modality: string
  location: string
  requirements: EditorDraftRequirement[]
}

export interface EditorDraft {
  jobPostingId: string
  returnTo: string
  savedAt: string
  form: EditorDraftForm
}

export type EditorDraftInput = Omit<EditorDraft, 'savedAt'>

type ActiveEditorDraftProvider = () => EditorDraftInput | null

let activeEditorDraftProvider: ActiveEditorDraftProvider | null = null

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

function stringValue(value: unknown): string {
  return typeof value === 'string' ? value : ''
}

function sanitizeRequirements(value: unknown): EditorDraftRequirement[] {
  if (!Array.isArray(value)) {
    return []
  }

  return value.flatMap((item) => {
    if (!isObject(item)) {
      return []
    }

    const { skillId, kind } = item

    if (
      typeof skillId !== 'string' &&
      typeof skillId !== 'number'
    ) {
      return []
    }

    if (kind !== 'required' && kind !== 'preferred') {
      return []
    }

    return [{ skillId: String(skillId), kind }]
  })
}

function sanitizeForm(value: unknown): EditorDraftForm {
  if (!isObject(value)) {
    return {
      title: '',
      description: '',
      level: '',
      modality: '',
      location: '',
      requirements: [],
    }
  }

  return {
    title: stringValue(value.title),
    description: stringValue(value.description),
    level: stringValue(value.level),
    modality: stringValue(value.modality),
    location: stringValue(value.location),
    requirements: sanitizeRequirements(value.requirements),
  }
}

function sanitizeDraft(value: unknown): EditorDraftInput | null {
  if (!isObject(value)) {
    return null
  }

  const { jobPostingId, returnTo } = value

  if (typeof jobPostingId !== 'string' || jobPostingId.length === 0) {
    return null
  }

  if (typeof returnTo !== 'string' || returnTo.length === 0) {
    return null
  }

  return {
    jobPostingId,
    returnTo,
    form: sanitizeForm(value.form),
  }
}

export function editorDraftKey(jobPostingId: string): string {
  return `${EDITOR_DRAFT_KEY_PREFIX}:${jobPostingId}`
}

export function saveEditorDraft(input: EditorDraftInput): EditorDraft {
  const safeDraft = sanitizeDraft(input)

  if (!safeDraft) {
    throw new Error('Invalid editor draft')
  }

  const draft: EditorDraft = {
    ...safeDraft,
    savedAt: new Date().toISOString(),
  }

  try {
    sessionStorage.setItem(
      editorDraftKey(draft.jobPostingId),
      JSON.stringify(draft),
    )
  } catch {
    return draft
  }

  return draft
}

export function readEditorDraft(jobPostingId: string): EditorDraft | null {
  const raw = sessionStorage.getItem(editorDraftKey(jobPostingId))

  if (!raw) {
    return null
  }

  try {
    const parsed: unknown = JSON.parse(raw)

    if (!isObject(parsed)) {
      clearEditorDraft(jobPostingId)
      return null
    }

    const safeDraft = sanitizeDraft(parsed)

    if (!safeDraft || typeof parsed.savedAt !== 'string') {
      clearEditorDraft(jobPostingId)
      return null
    }

    return { ...safeDraft, savedAt: parsed.savedAt }
  } catch {
    clearEditorDraft(jobPostingId)
    return null
  }
}

export function clearEditorDraft(jobPostingId: string): void {
  sessionStorage.removeItem(editorDraftKey(jobPostingId))
}

function pathnameOf(returnTo: string): string {
  if (typeof window === 'undefined') {
    return returnTo.split('?')[0] ?? returnTo
  }

  try {
    return new URL(returnTo, window.location.origin).pathname
  } catch {
    return returnTo.split('?')[0] ?? returnTo
  }
}

export function editorDraftIdFromReturnTo(returnTo: string): string | null {
  const pathname = pathnameOf(returnTo)

  if (pathname === '/panel/jobs/new' || pathname === '/panel/jobs/new/') {
    return 'new'
  }

  const match = pathname.match(/^\/panel\/jobs\/([^/]+)\/edit\/?$/)

  if (!match) {
    return null
  }

  try {
    return decodeURIComponent(match[1])
  } catch {
    return match[1]
  }
}

export function registerActiveEditorDraftProvider(
  provider: ActiveEditorDraftProvider,
): () => void {
  activeEditorDraftProvider = provider

  return () => {
    if (activeEditorDraftProvider === provider) {
      activeEditorDraftProvider = null
    }
  }
}

export function saveActiveEditorDraft(): EditorDraft | null {
  const provider = activeEditorDraftProvider

  if (!provider) {
    return null
  }

  const draft = provider()

  if (!draft) {
    return null
  }

  try {
    return saveEditorDraft(draft)
  } catch {
    return null
  }
}

export function resetEditorDraftState(): void {
  activeEditorDraftProvider = null
}
