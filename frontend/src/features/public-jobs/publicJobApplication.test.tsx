import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { cwd } from 'node:process'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from '../../app/App'
import { CTA_PILL_CLASS } from '../../components/ui/cta'
import { setReducedMotion } from '../../test/matchMedia'
import { MOCK_JOB_POSTING_DETAILS, MOCK_SKILLS } from '../../test/msw/state'
import { translate, type TranslationKey } from '../i18n/i18n'

const css = readFileSync(resolve(cwd(), 'src/index.css'), 'utf8')

function label(key: TranslationKey): string {
  return translate('es', key)
}

function posting(status: 'published' | 'closed') {
  const found = MOCK_JOB_POSTING_DETAILS.find((item) => item.status === status)
  if (!found) throw new Error(`Falta una vacante ${status}`)
  return found
}

function renderAt(url: string) {
  window.history.replaceState({}, '', url)
  return render(<App />)
}

/** jsdom no tiene View Transitions: se simula aplicando el cambio al momento. */
function stubViewTransitions() {
  const types: (string | undefined)[] = []
  const start = vi.fn((update: () => void) => {
    types.push(document.documentElement.dataset.transition)
    update()
    return { finished: Promise.resolve() }
  })
  Object.defineProperty(document, 'startViewTransition', { value: start, configurable: true, writable: true })
  return { start, types }
}

const applyButton = () => screen.getByRole('button', { name: new RegExp(label('applications.apply')) })
const backButton = () => screen.getByRole('button', { name: label('applications.backToDescription') })
const form = () => screen.queryByRole('form', { name: label('applications.title') })
const formHeading = () => screen.getByRole('heading', { level: 1, name: label('applications.title') })

async function openPublished() {
  const published = posting('published')
  renderAt(`/jobs/${published.id}`)
  await screen.findByRole('heading', { level: 1, name: published.title })
  return published
}

beforeEach(() => {
  setReducedMotion(false)
})

afterEach(() => {
  Reflect.deleteProperty(document, 'startViewTransition')
  setReducedMotion(false)
  window.history.replaceState({}, '', '/')
})

