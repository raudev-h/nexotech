export const DEFAULT_RETURN_TO = '/panel'

function isPanelPath(pathname: string): boolean {
  return pathname === '/panel' || pathname.startsWith('/panel/')
}

export function isSafeReturnTo(value: string): boolean {
  if (!value.startsWith('/panel') || value.startsWith('//') || value.includes('\\')) {
    return false
  }

  if (/^[a-z][a-z0-9+.-]*:/i.test(value)) {
    return false
  }

  if (typeof window === 'undefined') {
    return isPanelPath(value.split('?')[0] ?? value)
  }

  try {
    const url = new URL(value, window.location.origin)
    return url.origin === window.location.origin && isPanelPath(url.pathname)
  } catch {
    return false
  }
}

export function resolveReturnTo(value: string | null | undefined): string {
  if (!value) {
    return DEFAULT_RETURN_TO
  }

  const candidate = value.trim()
  return isSafeReturnTo(candidate) ? candidate : DEFAULT_RETURN_TO
}

export function getReturnToFromLocation(): string | null {
  if (typeof window === 'undefined') {
    return null
  }

  return new URLSearchParams(window.location.search).get('returnTo')
}
