import { afterEach, describe, expect, it } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import App from './App'
import { saveSession } from '../features/auth/authStorage'
import {
  readEditorDraft,
  registerActiveEditorDraftProvider,
} from '../features/job-postings/editorDraftStorage'
import { translate } from '../features/i18n/i18n'
import { API_URL } from '../lib/api'
import { server } from '../test/msw/server'
import { MOCK_CREDENTIALS, MOCK_TOKEN } from '../test/msw/state'
import { toWireSession } from '../test/msw/wire'

const t = (key: Parameters<typeof translate>[1]) => translate('es', key)

describe('aviso de caducidad mientras se edita', () => {
  afterEach(() => {
    window.history.replaceState({}, '', '/')
  })

  it('guarda el borrador, muestra el aviso y redirige al login', async () => {
    const expiresAt = new Date(Date.now() + 500).toISOString()
    const recruiter = { id: '30000000-0000-4000-8000-000000000001', email: MOCK_CREDENTIALS.email }

    server.use(
      http.get(`${API_URL}/v1/auth/session`, () =>
        HttpResponse.json(toWireSession({ token: MOCK_TOKEN, expiresAt, recruiter })),
      ),
    )
    saveSession({ token: MOCK_TOKEN, expiresAt, recruiter })
    registerActiveEditorDraftProvider(() => ({
      jobPostingId: '1',
      returnTo: '/panel/jobs/1/edit',
      form: {
        title: 'Backend Engineer',
        description: 'A job description long enough to be a draft.',
        level: 'mid',
        modality: 'remote',
        location: '',
        requirements: [{ skillId: '1', kind: 'required' }],
      },
    }))

    window.history.replaceState({}, '', '/panel/jobs/1/edit')
    render(<App />)

    await waitFor(() => expect(window.location.pathname).toBe('/login'), {
      timeout: 3000,
    })
    expect(await screen.findByText(t('errors.sessionExpired'))).toBeInTheDocument()
    expect(sessionStorage.getItem('nexotech.session')).toBeNull()
    expect(readEditorDraft('1')).not.toBeNull()
  })
})