describe('botón de postularse en el detalle público (T-FE-21.08, RF-B-07)', () => {
  it('una vacante publicada muestra la descripción y, debajo, el botón de postularse', async () => {
    const published = await openPublished()

    const description = screen.getByText(published.description)
    expect(description).toBeVisible()
    expect(form()).not.toBeInTheDocument()
    expect(
      description.compareDocumentPosition(applyButton()) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy()
    // Mismo estilo que «Ver descripción» de la landing.
    expect(applyButton().className).toContain(CTA_PILL_CLASS)
    expect(applyButton()).toHaveAccessibleName(`${label('applications.apply')} ${published.title}`)
  })

  it('postularse oculta la descripción, muestra el formulario con una transición y lleva el foco a su título', async () => {
    const { start, types } = stubViewTransitions()
    const published = await openPublished()

    await userEvent.setup().click(applyButton())

    expect(start).toHaveBeenCalledTimes(1)
    expect(types).toEqual(['apply-forward'])
    expect(screen.getByText(published.description)).not.toBeVisible()
    expect(form()).toBeVisible()
    await waitFor(() => expect(formHeading()).toHaveFocus())
    await waitFor(() => expect(document.documentElement.dataset.transition).toBeUndefined())
  })

  it('la pantalla del formulario solo tiene su título, el formulario y la vuelta a la descripción', async () => {
    const published = await openPublished()

    await userEvent.setup().click(applyButton())

    // Sin los datos de la vacante ni la vuelta al listado: solo el formulario.
    expect(screen.queryByRole('heading', { level: 1, name: published.title })).not.toBeInTheDocument()
    expect(screen.getAllByRole('heading', { level: 1 })).toEqual([formHeading()])
    for (const element of screen.getAllByText(label('publicJobs.level'), { exact: false })) {
      expect(element).not.toBeVisible()
    }
    expect(screen.queryByRole('link', { name: label('publicJobs.backToList') })).not.toBeInTheDocument()
    expect(document.body).not.toHaveTextContent(/no pedimos CV/i)
    expect(backButton()).toBeVisible()
    expect(form()).toBeVisible()
  })

  it('al volver reaparecen los datos de la vacante y la vuelta al listado', async () => {
    const published = await openPublished()
    const user = userEvent.setup()

    await user.click(applyButton())
    await user.click(backButton())

    expect(screen.getByRole('heading', { level: 1, name: published.title })).toBeVisible()
    expect(screen.getByRole('link', { name: label('publicJobs.backToList') })).toBeVisible()
    expect(screen.queryByRole('heading', { level: 1, name: label('applications.title') })).not.toBeInTheDocument()
  })

  it('volver a la descripción no pierde lo escrito y devuelve el foco al botón', async () => {
    const { types } = stubViewTransitions()
    const published = await openPublished()
    const user = userEvent.setup()

    await user.click(applyButton())
    await user.type(screen.getByLabelText(label('applications.fields.candidateName')), 'Nora Díaz')
    await user.type(screen.getByLabelText(label('applications.fields.githubUsername')), 'nora-dev')
    await user.click(await screen.findByRole('checkbox', { name: MOCK_SKILLS[0]?.name ?? '' }))

    await user.click(backButton())
    expect(types).toEqual(['apply-forward', 'apply-backward'])
    expect(screen.getByText(published.description)).toBeVisible()
    expect(form()).not.toBeInTheDocument()
    await waitFor(() => expect(applyButton()).toHaveFocus())

    await user.click(applyButton())
    expect(screen.getByLabelText(label('applications.fields.candidateName'))).toHaveValue('Nora Díaz')
    expect(screen.getByLabelText(label('applications.fields.githubUsername'))).toHaveValue('nora-dev')
    expect(screen.getByRole('checkbox', { name: MOCK_SKILLS[0]?.name ?? '' })).toBeChecked()
  })

  it('con movimiento reducido cambia sin transición y mueve el foco igual', async () => {
    const { start } = stubViewTransitions()
    setReducedMotion(true)
    await openPublished()

    await userEvent.setup().click(applyButton())

    expect(start).not.toHaveBeenCalled()
    expect(form()).toBeVisible()
    expect(formHeading()).toHaveFocus()
  })

  it('sin View Transitions en el navegador también funciona', async () => {
    await openPublished()

    await userEvent.setup().click(applyButton())

    expect(form()).toBeVisible()
    expect(document.documentElement.dataset.transition).toBeUndefined()
  })

  it('la transición en cada sentido tiene su animación y se anula con movimiento reducido', () => {
    const motion = css.slice(css.indexOf('@media (prefers-reduced-motion: no-preference)'))
    for (const direction of ['apply-forward', 'apply-backward']) {
      expect(motion).toMatch(
        new RegExp(`html\\[data-transition="${direction}"\\]::view-transition-new\\(root\\)`),
      )
    }
  })

  it('una vacante cerrada no tiene botón de postularse ni formulario y sí el aviso', async () => {
    const closed = posting('closed')
    renderAt(`/jobs/${closed.id}`)

    await screen.findByRole('heading', { level: 1, name: closed.title })
    expect(screen.getByText(label('publicJobs.closedNotice'))).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: new RegExp(label('applications.apply')) })).not.toBeInTheDocument()
    expect(screen.queryByLabelText(label('applications.fields.candidateName'))).not.toBeInTheDocument()
  })

  it('tras un 201 el formulario deja paso a la confirmación', async () => {
    await openPublished()
    const user = userEvent.setup()

    await user.click(applyButton())
    await user.type(screen.getByLabelText(label('applications.fields.candidateName')), 'Nora Díaz')
    await user.type(screen.getByLabelText(label('applications.fields.candidateEmail')), 'nora@example.com')
    await user.click(await screen.findByRole('checkbox', { name: MOCK_SKILLS[0]?.name ?? '' }))
    await user.click(screen.getByRole('button', { name: label('applications.submit') }))

    expect(await screen.findByText(label('applications.confirmation.title'))).toBeInTheDocument()
    expect(form()).not.toBeInTheDocument()
  })
})
