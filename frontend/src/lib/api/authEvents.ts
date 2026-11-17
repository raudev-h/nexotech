export const AUTHENTICATION_REQUIRED_EVENT = 'nexotech:authentication-required'

type AuthenticationRequiredListener = () => void

export function notifyAuthenticationRequired(): void {
  if (typeof window === 'undefined') {
    return
  }

  window.dispatchEvent(new Event(AUTHENTICATION_REQUIRED_EVENT))
}

export function subscribeToAuthenticationRequired(
  listener: AuthenticationRequiredListener,
): () => void {
  if (typeof window === 'undefined') {
    return () => {}
  }

  window.addEventListener(AUTHENTICATION_REQUIRED_EVENT, listener)
  return () => window.removeEventListener(AUTHENTICATION_REQUIRED_EVENT, listener)
}
