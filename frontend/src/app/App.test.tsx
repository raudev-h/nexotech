import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { render, screen } from '@testing-library/react'
import App from './App'

function renderAt(pathname: string) {
  window.history.replaceState({}, '', pathname)
  return render(<App />)
}

describe('App shell', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  afterEach(() => {
    window.history.replaceState({}, '', '/')
  })

  it('monta i18n, el selector y la ruta raíz', () => {
    renderAt('/')

    expect(document.querySelector('[data-route="home"]')).not.toBeNull()
    expect(screen.getByRole('combobox', { name: 'Idioma' })).toBeInTheDocument()
  })

  it('resuelve la ruta de login', () => {
    renderAt('/login')

    expect(document.querySelector('[data-route="login"]')).not.toBeNull()
  })

  it('resuelve una ruta desconocida como no encontrada', () => {
    renderAt('/ruta-inexistente')

    expect(document.querySelector('[data-route="notFound"]')).not.toBeNull()
  })

  it('renderiza la ruta profunda de edición', () => {
    renderAt('/panel/jobs/9/edit')

    expect(document.querySelector('[data-route="panelJobEdit"]')).not.toBeNull()
  })
})
