import { describe, expect, it } from 'vitest'
import {
  DEFAULT_LIST_PARAMS,
  listSearchFromReturnState,
  parseApplicationListParams,
  searchFromApplicationListParams,
  updateApplicationListParams,
  type ApplicationListParams,
} from './applicationListParams'

describe('leer y validar la URL del listado (T-FE-78, CA-F3-03-05)', () => {
  it('con la URL vacía da los valores por defecto', () => {
    expect(parseApplicationListParams('')).toEqual({
      params: { sort: 'best_fit', onlyCoveringRequiredSkills: false, stage: null, page: 1 },
      hadInvalidValues: false,
    })
    expect(DEFAULT_LIST_PARAMS).toEqual({
      sort: 'best_fit',
      onlyCoveringRequiredSkills: false,
      stage: null,
      page: 1,
    })
  })

  it('CA-F3-03-04 respeta los cuatro valores válidos', () => {
    expect(
      parseApplicationListParams(
        '?sort=newest&only_covering_required_skills=true&stage=interview&page=3',
      ),
    ).toEqual({
      params: { sort: 'newest', onlyCoveringRequiredSkills: true, stage: 'interview', page: 3 },
      hadInvalidValues: false,
    })
  })

  it('respeta sort=best_fit escrito a mano', () => {
    expect(parseApplicationListParams('?sort=best_fit')).toEqual({
      params: DEFAULT_LIST_PARAMS,
      hadInvalidValues: false,
    })
  })

  it.each<[string, Partial<ApplicationListParams>]>([
    ['?sort=foo&stage=offer&page=2', { stage: 'offer', page: 2 }],
    ['?only_covering_required_skills=1&sort=newest', { sort: 'newest' }],
    ['?stage=bar&only_covering_required_skills=true', { onlyCoveringRequiredSkills: true }],
    ['?page=0&sort=newest', { sort: 'newest' }],
    ['?page=x&stage=received', { stage: 'received' }],
    ['?page=-2', {}],
    ['?page=2.5', {}],
    ['?sort=', {}],
  ])('CA-F3-03-05 %s marca hadInvalidValues y descarta solo el valor erróneo', (search, kept) => {
    expect(parseApplicationListParams(search)).toEqual({
      params: { ...DEFAULT_LIST_PARAMS, ...kept },
      hadInvalidValues: true,
    })
  })

  it('ignora parámetros que no son del listado', () => {
    expect(parseApplicationListParams('?utm=x')).toEqual({
      params: DEFAULT_LIST_PARAMS,
      hadInvalidValues: false,
    })
  })
})

describe('etapa en la URL (T-FE-19.04, CA-B-09-02; antes stageFilterParams)', () => {
  it('lee una etapa válida', () => {
    expect(parseApplicationListParams('?stage=interview').params.stage).toBe('interview')
  })

  it('acepta rejected como filtro: el reclutador ve la etapa real', () => {
    expect(parseApplicationListParams('?stage=rejected').params.stage).toBe('rejected')
  })

  it('sin parámetro no hay filtro', () => {
    expect(parseApplicationListParams('').params.stage).toBeNull()
  })

  it('ignora una etapa desconocida', () => {
    expect(parseApplicationListParams('?stage=foo').params.stage).toBeNull()
  })

  it('escribe el filtro en la URL', () => {
    expect(searchFromApplicationListParams({ ...DEFAULT_LIST_PARAMS, stage: 'interview' })).toBe(
      '?stage=interview',
    )
  })

  it('sin filtro no escribe nada', () => {
    expect(searchFromApplicationListParams(DEFAULT_LIST_PARAMS)).toBe('')
  })

  it('ida y vuelta', () => {
    const params = { ...DEFAULT_LIST_PARAMS, stage: 'offer' } as const
    expect(parseApplicationListParams(searchFromApplicationListParams(params)).params).toEqual(
      params,
    )
  })
})

describe('escribir la URL y volver a la página 1 (T-FE-79, CA-F3-03-05)', () => {
  it('no escribe los valores por defecto', () => {
    const search = searchFromApplicationListParams(DEFAULT_LIST_PARAMS)

    expect(search).toBe('')
    expect(search).not.toContain('sort=best_fit')
    expect(search).not.toContain('page=1')
    expect(search).not.toContain('only_covering_required_skills')
  })

  it('escribe solo lo que difiere del valor por defecto, en orden fijo', () => {
    expect(
      searchFromApplicationListParams({
        sort: 'newest',
        onlyCoveringRequiredSkills: true,
        stage: 'in_review',
        page: 4,
      }),
    ).toBe('?sort=newest&only_covering_required_skills=true&stage=in_review&page=4')
  })

  it.each<ApplicationListParams>([
    DEFAULT_LIST_PARAMS,
    { sort: 'newest', onlyCoveringRequiredSkills: false, stage: null, page: 2 },
    { sort: 'best_fit', onlyCoveringRequiredSkills: true, stage: 'rejected', page: 1 },
    { sort: 'newest', onlyCoveringRequiredSkills: true, stage: 'offer', page: 9 },
  ])('leer lo escrito da los mismos parámetros (%o)', (params) => {
    expect(parseApplicationListParams(searchFromApplicationListParams(params))).toEqual({
      params,
      hadInvalidValues: false,
    })
  })

  const ON_PAGE_3: ApplicationListParams = { ...DEFAULT_LIST_PARAMS, page: 3 }

  it.each<[string, Partial<ApplicationListParams>]>([
    ['sort', { sort: 'newest' }],
    ['la casilla', { onlyCoveringRequiredSkills: true }],
    ['stage', { stage: 'interview' }],
    ['quitar stage', { stage: null }],
  ])('cambiar %s vuelve a la página 1', (_label, change) => {
    const from = change.stage === null ? { ...ON_PAGE_3, stage: 'offer' as const } : ON_PAGE_3

    expect(updateApplicationListParams(from, change)).toEqual({ ...from, ...change, page: 1 })
  })

  it('cambiar solo la página la conserva', () => {
    expect(updateApplicationListParams(ON_PAGE_3, { page: 4 })).toEqual({ ...ON_PAGE_3, page: 4 })
  })

  it('repetir el mismo valor no cambia de página', () => {
    expect(updateApplicationListParams(ON_PAGE_3, { sort: 'best_fit' })).toEqual(ON_PAGE_3)
  })

  it('no muta los parámetros de entrada', () => {
    const from = Object.freeze({ ...ON_PAGE_3 })

    updateApplicationListParams(from, { sort: 'newest' })

    expect(from).toEqual(ON_PAGE_3)
  })
})

describe('búsqueda del listado guardada en history.state (T-FE-95, D-FE-47)', () => {
  it('devuelve la búsqueda guardada, normalizada', () => {
    expect(
      listSearchFromReturnState({
        listSearch: '?page=2&stage=in_review&only_covering_required_skills=true&sort=newest',
      }),
    ).toBe('?sort=newest&only_covering_required_skills=true&stage=in_review&page=2')
  })

  it.each([null, undefined, {}, 'texto', 42, { listSearch: 7 }, { other: '?sort=newest' }])(
    'sin una búsqueda válida (%o) vuelve al listado sin parámetros',
    (state) => {
      expect(listSearchFromReturnState(state)).toBe('')
    },
  )

  it('descarta los valores no válidos y los parámetros ajenos', () => {
    expect(
      listSearchFromReturnState({ listSearch: '?sort=foo&stage=in_review&next=https://evil.example' }),
    ).toBe('?stage=in_review')
  })
})
