/**
 * `IntersectionObserver` controlable para jsdom, que no lo implementa. Los
 * tests deciden cuándo un elemento observado «entra» en pantalla.
 */
type Callback = IntersectionObserverCallback

const observers = new Set<StubObserver>()

class StubObserver implements IntersectionObserver {
  readonly root = null
  readonly rootMargin: string
  /** Exigido por los tipos DOM de TypeScript 6 (versión fijada en el lock). */
  readonly scrollMargin = '0px'
  readonly thresholds: readonly number[] = [0]
  readonly targets = new Set<Element>()
  private readonly callback: Callback

  constructor(callback: Callback, options?: IntersectionObserverInit) {
    this.callback = callback
    this.rootMargin = options?.rootMargin ?? '0px'
    observers.add(this)
  }

  observe(target: Element) {
    this.targets.add(target)
  }

  unobserve(target: Element) {
    this.targets.delete(target)
  }

  disconnect() {
    this.targets.clear()
    observers.delete(this)
  }

  takeRecords(): IntersectionObserverEntry[] {
    return []
  }

  fire(target: Element, isIntersecting: boolean) {
    const entry = { target, isIntersecting, intersectionRatio: isIntersecting ? 1 : 0 }
    this.callback([entry as IntersectionObserverEntry], this)
  }
}

export function installIntersectionObserver() {
  Object.defineProperty(window, 'IntersectionObserver', {
    configurable: true,
    writable: true,
    value: StubObserver,
  })
}

/** Simula que `target` entra (o sale) del área visible para todos sus observadores. */
export function triggerIntersection(target: Element, isIntersecting = true) {
  for (const observer of [...observers]) {
    if (observer.targets.has(target)) observer.fire(target, isIntersecting)
  }
}

export function isObserved(target: Element): boolean {
  return [...observers].some((observer) => observer.targets.has(target))
}

export function resetIntersectionObservers() {
  observers.clear()
}
