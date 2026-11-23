import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from '../../app/App'
import { API_URL } from '../../lib/api'
import { server } from '../../test/msw/server'
import { MOCK_JOB_POSTING_DETAILS, MOCK_SKILLS } from '../../test/msw/state'
import { I18nProvider } from '../i18n/I18nProvider'
import { translate, type TranslationKey } from '../i18n/i18n'
import { ApplicationConfirmation } from './ApplicationConfirmation'

const label = (key: TranslationKey) => translate('es', key)
const TOKEN = 'tok3n-s3cr3t0-0123456789abcdef0123456789abcdef'
const LINK = `https://nexotech.example/tracking#${TOKEN}`
const PUBLISHED = MOCK_JOB_POSTING_DETAILS.find((item) => item.status === 'published')!

function stubClipboard(writeText: (text: string) => Promise<void>) {
  const spy = vi.fn(writeText)
  Object.defineProperty(navigator, 'clipboard', {
    value: { writeText: spy },
    configurable: true,
    writable: true,
  })
  return spy
}

function removeClipboard() {
  Object.defineProperty(navigator, 'clipboard', { value: undefined, configurable: true, writable: true })
}

function renderConfirmation() {
  render(
    <I18nProvider initialLocale="es">
      <ApplicationConfirmation trackingLink={LINK} />
    </I18nProvider>,
  )
}

const linkField = () => screen.getByRole('textbox', { name: label('applications.confirmation.linkLabel') })
const copyButton = () => screen.getByRole('button', { name: label('applications.confirmation.copy') })

/** Recorrido real: detalle → Postularme → formulario → 201 con un token conocido. */
async function applyThroughTheApp(ownershipChallengeCode: string | null = null) {
  server.use(
    http.post(`${API_URL}/v1/job-openings/:id/applications`, () =>
      HttpResponse.json(
        {
          application_id: '20000000-0000-4000-8000-000000000099',
          tracking_token: TOKEN,
          job_opening: { id: PUBLISHED.id, title: PUBLISHED.title },
          ownership_challenge_code: ownershipChallengeCode,
        },
        { status: 201, headers: { 'Cache-Control': 'no-store' } },
      ),
    ),
  )
  window.history.replaceState({}, '', `/jobs/${PUBLISHED.id}`)
  render(<App />)
  const user = userEvent.setup()

  await user.click(await screen.findByRole('button', { name: new RegExp(label('applications.apply')) }))
  await user.type(screen.getByLabelText(label('applications.fields.candidateName')), 'Nora Díaz')
  await user.type(screen.getByLabelText(label('applications.fields.candidateEmail')), 'nora@example.com')
  await user.click(await screen.findByRole('checkbox', { name: MOCK_SKILLS[0]?.name ?? '' }))
  await user.click(screen.getByRole('button', { name: label('applications.submit') }))
  await screen.findByRole('heading', { name: label('applications.confirmation.title') })
  return user
}

afterEach(() => {
  Reflect.deleteProperty(navigator, 'clipboard')
  vi.restoreAllMocks()
  window.history.replaceState({}, '', '/')
})

describe('confirmación en lugar del formulario (T-FE-22.01, CA-B-07-13)', () => {
  it('tras 201 el formulario desaparece y se ve el enlace de seguimiento de solo lectura', async () => {
    const before = `/jobs/${PUBLISHED.id}`
    await applyThroughTheApp()

    expect(screen.queryByRole('form', { name: label('applications.title') })).not.toBeInTheDocument()
    expect(screen.queryByLabelText(label('applications.fields.candidateName'))).not.toBeInTheDocument()
    expect(linkField()).toHaveValue(`${window.location.origin}/tracking#${TOKEN}`)
    expect(linkField()).toHaveAttribute('readonly')
    expect(window.location.pathname + window.location.search + window.location.hash).toBe(before)
  })

  it('muestra el aviso de que el enlace no se recupera, asociado al campo', async () => {
    await applyThroughTheApp()

    expect(screen.getByText(label('applications.confirmation.notRecoverable'))).toBeVisible()
    expect(linkField()).toHaveAccessibleDescription(
      expect.stringContaining(label('applications.confirmation.notRecoverable')),
    )
  })

  it('la pantalla del enlace no repite «Postúlate a esta vacante»: su título es el de la confirmación', async () => {
    await applyThroughTheApp()

    expect(screen.queryByText(label('applications.title'))).not.toBeInTheDocument()
    expect(screen.getAllByRole('heading', { level: 1 })).toEqual([
      screen.getByRole('heading', { name: label('applications.confirmation.title') }),
    ])
    expect(
      screen.getByRole('region', { name: label('applications.confirmation.title') }),
    ).toContainElement(linkField())
  })

  it('el foco va al título de la confirmación', async () => {
    await applyThroughTheApp()

    await waitFor(() =>
      expect(screen.getByRole('heading', { name: label('applications.confirmation.title') })).toHaveFocus(),
    )
  })
})

