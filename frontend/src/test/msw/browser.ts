import { setupWorker } from 'msw/browser'
import { handlers } from './handlers'
import { loadMockDatabase, saveMockDatabase } from './persistence'
import { enableMockAnalysisSimulation } from './state'

const MUTATING_METHODS = new Set(['POST', 'PATCH', 'PUT', 'DELETE'])

/** Sin backend, el mock termina un análisis nuevo o relanzado a los 8 s (T-FE-56). */
const SIMULATED_ANALYSIS_MS = 8_000

loadMockDatabase(window.sessionStorage)
enableMockAnalysisSimulation(SIMULATED_ANALYSIS_MS)

export const worker = setupWorker(...handlers)

worker.events.on('response:mocked', ({ request }) => {
  // Un GET también puede cambiar el mock: el análisis simulado termina al leerse.
  if (MUTATING_METHODS.has(request.method) || request.url.includes('/applications')) {
    saveMockDatabase(window.sessionStorage)
  }
})
