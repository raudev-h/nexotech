import { describe, expect, it } from 'vitest'
import {
  applicationFiltersFromSearch,
  searchFromApplicationFilters,
} from './stageFilterParams'

describe('filtro de etapa en la URL (T-FE-19.04, CA-B-09-02)', () => {
  it('lee una etapa válida', () => {
    expect(applicationFiltersFromSearch('?stage=interview')).toEqual({ stage: 'interview' })
  })

  it('acepta rejected como filtro: el reclutador ve la etapa real', () => {
    expect(applicationFiltersFromSearch('?stage=rejected')).toEqual({ stage: 'rejected' })
  })

  it('sin parámetro no hay filtro', () => {
    expect(applicationFiltersFromSearch('')).toEqual({})
  })

  it('ignora una etapa desconocida', () => {
    expect(applicationFiltersFromSearch('?stage=foo')).toEqual({})
  })

  it('escribe el filtro en la URL', () => {
    expect(searchFromApplicationFilters({ stage: 'interview' })).toBe('?stage=interview')
  })

  it('sin filtro no escribe nada', () => {
    expect(searchFromApplicationFilters({})).toBe('')
  })

  it('ida y vuelta', () => {
    const filters = { stage: 'offer' } as const
    expect(applicationFiltersFromSearch(searchFromApplicationFilters(filters))).toEqual(filters)
  })
})
