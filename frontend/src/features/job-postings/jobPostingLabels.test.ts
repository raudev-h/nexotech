import { describe, expect, it } from 'vitest'
import { jobPostingActions, jobPostingErrorKey } from './jobPostingLabels'

describe('acciones válidas por estado (T-FE-09.01, CA-04-01, CA-04-03, CA-04-04)', () => {
  it('un borrador se puede publicar y eliminar, pero no cerrar', () => {
    expect(jobPostingActions('draft')).toEqual({
      publish: true,
      close: false,
      delete: true,
    })
  })

  it('una publicada solo se puede cerrar: ni volver a borrador ni eliminar', () => {
    expect(jobPostingActions('published')).toEqual({
      publish: false,
      close: true,
      delete: false,
    })
  })

  it('una cerrada no admite ninguna acción ni volver atrás', () => {
    expect(jobPostingActions('closed')).toEqual({
      publish: false,
      close: false,
      delete: false,
    })
  })

  it('traduce el conflicto de transición a un texto propio', () => {
    expect(jobPostingErrorKey('job_posting_transition_conflict')).toBe(
      'errors.transitionConflict',
    )
  })
})
