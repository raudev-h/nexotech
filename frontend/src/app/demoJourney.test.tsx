import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { saveSession } from '../features/auth/authStorage'
import { LOCALE_STORAGE_KEY, translate, type Locale, type TranslationKey } from '../features/i18n/i18n'
import {
  completeMockAnalysis,
  findMockApplicationByToken,
  MOCK_CODE_HOST_USERNAMES,
  MOCK_CREDENTIALS,
  MOCK_PUBLISHED_JOB_OPENING_ID,
  MOCK_RECRUITER_ID,
  MOCK_TOKEN,
} from '../test/msw/state'
import App from './App'

/**
 * Recorrido de la demo, pasos 3 y 4 (T-FE-56): postular con una cuenta →
 * copiar el código → verificar la cuenta en el seguimiento → ver el perfil
 * verificado en el panel. Pasos 6 y 7 (T-FE-138, spec 005 §12.4 y §12.6):
 * descartar, editar, publicar y leer la retroalimentación en el seguimiento,
 * que antes de publicar sigue en "En revisión". En los dos idiomas, y comprobando en cada paso que
 * ni el token de seguimiento ni el código de verificación quedan en la URL,
 * el almacenamiento, el título o los logs (RNF-FE-09, RF-B-08).
 *
 * Sin backend, el análisis lo termina el mock (`completeMockAnalysis`), como
 * lo haría el worker real.
 */

const CONSOLE_METHODS = ['log', 'info', 'warn', 'error', 'debug'] as const
let consoleCalls: unknown[][] = []

function dump(storage: Storage) {
  return Array.from({ length: storage.length }, (_, index) => {
    const key = storage.key(index) ?? ''
    return `${key}=${storage.getItem(key) ?? ''}`
  }).join('\n')
}

/**
 * El token solo puede estar en el fragmento de `/tracking` (no viaja al
 * servidor); el código no puede estar en ninguna parte de la URL.
 */
function expectNoSecretsLeaked(secrets: { token: string; code: string }, step: string) {
  const { token, code } = secrets
  const onTracking = window.location.pathname === '/tracking'

  for (const secret of [token, code]) {
    expect(dump(localStorage), `${step}: localStorage`).not.toContain(secret)
    expect(dump(sessionStorage), `${step}: sessionStorage`).not.toContain(secret)
    expect(document.title, `${step}: título`).not.toContain(secret)
    expect(
      consoleCalls.some((args) => args.map(String).join(' ').includes(secret)),
      `${step}: logs`,
    ).toBe(false)
  }

  expect(window.location.href, `${step}: código en la URL`).not.toContain(code)
  expect(`${window.location.pathname}${window.location.search}`, `${step}: token en ruta o query`).not.toContain(token)
  if (onTracking) {
    expect(window.location.hash, `${step}: el token solo en el fragmento`).toBe(`#${token}`)
  } else {
    expect(window.location.href, `${step}: token en la URL`).not.toContain(token)
  }
}

function stubClipboard() {
  const writeText = vi.fn<(value: string) => Promise<void>>(() => Promise.resolve())
  Object.defineProperty(navigator, 'clipboard', {
    value: { writeText },
    configurable: true,
    writable: true,
  })
  return writeText
}

function renderAt(url: string) {
  window.history.replaceState({}, '', url)
  return render(<App />)
}

beforeEach(() => {
  consoleCalls = []
  for (const method of CONSOLE_METHODS) {
    vi.spyOn(console, method).mockImplementation((...args: unknown[]) => {
      consoleCalls.push(args)
    })
  }
})

afterEach(() => {
  vi.restoreAllMocks()
  Object.defineProperty(navigator, 'clipboard', { value: undefined, configurable: true, writable: true })
  window.history.replaceState({}, '', '/')
})

