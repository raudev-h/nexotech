import { fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it } from 'vitest'
import { Link } from './Link'
import { RouterProvider } from './RouterProvider'
import { useRouter } from './useRouter'

function CurrentPath() {
  const { pathname } = useRouter()
  return <p data-testid="current-path">{pathname}</p>
}

function renderLink(props: { target?: string } = {}) {
  window.history.replaceState({}, '', '/panel')
  render(
    <RouterProvider>
      <Link to="/panel/jobs/new" className="enlace" {...props}>
        Nueva
      </Link>
      <CurrentPath />
    </RouterProvider>,
  )
}

afterEach(() => {
  window.history.replaceState({}, '', '/')
})

describe('Link (navegación SPA)', () => {
  it('pinta un enlace real con href y las props recibidas', () => {
    renderLink()

    const link = screen.getByRole('link', { name: 'Nueva' })
    expect(link).toHaveAttribute('href', '/panel/jobs/new')
    expect(link).toHaveClass('enlace')
  })

  it('un clic normal cambia la ruta sin recargar la página', async () => {
    renderLink()
    const historyLength = window.history.length

    await userEvent.click(screen.getByRole('link', { name: 'Nueva' }))

    expect(window.location.pathname).toBe('/panel/jobs/new')
    expect(screen.getByTestId('current-path')).toHaveTextContent('/panel/jobs/new')
    expect(window.history.length).toBe(historyLength + 1)
  })

  it.each([
    ['Ctrl', { ctrlKey: true }],
    ['Meta', { metaKey: true }],
    ['Shift', { shiftKey: true }],
    ['Alt', { altKey: true }],
  ])('con %s+clic deja actuar al navegador', (_name, modifiers) => {
    renderLink()
    const link = screen.getByRole('link', { name: 'Nueva' })
    const event = new MouseEvent('click', { bubbles: true, cancelable: true, ...modifiers })
    document.addEventListener('click', (e) => e.preventDefault(), { once: true })

    fireEvent(link, event)

    expect(screen.getByTestId('current-path')).toHaveTextContent('/panel')
    expect(screen.getByTestId('current-path')).not.toHaveTextContent('/panel/jobs/new')
  })

  it('con clic central deja actuar al navegador', () => {
    renderLink()
    const link = screen.getByRole('link', { name: 'Nueva' })
    document.addEventListener('click', (e) => e.preventDefault(), { once: true })

    fireEvent.click(link, { button: 1 })

    expect(screen.getByTestId('current-path')).not.toHaveTextContent('/panel/jobs/new')
  })

  it('con target="_blank" deja actuar al navegador', () => {
    renderLink({ target: '_blank' })
    const link = screen.getByRole('link', { name: 'Nueva' })
    document.addEventListener('click', (e) => e.preventDefault(), { once: true })

    fireEvent.click(link)

    expect(screen.getByTestId('current-path')).not.toHaveTextContent('/panel/jobs/new')
  })
})
