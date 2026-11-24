import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import App from '../../app/App'
import { saveSession } from '../auth/authStorage'
import { server } from '../../test/msw/server'
import {
  getMockApplicationsOf,
  MOCK_CREDENTIALS,
  MOCK_PUBLISHED_JOB_OPENING_ID,
  MOCK_TOKEN,
} from '../../test/msw/state'
import { translate, type TranslationKey } from '../i18n/i18n'
import { reachableStages } from './stageTransitions'

/**
 * T-FE-96 (RF-F3-04, constitución IV): el encaje ordena y explica, pero nunca
 * mueve una postulación de etapa. Ni ordenar, ni filtrar, ni abrir el detalle
 * hacen un POST a `/stage` o `/reject`. El ciclo de sondeo se comprueba en
 * `ApplicationDetailPolling.test.tsx`, que usa relojes falsos.
 */

const label = (key: TranslationKey) => translate('es', key)
const listPath = `/panel/jobs/${MOCK_PUBLISHED_JOB_OPENING_ID}/applications`

const requests: { method: string; url: string }[] = []
const record = ({ request }: { request: Request }) => {
  requests.push({ method: request.method, url: request.url })
}

const stageChanges = () =>
  requests.filter((request) => /\/(stage|reject)$/.test(new URL(request.url).pathname))

function rows() {
  const table = screen.getByRole('table', { name: label('recruiterApplications.title') })
  return within(table).getAllByRole('row').slice(1)
}

function advanceButtons() {
  return screen.queryAllByRole('button').filter((button) => /^Pasar a /.test(button.textContent ?? ''))
}

beforeEach(() => {
  requests.length = 0
  server.events.on('request:start', record)
  saveSession({
    token: MOCK_TOKEN,
    expiresAt: new Date(Date.now() + 60 * 60 * 1000).toISOString(),
    recruiter: { id: '30000000-0000-4000-8000-000000000001', email: MOCK_CREDENTIALS.email },
  })
})

afterEach(() => {
  server.events.removeListener('request:start', record)
  window.history.replaceState({}, '', '/')
})

describe('nada cambia la etapa por sí solo (T-FE-96, RF-F3-04)', () => {
  it('RF-F3-04 cambiar orden y casilla y abrir el detalle no pide /stage ni /reject', async () => {
    window.history.replaceState({}, '', listPath)
    render(<App />)
    const user = userEvent.setup()
    const sortSelect = () => screen.getByRole('combobox', { name: label('recruiterApplications.sort.label') })
    const checkbox = () => screen.getByRole('checkbox', { name: label('fit.onlyCovering') })

    await waitFor(() => expect(rows().length).toBeGreaterThan(0))
    await user.selectOptions(sortSelect(), 'newest')
    await waitFor(() => expect(window.location.search).toContain('sort=newest'))
    await user.click(checkbox())
    await waitFor(() => expect(window.location.search).toContain('only_covering_required_skills=true'))
    await user.selectOptions(sortSelect(), 'best_fit')
    await waitFor(() => expect(window.location.search).not.toContain('sort=newest'))
    await waitFor(() => expect(rows().length).toBeGreaterThan(0))

    const expected = getMockApplicationsOf(MOCK_PUBLISHED_JOB_OPENING_ID, {
      sort: 'best_fit',
      onlyCoveringRequiredSkills: true,
    })[0]!
    await user.click(within(rows()[0]!).getByRole('link'))
    expect(
      await screen.findByRole('heading', { level: 1, name: expected.candidateName }),
    ).toBeInTheDocument()
    await screen.findByRole('region', { name: label('recruiterApplications.detail.fitTitle') })

    // Los botones de etapa son los de la 002: las etapas posteriores y descartar.
    expect(advanceButtons().map((button) => button.textContent)).toEqual(
      reachableStages(expected.stage).map((stage) =>
        label(`recruiterApplications.actions.advanceTo.${stage}` as TranslationKey),
      ),
    )
    expect(screen.getByRole('button', { name: label('recruiterApplications.actions.reject') })).toBeInTheDocument()

    expect(requests.length).toBeGreaterThan(0)
    expect(requests.every((request) => request.method === 'GET')).toBe(true)
    expect(stageChanges()).toEqual([])
  })
})
