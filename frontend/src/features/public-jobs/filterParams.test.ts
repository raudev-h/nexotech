import { describe, expect, it } from 'vitest'
import { filtersFromSearch, searchFromFilters } from './filterParams'

describe('filtros de la landing en la URL (T-FE-10.05, CA-05-07)', () => {
  it('lee level y skill_id de la query', () => {
    expect(filtersFromSearch('?level=semi_senior&skill_id=abc')).toEqual({
      level: 'semi_senior',
      skillId: 'abc',
    })
  })

  it('ignora un nivel desconocido y valores vacíos', () => {
    expect(filtersFromSearch('?level=guru&skill_id=')).toEqual({})
    expect(filtersFromSearch('')).toEqual({})
  })

  it('escribe solo los filtros activos', () => {
    expect(searchFromFilters({ level: 'junior', skillId: 'abc' })).toBe(
      '?level=junior&skill_id=abc',
    )
    expect(searchFromFilters({ skillId: 'abc' })).toBe('?skill_id=abc')
    expect(searchFromFilters({})).toBe('')
  })

  it('ida y vuelta conserva los filtros', () => {
    const filters = { level: 'senior' as const, skillId: 'x y' }
    expect(filtersFromSearch(searchFromFilters(filters))).toEqual(filters)
  })
})
