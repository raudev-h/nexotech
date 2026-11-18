import { describe, expect, it } from 'vitest'
import {
  EDITOR_DRAFT_KEY_PREFIX,
  clearEditorDraft,
  editorDraftIdFromReturnTo,
  editorDraftKey,
  readEditorDraft,
  saveEditorDraft,
  type EditorDraftForm,
} from './editorDraftStorage'

const form: EditorDraftForm = {
  title: 'Backend Engineer',
  description: 'A job description long enough to be a draft.',
  level: 'mid',
  modality: 'remote',
  location: '',
  requirements: [{ skillId: '1', kind: 'required' }],
}

describe('editorDraftStorage', () => {
  it('guarda y lee el borrador por vacante sin mezclar claves', () => {
    saveEditorDraft({
      jobPostingId: '1',
      returnTo: '/panel/jobs/1/edit',
      form,
    })
    saveEditorDraft({
      jobPostingId: '2',
      returnTo: '/panel/jobs/2/edit',
      form: { ...form, title: 'Frontend Engineer' },
    })

    expect(editorDraftKey('1')).toBe(`${EDITOR_DRAFT_KEY_PREFIX}:1`)
    expect(readEditorDraft('1')?.form.title).toBe('Backend Engineer')
    expect(readEditorDraft('2')?.form.title).toBe('Frontend Engineer')
  })

  it('borra solo el borrador indicado', () => {
    saveEditorDraft({ jobPostingId: '1', returnTo: '/panel/jobs/1/edit', form })
    saveEditorDraft({ jobPostingId: '2', returnTo: '/panel/jobs/2/edit', form })

    clearEditorDraft('1')

    expect(readEditorDraft('1')).toBeNull()
    expect(readEditorDraft('2')).not.toBeNull()
  })

  it('no persiste token ni contraseña aunque lleguen en el objeto', () => {
    saveEditorDraft({
      jobPostingId: '1',
      returnTo: '/panel/jobs/1/edit',
      form: { ...form, token: 'secreto', password: 'secreto' } as never,
    })

    const raw = sessionStorage.getItem(editorDraftKey('1'))
    expect(raw).not.toBeNull()
    expect(raw).not.toContain('token')
    expect(raw).not.toContain('password')
    expect(raw).not.toContain('secreto')
  })

  it('descarta un borrador corrupto y limpia la clave', () => {
    sessionStorage.setItem(editorDraftKey('1'), '{no-es-json')

    expect(readEditorDraft('1')).toBeNull()
    expect(sessionStorage.getItem(editorDraftKey('1'))).toBeNull()
  })

  it('extrae el identificador de vacante de las rutas de alta y edición', () => {
    expect(editorDraftIdFromReturnTo('/panel/jobs/9/edit')).toBe('9')
    expect(editorDraftIdFromReturnTo('/panel/jobs/new')).toBe('new')
    expect(editorDraftIdFromReturnTo('/panel')).toBeNull()
  })
})
