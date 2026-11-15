import { describe, expect, it } from 'vitest'
import { matchRoute } from './routes'

describe('matchRoute', () => {
  const cases = [
    ['/', 'home', {}],
    ['/jobs/42', 'publicJobDetail', { id: '42' }],
    ['/login', 'login', {}],
    ['/panel', 'panel', {}],
    ['/panel/jobs/new', 'panelJobNew', {}],
    ['/panel/jobs/7', 'panelJobDetail', { id: '7' }],
    ['/panel/jobs/7/edit', 'panelJobEdit', { id: '7' }],
    ['/no-existe', 'notFound', {}],
  ] as const

  for (const [pathname, routeId, params] of cases) {
    it(`resuelve ${pathname} como ${routeId}`, () => {
      const match = matchRoute(pathname)

      expect(match.route.id).toBe(routeId)
      expect(match.params).toEqual(params)
    })
  }

  it('no confunde /panel/jobs/new con el detalle de una vacante', () => {
    expect(matchRoute('/panel/jobs/new').route.id).toBe('panelJobNew')
  })

  it('acepta una barra final en las rutas conocidas', () => {
    expect(matchRoute('/panel/').route.id).toBe('panel')
    expect(matchRoute('/jobs/42/').params).toEqual({ id: '42' })
  })

  it('no acepta segmentos extra', () => {
    expect(matchRoute('/jobs/42/extra').route.id).toBe('notFound')
  })
})
