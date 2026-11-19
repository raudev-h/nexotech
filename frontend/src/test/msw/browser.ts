import { setupWorker } from 'msw/browser'
import { handlers } from './handlers'
import { loadMockDatabase, saveMockDatabase } from './persistence'

const MUTATING_METHODS = new Set(['POST', 'PATCH', 'PUT', 'DELETE'])

loadMockDatabase(window.sessionStorage)

export const worker = setupWorker(...handlers)

worker.events.on('response:mocked', ({ request }) => {
  if (MUTATING_METHODS.has(request.method)) {
    saveMockDatabase(window.sessionStorage)
  }
})
