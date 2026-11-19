import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it } from 'vitest'
import { RouterProvider } from './RouterProvider'
import { useRouter } from './useRouter'

function Probe() {
  const { pathname, search, navigate } = useRouter()
  return (
    <>
      <output>{`${pathname}${search}`}</output>
      {['/?level=senior', '/?level=junior', '/?skill_id=abc'].map((to) => (
        <button key={to} type="button" onClick={() => navigate(to)}>
          {to}
        </button>
      ))}
    </>
  )
}

function renderProbe() {
  return render(
    <RouterProvider>
      <Probe />
    </RouterProvider>,
  )
}

afterEach(() => {
  window.history.replaceState({}, '', '/')
})

describe('RouterProvider y la query string (T-FE-10.05)', () => {
  it('expone la query inicial de la URL', () => {
    window.history.replaceState({}, '', '/?level=junior')
    renderProbe()

    expect(screen.getByRole('status')).toHaveTextContent('/?level=junior')
  })

  it('navegar solo cambiando la query actualiza la URL y el contexto', async () => {
    const user = userEvent.setup()
    renderProbe()

    await user.click(screen.getByRole('button', { name: '/?skill_id=abc' }))

    expect(window.location.search).toBe('?skill_id=abc')
    expect(screen.getByRole('status')).toHaveTextContent('/?skill_id=abc')
  })

  it('volver atrás restaura la query anterior', async () => {
    const user = userEvent.setup()
    renderProbe()

    await user.click(screen.getByRole('button', { name: '/?level=senior' }))
    await user.click(screen.getByRole('button', { name: '/?level=junior' }))
    await act(async () => {
      const popped = new Promise((resolve) =>
        window.addEventListener('popstate', resolve, { once: true }),
      )
      window.history.back()
      await popped
    })

    expect(screen.getByRole('status')).toHaveTextContent('/?level=senior')
  })
})