describe.each(['es', 'en'] as const)('recorrido de la demo en %s (T-FE-56, T-FE-138)', (locale: Locale) => {
  const text = (key: TranslationKey) => translate(locale, key)
  const candidateName = `Nora Demo ${locale.toUpperCase()}`

  it(
    'postular → verificar → ver el perfil → descartar → editar y publicar → leer la retroalimentación, sin filtrar token ni código',
    async () => {
      localStorage.setItem(LOCALE_STORAGE_KEY, locale)

      // Paso 3a · postular con una cuenta de GitHub.
      const apply = renderAt(`/jobs/${MOCK_PUBLISHED_JOB_OPENING_ID}`)
      const user = userEvent.setup()
      await user.click(await screen.findByRole('button', { name: new RegExp(text('applications.apply')) }))
      await user.type(screen.getByLabelText(text('applications.fields.candidateName')), candidateName)
      await user.type(
        screen.getByLabelText(text('applications.fields.candidateEmail')),
        `nora-${locale}@example.com`,
      )
      await user.type(
        screen.getByLabelText(text('applications.fields.githubUsername')),
        MOCK_CODE_HOST_USERNAMES.verified,
      )
      // Los avisos de repos y la casilla de que la cuenta es suya (RF-B-07, RF-F1-07).
      expect(screen.getByText(text('ownershipVerification.application.pinnedReposNotice'))).toBeInTheDocument()
      await user.click(
        screen.getByRole('checkbox', { name: text('ownershipVerification.application.consentLabel') }),
      )
      await user.click(screen.getByRole('button', { name: text('applications.submit') }))

      // Paso 3b · confirmación con el enlace y el código; copiar el código.
      expect(await screen.findByText(text('applications.confirmation.title'))).toBeInTheDocument()
      const link = (screen.getByLabelText(text('applications.confirmation.linkLabel')) as HTMLInputElement).value
      const token = new URL(link).hash.slice(1)
      const codeSection = screen.getByRole('region', { name: text('ownershipVerification.confirmation.title') })
      const code = within(codeSection).getByTestId('ownership-code').textContent ?? ''
      expect(token).not.toBe('')
      expect(code).toMatch(/^[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{2}$/)

      const writeText = stubClipboard()
      await user.click(within(codeSection).getByRole('button', { name: text('ownershipVerification.copy.copy') }))
      expect(writeText).toHaveBeenCalledWith(code)
      await waitFor(() =>
        expect(within(codeSection).getByRole('status')).toHaveTextContent(text('ownershipVerification.copy.copied')),
      )
      const secrets = { token, code }
      expectNoSecretsLeaked(secrets, 'confirmación')
      apply.unmount()

      // Paso 3c · el candidato abre su enlace y verifica la cuenta.
      const tracking = renderAt(`/tracking#${token}`)
      const block = await screen.findByRole('region', { name: text('ownershipVerification.tracking.title') })
      expect(within(block).getByTestId('ownership-code').textContent).toBe(code)
      expect(screen.getByText(text('analysis.status.pending'))).toBeInTheDocument()
      await user.click(within(block).getByRole('button', { name: text('ownershipVerification.tracking.verify') }))
      await waitFor(() => expect(block).toHaveTextContent(text('ownershipVerification.check.verified')))
      expect(block).toHaveTextContent(text('ownershipVerification.status.verified'))
      expectNoSecretsLeaked(secrets, 'seguimiento')
      tracking.unmount()

      // El worker (simulado) termina el análisis.
      const application = findMockApplicationByToken(token)
      expect(application).toBeDefined()
      completeMockAnalysis(application!.id)

      // El candidato ve su perfil, sin usuarios, repos ni enlaces (CA-F1-04-04).
      const trackingDone = renderAt(`/tracking#${token}`)
      expect(await screen.findByText(text('analysis.status.completed'))).toBeInTheDocument()
      const main = screen.getByTestId('app-shell')
      expect(within(main).getByText('Python')).toBeInTheDocument()
      expect(within(main).queryAllByRole('link').filter((item) => item.getAttribute('target') === '_blank')).toEqual([])
      expect(main).not.toHaveTextContent(MOCK_CODE_HOST_USERNAMES.verified)
      expectNoSecretsLeaked(secrets, 'seguimiento completado')
      trackingDone.unmount()

      // Paso 4 · el reclutador ve el estado en el listado y el perfil en el detalle.
      saveSession({
        token: MOCK_TOKEN,
        expiresAt: new Date(Date.now() + 60 * 60 * 1000).toISOString(),
        recruiter: { id: MOCK_RECRUITER_ID, email: MOCK_CREDENTIALS.email },
      })
      const panel = renderAt(`/panel/jobs/${MOCK_PUBLISHED_JOB_OPENING_ID}/applications`)
      const candidateLink = await screen.findByRole('link', { name: candidateName })
      const row = candidateLink.closest('tr')
      expect(row).toHaveTextContent(text('analysis.status.completed'))

      await user.click(candidateLink)
      const profile = await screen.findByRole('region', {
        name: text('recruiterApplications.detail.verifiedProfileTitle'),
      })
      const accounts = within(profile).getByRole('region', { name: text('verifiedProfile.accountsTitle') })
      expect(accounts).toHaveTextContent(MOCK_CODE_HOST_USERNAMES.verified)
      expect(accounts).toHaveTextContent(text('ownershipVerification.status.verified'))
      const detected = within(profile).getByRole('region', { name: text('verifiedProfile.detectedSkillsTitle') })
      expect(detected).toHaveTextContent('Python')
      // Cuenta verificada: los dos niveles coinciden y no hay marca de dependencia.
      expect(detected).not.toHaveTextContent(text('verifiedProfile.dependsOnUnverified'))
      const evidence = within(detected).getAllByRole('link')
      expect(evidence.length).toBeGreaterThan(0)
      for (const item of evidence) {
        expect(item).toHaveAttribute('target', '_blank')
        expect(item).toHaveAttribute('rel', 'noopener noreferrer')
      }
      expect(document.body).not.toHaveTextContent(code)
      expect(document.documentElement.lang).toBe(locale)
      expectNoSecretsLeaked(secrets, 'panel')

      // Paso 6a · el reclutador descarta y ve el borrador de F6 (spec 005 §12.4).
      await user.click(screen.getByRole('button', { name: text('recruiterApplications.actions.reject') }))
      const rejectDialog = await screen.findByRole('dialog', { name: text('recruiterApplications.rejectDialog.title') })
      await user.click(
        within(rejectDialog).getByRole('checkbox', {
          name: text('recruiterApplications.rejectionReasons.position_filled'),
        }),
      )
      await user.click(
        within(rejectDialog).getByRole('button', { name: text('recruiterApplications.rejectDialog.confirm') }),
      )
      const editor = await screen.findByRole('textbox', { name: text('feedback.editorLabel') })
      expect((editor as HTMLTextAreaElement).value).not.toBe('')
      const heading = screen.getByRole('heading', { level: 1, name: candidateName })
      expect(heading.closest('header')).toHaveTextContent(text('recruiterApplications.stages.rejected'))
      panel.unmount()

      // Antes de publicar, el candidato sigue viendo "En revisión" y nada de F6.
      const trackingBefore = renderAt(`/tracking#${token}`)
      expect(await screen.findByText(text('tracking.stages.in_review'))).toBeInTheDocument()
      expect(screen.queryByRole('heading', { level: 2, name: text('tracking.feedback.title') })).toBeNull()
      expectNoSecretsLeaked(secrets, 'seguimiento antes de publicar')
      trackingBefore.unmount()

      // Paso 6b · el reclutador edita y publica (spec 005 §12.4).
      const finalText = `${candidateName}: ${text('feedback.title')}.\nhttps://www.postgresql.org/docs/`
      renderAt(`/panel/applications/${application!.id}`)
      const draft = await screen.findByRole('textbox', { name: text('feedback.editorLabel') })
      await user.clear(draft)
      await user.type(draft, finalText)
      await user.click(screen.getByRole('button', { name: text('feedback.actions.publish') }))
      const publishDialog = await screen.findByRole('dialog', { name: text('feedback.publishDialog.title') })
      expect(within(publishDialog).getByText(text('feedback.publishDialog.irreversible'))).toBeVisible()
      await user.click(within(publishDialog).getByRole('button', { name: text('feedback.publishDialog.confirm') }))
      expect(await screen.findByText(text('feedback.publishedReadOnly'))).toBeVisible()
      expect(screen.queryByRole('textbox', { name: text('feedback.editorLabel') })).toBeNull()
      expect(screen.queryByText(text('feedback.overdueBadge'))).toBeNull()
      expectNoSecretsLeaked(secrets, 'panel tras publicar')

      // Paso 7 · el candidato abre su enlace y lee la retroalimentación (spec 005 §12.6).
      renderAt(`/tracking#${token}`)
      const section = await screen.findByRole('region', { name: text('tracking.feedback.title') })
      expect(screen.getByText(text('tracking.stages.rejected'))).toBeInTheDocument()
      expect(within(section).getByTestId('published-feedback-text').textContent).toBe(finalText)
      expect(within(section).getByRole('link', { name: 'https://www.postgresql.org/docs/' })).toHaveAttribute(
        'rel',
        'noopener noreferrer',
      )
      expect(document.documentElement.lang).toBe(locale)
      expectNoSecretsLeaked(secrets, 'seguimiento tras publicar')
    },
    60_000,
  )
})
