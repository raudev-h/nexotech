import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { cwd } from 'node:process'
import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import App from '../../app/App'
import { translate } from '../i18n/i18n'
import { COLOR_SCHEME_STORAGE_KEY } from './colorScheme'
import { setSystemColorScheme } from '../../test/matchMedia'

const t = (key: Parameters<typeof translate>[1]) => translate('es', key)

function meta() {
  return document.querySelector<HTMLMetaElement>('meta[name="color-scheme"]')
}

function selector() {
  return screen.getByRole('combobox', { name: t('theme.label') })
}

/** Una página sin foto: las pantallas con foto no ofrecen el selector de tema. */
function renderApp() {
  window.history.replaceState({}, '', '/ruta-sin-foto')
  return render(<App />)
}

beforeEach(() => {
  setSystemColorScheme('light')
})

afterEach(() => {
  meta()?.remove()
})

describe('preferencia de tema (T-FE-15.02)', () => {
  it('por defecto sigue al sistema y lo indica', () => {
    renderApp()

    expect(selector()).toHaveValue('system')
    expect(meta()?.content).toBe('light dark')
    expect(
      screen.getByRole('option', { name: `${t('theme.system')} (${t('theme.light')})` }),
    ).toBeInTheDocument()
  })

  it('elegir oscuro fija el esquema y lo guarda', async () => {
    renderApp()
    const user = userEvent.setup()

    await user.selectOptions(selector(), 'dark')

    expect(meta()?.content).toBe('dark')
    expect(localStorage.getItem(COLOR_SCHEME_STORAGE_KEY)).toBe('dark')
  })

  it('volver a «sistema» borra la preferencia guardada', async () => {
    localStorage.setItem(COLOR_SCHEME_STORAGE_KEY, 'light')
    renderApp()
    const user = userEvent.setup()

    expect(selector()).toHaveValue('light')
    await user.selectOptions(selector(), 'system')

    expect(meta()?.content).toBe('light dark')
    expect(localStorage.getItem(COLOR_SCHEME_STORAGE_KEY)).toBeNull()
  })

  it('arranca con la preferencia guardada', () => {
    localStorage.setItem(COLOR_SCHEME_STORAGE_KEY, 'dark')
    renderApp()

    expect(selector()).toHaveValue('dark')
    expect(meta()?.content).toBe('dark')
  })

  it('ignora un valor guardado no válido', () => {
    localStorage.setItem(COLOR_SCHEME_STORAGE_KEY, 'sepia')
    renderApp()

    expect(selector()).toHaveValue('system')
    expect(meta()?.content).toBe('light dark')
  })

  it('el texto de «sistema» sigue los cambios del sistema operativo', () => {
    renderApp()

    act(() => setSystemColorScheme('dark'))

    expect(
      screen.getByRole('option', { name: `${t('theme.system')} (${t('theme.dark')})` }),
    ).toBeInTheDocument()
  })

  it('se sincroniza si otra pestaña cambia la preferencia', () => {
    renderApp()

    act(() => {
      localStorage.setItem(COLOR_SCHEME_STORAGE_KEY, 'dark')
      window.dispatchEvent(
        new StorageEvent('storage', { key: COLOR_SCHEME_STORAGE_KEY, newValue: 'dark' }),
      )
    })

    expect(selector()).toHaveValue('dark')
    expect(meta()?.content).toBe('dark')
  })

  it('las opciones están en los dos idiomas', async () => {
    renderApp()
    const user = userEvent.setup()

    await user.selectOptions(
      screen.getByRole('combobox', { name: t('common.language') }),
      'en',
    )

    expect(
      screen.getByRole('combobox', { name: translate('en', 'theme.label') }),
    ).toBeInTheDocument()
    expect(screen.getByRole('option', { name: translate('en', 'theme.dark') })).toBeInTheDocument()
  })
})

describe('tema sin parpadeo ni dependencia de JS (T-FE-15.02)', () => {
  const html = readFileSync(resolve(cwd(), 'index.html'), 'utf8')
  const css = readFileSync(resolve(cwd(), 'src/index.css'), 'utf8')

  it('index.html declara color-scheme y aplica la preferencia antes del primer pintado', () => {
    const metaAt = html.indexOf('<meta name="color-scheme" content="light dark"')
    const inlineScriptAt = html.indexOf(`localStorage.getItem('${COLOR_SCHEME_STORAGE_KEY}')`)
    const moduleAt = html.indexOf('type="module"')

    expect(metaAt).toBeGreaterThan(-1)
    expect(inlineScriptAt).toBeGreaterThan(metaAt)
    expect(inlineScriptAt).toBeLessThan(moduleAt)
    expect(html).toMatch(/<script>\s*try\s*\{/)
  })

  it('el CSS lleva el <meta> a la propiedad color-scheme', () => {
    expect(css).toContain(':has(> head > meta[name="color-scheme"][content="dark"])')
    expect(css).toContain(':has(> head > meta[name="color-scheme"][content="light"])')
  })
})