describe('botón de copiar (T-FE-22.02, CA-B-07-13)', () => {
  it('copia el enlace exacto y anuncia «copiado» en una región viva', async () => {
    const user = userEvent.setup()
    const writeText = stubClipboard(() => Promise.resolve())
    renderConfirmation()

    await user.click(copyButton())

    expect(writeText).toHaveBeenCalledWith(LINK)
    const status = screen.getByRole('status')
    await waitFor(() => expect(status).toHaveTextContent(label('applications.confirmation.copied')))
    expect(status).not.toContainElement(copyButton())
    // Copiar es idempotente: el botón sigue disponible para repetir.
    expect(copyButton()).toBeEnabled()
  })

  it('la región viva existe vacía antes de copiar', () => {
    renderConfirmation()

    expect(screen.getByRole('status')).toHaveTextContent('')
  })

  it('al copiar dos veces el segundo aviso cambia para que se vuelva a anunciar', async () => {
    const user = userEvent.setup()
    stubClipboard(() => Promise.resolve())
    renderConfirmation()

    await user.click(copyButton())
    await waitFor(() => expect(screen.getByRole('status').textContent).not.toBe(''))
    const first = screen.getByRole('status').textContent
    await user.click(copyButton())

    await waitFor(() => expect(screen.getByRole('status').textContent).not.toBe(first))
    expect(screen.getByRole('status').textContent?.trim()).toBe(label('applications.confirmation.copied'))
  })

  it.each([
    ['no existe clipboard', () => removeClipboard()],
    ['clipboard falla', () => stubClipboard(() => Promise.reject(new Error('denied')))],
  ])('si %s, deja el enlace seleccionado y pide copiarlo a mano', async (_, setUp) => {
    const user = userEvent.setup()
    setUp()
    renderConfirmation()

    await user.click(copyButton())

    await waitFor(() =>
      expect(screen.getByRole('status')).toHaveTextContent(label('applications.confirmation.copyFailed')),
    )
    const field = linkField() as HTMLInputElement
    expect(field).toHaveFocus()
    expect(field.selectionStart).toBe(0)
    expect(field.selectionEnd).toBe(LINK.length)
  })
})

describe('el token no se guarda en ningún sitio (T-FE-22.03, RNF-FE-09)', () => {
  it('tras 201 no está en localStorage, sessionStorage, la URL, el título ni la consola', async () => {
    const consoleCalls: unknown[][] = []
    for (const method of ['log', 'info', 'warn', 'error', 'debug'] as const) {
      vi.spyOn(console, method).mockImplementation((...args: unknown[]) => {
        consoleCalls.push(args)
      })
    }

    await applyThroughTheApp()

    const stored = (storage: Storage) =>
      Array.from({ length: storage.length }, (_, index) => {
        const key = storage.key(index) ?? ''
        return `${key}=${storage.getItem(key) ?? ''}`
      }).join('\n')
    expect(stored(localStorage)).not.toContain(TOKEN)
    expect(stored(sessionStorage)).not.toContain(TOKEN)
    expect(window.location.href).not.toContain(TOKEN)
    expect(document.title).not.toContain(TOKEN)
    expect(consoleCalls.some((args) => args.map(String).join(' ').includes(TOKEN))).toBe(false)
  })
})

describe('código de verificación en la confirmación (T-FE-43, CA-F1-06-01, CA-F1-06-11)', () => {
  const CODE = '7f3a-9c0d-a2'

  it('la 201 con código muestra los grupos, el botón de copiar y el anuncio', async () => {
    const user = await applyThroughTheApp(CODE)
    // Tras setup(): user-event sustituye navigator.clipboard por el suyo.
    const writeText = stubClipboard(() => Promise.resolve())

    const section = screen.getByRole('region', {
      name: label('ownershipVerification.confirmation.title'),
    })
    expect(within(section).getByTestId('ownership-code').textContent).toBe(CODE)
    expect(
      within(section).getByText(label('ownershipVerification.confirmation.description')),
    ).toBeInTheDocument()

    await user.click(
      within(section).getByRole('button', { name: label('ownershipVerification.copy.copy') }),
    )

    expect(writeText).toHaveBeenCalledWith(CODE)
    await waitFor(() =>
      expect(within(section).getByRole('status')).toHaveTextContent(
        label('ownershipVerification.copy.copied'),
      ),
    )
  })

  it('sin cuentas no aparece nada del código', async () => {
    await applyThroughTheApp(null)

    expect(screen.queryByTestId('ownership-code')).not.toBeInTheDocument()
    expect(
      screen.queryByRole('heading', { name: label('ownershipVerification.confirmation.title') }),
    ).not.toBeInTheDocument()
  })

  it('el código no queda en la URL, almacenamiento, título ni logs', async () => {
    const consoleCalls: unknown[][] = []
    for (const method of ['log', 'info', 'warn', 'error', 'debug'] as const) {
      vi.spyOn(console, method).mockImplementation((...args: unknown[]) => {
        consoleCalls.push(args)
      })
    }

    await applyThroughTheApp(CODE)

    const stored = (storage: Storage) =>
      Array.from({ length: storage.length }, (_, index) => {
        const key = storage.key(index) ?? ''
        return `${key}=${storage.getItem(key) ?? ''}`
      }).join('\n')
    expect(stored(localStorage)).not.toContain(CODE)
    expect(stored(sessionStorage)).not.toContain(CODE)
    expect(window.location.href).not.toContain(CODE)
    expect(document.title).not.toContain(CODE)
    expect(consoleCalls.some((args) => args.map(String).join(' ').includes(CODE))).toBe(false)
  })
})
