import { describe, expect, it } from 'vitest'
import { filtersFromSearch, searchFromFilters } from './filterParams'

describe('filtros de la landing en la URL (T-FE-10.05, CA-05-07)', () => {
  it('lee level y skill (slug) de la query', () => {
    expect(filtersFromSearch('?level=semi_senior&skill=docker')).toEqual({
      level: 'semi_senior',
      skill: 'docker',
    })
  })

  it('ignora un nivel desconocido y valores vacíos', () => {
    expect(filtersFromSearch('?level=guru&skill=')).toEqual({})
    expect(filtersFromSearch('')).toEqual({})
  })

  it('escribe solo los filtros activos', () => {
    expect(searchFromFilters({ level: 'junior', skill: 'docker' })).toBe(
      '?level=junior&skill=docker',
    )
    expect(searchFromFilters({ skill: 'docker' })).toBe('?skill=docker')
    expect(searchFromFilters({})).toBe('')
  })

  it('ida y vuelta conserva los filtros', () => {
    const filters = { level: 'senior' as const, skill: 'react-native' }
    expect(filtersFromSearch(searchFromFilters(filters))).toEqual(filters)
  })
})
