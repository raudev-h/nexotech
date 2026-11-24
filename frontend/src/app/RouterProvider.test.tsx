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

describe('navigate con state (T-FE-80, CA-F3-03-04)', () => {
  const LIST_STATE = { listSearch: '?sort=newest&page=2' }

  function StateProbe() {
    const { pathname, search, state, navigate } = useRouter()
    return (
      <>
        <output>{`${pathname}${search}|${JSON.stringify(state ?? null)}`}</output>
        <button type="button" onClick={() => navigate('/detalle', { state: LIST_STATE })}>
          con estado
        </button>
        <button
          type="button"
          onClick={() => navigate('/reemplazo', { replace: true, state: { listSearch: '?page=5' } })}
        >
          reemplazar con estado
        </button>
        <button type="button" onClick={() => navigate('/sin-estado')}>
          sin estado
        </button>
        <button type="button" onClick={() => navigate('/sin-estado-replace', { replace: true })}>
          replace sin estado
        </button>
      </>
    )
  }

  function renderStateProbe() {
    return render(
      <RouterProvider>
        <StateProbe />
      </RouterProvider>,
    )
  }

  it('guarda el estado en history.state y useRouter lo expone', async () => {
    const user = userEvent.setup()
    renderStateProbe()

    await user.click(screen.getByRole('button', { name: 'con estado' }))

    expect(window.location.pathname).toBe('/detalle')
    expect(window.history.state).toEqual(LIST_STATE)
    expect(screen.getByRole('status')).toHaveTextContent(`/detalle|${JSON.stringify(LIST_STATE)}`)
  })

  it('replace con estado sustituye la entrada sin añadir otra', async () => {
    const user = userEvent.setup()
    renderStateProbe()
    const before = window.history.length

    await user.click(screen.getByRole('button', { name: 'reemplazar con estado' }))

    expect(window.history.length).toBe(before)
    expect(window.location.pathname).toBe('/reemplazo')
    expect(window.history.state).toEqual({ listSearch: '?page=5' })
  })

  it('replace sin estado sigue sin añadir entradas', async () => {
    const user = userEvent.setup()
    renderStateProbe()
    const before = window.history.length

    await user.click(screen.getByRole('button', { name: 'replace sin estado' }))

    expect(window.history.length).toBe(before)
    expect(window.location.pathname).toBe('/sin-estado-replace')
  })

  it('sin state se comporta como antes: history.state vacío y estado nulo', async () => {
    const user = userEvent.setup()
    renderStateProbe()

    await user.click(screen.getByRole('button', { name: 'con estado' }))
    await user.click(screen.getByRole('button', { name: 'sin estado' }))

    expect(window.history.state).toEqual({})
    expect(screen.getByRole('status')).toHaveTextContent('/sin-estado|null')
  })

  it('volver atrás restaura el estado de esa entrada', async () => {
    const user = userEvent.setup()
    renderStateProbe()

    await user.click(screen.getByRole('button', { name: 'con estado' }))
    await user.click(screen.getByRole('button', { name: 'sin estado' }))
    await act(async () => {
      const popped = new Promise((resolve) =>
        window.addEventListener('popstate', resolve, { once: true }),
      )
      window.history.back()
      await popped
    })

    expect(screen.getByRole('status')).toHaveTextContent(`/detalle|${JSON.stringify(LIST_STATE)}`)
  })
})
