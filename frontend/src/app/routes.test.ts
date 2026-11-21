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
    ['/tracking', 'tracking', {}],
    ['/panel/jobs/7/applications', 'panelJobApplications', { id: '7' }],
    ['/panel/applications/9', 'panelApplicationDetail', { id: '9' }],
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

  it('no confunde el listado de postulaciones con el detalle de una vacante (T-FE-19.01)', () => {
    expect(matchRoute('/panel/jobs/7/applications').route.id).toBe('panelJobApplications')
    expect(matchRoute('/panel/jobs/7').route.id).toBe('panelJobDetail')
  })

  it('/tracking ignora el fragmento: el token nunca forma parte de la ruta (T-FE-19.01)', () => {
    expect(matchRoute('/tracking/abc').route.id).toBe('notFound')
  })

  it('acepta una barra final en las rutas conocidas', () => {
    expect(matchRoute('/panel/').route.id).toBe('panel')
    expect(matchRoute('/jobs/42/').params).toEqual({ id: '42' })
  })

  it('no acepta segmentos extra', () => {
    expect(matchRoute('/jobs/42/extra').route.id).toBe('notFound')
  })
})
