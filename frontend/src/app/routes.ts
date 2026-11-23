export type RouteId =
  | 'home'
  | 'publicJobDetail'
  | 'login'
  | 'panel'
  | 'panelJobNew'
  | 'panelJobDetail'
  | 'panelJobEdit'
  | 'tracking'
  | 'panelJobApplications'
  | 'panelApplicationDetail'
  | 'notFound'

export interface RouteDefinition {
  id: RouteId
  path: string
  pattern: RegExp
  paramNames: string[]
}

export interface RouteMatch {
  route: RouteDefinition
  params: Record<string, string>
}

function escapeSegment(segment: string) {
  return segment.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
}

function compile(path: string): Pick<RouteDefinition, 'pattern' | 'paramNames'> {
  if (path === '*') {
    return { pattern: /^.*$/, paramNames: [] }
  }

  if (path === '/') {
    return { pattern: /^\/$/, paramNames: [] }
  }

  const paramNames: string[] = []
  const segments = path.replace(/\/+$/, '').split('/').slice(1)
  const pattern = segments
    .map((segment) => {
      if (segment.startsWith(':')) {
        paramNames.push(segment.slice(1))
        return '([^/]+)'
      }
      return escapeSegment(segment)
    })
    .join('/')

  return { pattern: new RegExp(`^/${pattern}/?$`), paramNames }
}

function defineRoute(id: RouteId, path: string): RouteDefinition {
  return { id, path, ...compile(path) }
}

export const routes: RouteDefinition[] = [
  defineRoute('home', '/'),
  defineRoute('publicJobDetail', '/jobs/:id'),
  defineRoute('login', '/login'),
  defineRoute('panel', '/panel'),
  defineRoute('panelJobNew', '/panel/jobs/new'),
  defineRoute('panelJobEdit', '/panel/jobs/:id/edit'),
  defineRoute('panelJobApplications', '/panel/jobs/:id/applications'),
  defineRoute('panelJobDetail', '/panel/jobs/:id'),
  defineRoute('panelApplicationDetail', '/panel/applications/:id'),
  // El token de seguimiento va en el fragmento (`/tracking#<token>`), que no
  // forma parte del pathname: la ruta nunca lo ve (spec 002 §7).
  defineRoute('tracking', '/tracking'),
]

export const notFoundRoute = defineRoute('notFound', '*')

function decodeParam(value: string) {
  try {
    return decodeURIComponent(value)
  } catch {
    return value
  }
}

export function matchRoute(pathname: string): RouteMatch {
  const normalized = pathname.startsWith('/') ? pathname : `/${pathname}`

  for (const route of routes) {
    const match = normalized.match(route.pattern)

    if (match) {
      const params = Object.fromEntries(
        route.paramNames.map((name, index) => [name, decodeParam(match[index + 1] ?? '')]),
      )
      return { route, params }
    }
  }

  return { route: notFoundRoute, params: {} }
}
