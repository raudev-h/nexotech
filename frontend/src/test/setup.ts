import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterAll, afterEach, beforeAll } from 'vitest'
import { resetEditorDraftState } from '../features/job-postings/editorDraftStorage'
import { installIntersectionObserver, resetIntersectionObservers } from './intersectionObserver'
import { installMatchMedia, resetMatchMedia } from './matchMedia'
import { server } from './msw/server'
import {
  resetMockApplications,
  resetMockAuthState,
  resetMockPanelJobPostings,
} from './msw/state'

class MemoryStorage implements Storage {
  private readonly items = new Map<string, string>()

  get length() {
    return this.items.size
  }

  clear() {
    this.items.clear()
  }

  getItem(key: string) {
    return this.items.get(key) ?? null
  }

  key(index: number) {
    return [...this.items.keys()][index] ?? null
  }

  removeItem(key: string) {
    this.items.delete(key)
  }

  setItem(key: string, value: string) {
    this.items.set(key, String(value))
  }
}

// jsdom 25 no implementa showModal/close de <dialog>; basta con reflejar `open`
// y emitir `close` como hace el navegador: en una tarea posterior, no al instante.
function installDialogPolyfill() {
  const proto = HTMLDialogElement.prototype

  if (typeof proto.showModal === 'function') {
    return
  }

  proto.showModal = function showModal(this: HTMLDialogElement) {
    this.setAttribute('open', '')
  }
  proto.show = proto.showModal
  proto.close = function close(this: HTMLDialogElement, returnValue?: string) {
    if (!this.hasAttribute('open')) return
    if (returnValue !== undefined) this.returnValue = returnValue
    this.removeAttribute('open')
    setTimeout(() => this.dispatchEvent(new Event('close')), 0)
  }
}

beforeAll(() => {
  installDialogPolyfill()
  installMatchMedia()
  installIntersectionObserver()
  server.listen({ onUnhandledRequest: 'error' })

  const interceptedFetch = globalThis.fetch
  globalThis.fetch = (input: RequestInfo | URL, init?: RequestInit) => {
    if (!init?.signal) {
      return interceptedFetch(input, init)
    }

    const rest: RequestInit = { ...init }
    delete rest.signal
    return interceptedFetch(input, rest)
  }

  Object.defineProperty(globalThis, 'localStorage', {
    configurable: true,
    value: new MemoryStorage(),
  })
  Object.defineProperty(globalThis, 'sessionStorage', {
    configurable: true,
    value: new MemoryStorage(),
  })
})

afterEach(() => {
  cleanup()
  resetMatchMedia()
  resetIntersectionObservers()
  localStorage.clear()
  sessionStorage.clear()
  server.resetHandlers()
  resetMockAuthState()
  resetMockPanelJobPostings()
  resetMockApplications()
  resetEditorDraftState()
})

afterAll(() => {
  server.close()
})
