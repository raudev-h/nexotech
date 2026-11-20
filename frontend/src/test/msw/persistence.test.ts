import { describe, expect, it } from 'vitest'
import {
  loadMockDatabase,
  MOCK_DB_STORAGE_KEY,
  saveMockDatabase,
} from './persistence'
import {
  exportMockDatabase,
  getMockJobPostingDetail,
  getMockPanelJobPostings,
  getMockPublicJobPostings,
  importMockDatabase,
  MOCK_PANEL_JOB_POSTINGS,
  resetMockPanelJobPostings,
  transitionMockJobPosting,
} from './state'

const draftId = MOCK_PANEL_JOB_POSTINGS.find((item) => item.status === 'draft')?.id ?? ''

describe('base de datos simulada: exportar e importar', () => {
  it('ida y vuelta conserva una vacante publicada tras reiniciar', () => {
    transitionMockJobPosting(draftId, 'published')
    const snapshot = exportMockDatabase()

    resetMockPanelJobPostings()
    expect(getMockJobPostingDetail(draftId)?.status).toBe('draft')

    expect(importMockDatabase(snapshot)).toBe(true)
    expect(getMockJobPostingDetail(draftId)?.status).toBe('published')
    expect(getMockPanelJobPostings().find((item) => item.id === draftId)?.status).toBe(
      'published',
    )
    expect(
      getMockPublicJobPostings({ page: 1, pageSize: 20 }).items.map((item) => item.id),
    ).toContain(draftId)
  })

  it('rechaza un snapshot inválido sin tocar el estado', () => {
    const before = exportMockDatabase()

    expect(importMockDatabase(null)).toBe(false)
    expect(importMockDatabase({ panelJobPostings: 'x' })).toBe(false)
    expect(importMockDatabase({ panelJobPostings: [], jobPostingDetails: {} })).toBe(false)
    expect(exportMockDatabase()).toEqual(before)
  })
})

describe('persistencia en sessionStorage (solo navegador en desarrollo)', () => {
  it('guarda y recupera la base simulada como si se recargara la página', () => {
    transitionMockJobPosting(draftId, 'published')
    saveMockDatabase(sessionStorage)

    // Recarga: el módulo vuelve a los datos de ejemplo…
    resetMockPanelJobPostings()
    // …y el arranque del worker recupera lo guardado.
    expect(loadMockDatabase(sessionStorage)).toBe(true)

    expect(getMockJobPostingDetail(draftId)?.status).toBe('published')
  })

  it('sin nada guardado arranca con los datos de ejemplo', () => {
    expect(loadMockDatabase(sessionStorage)).toBe(false)
    expect(getMockJobPostingDetail(draftId)?.status).toBe('draft')
  })

  it('ignora un valor corrupto', () => {
    sessionStorage.setItem(MOCK_DB_STORAGE_KEY, '{no es json')

    expect(loadMockDatabase(sessionStorage)).toBe(false)
    expect(getMockJobPostingDetail(draftId)?.status).toBe('draft')
  })

  it('no rompe si el almacenamiento no está disponible', () => {
    const broken = {
      getItem: () => {
        throw new Error('bloqueado')
      },
      setItem: () => {
        throw new Error('bloqueado')
      },
    } as unknown as Storage

    expect(() => saveMockDatabase(broken)).not.toThrow()
    expect(loadMockDatabase(broken)).toBe(false)
  })
})
