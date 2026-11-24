import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { afterEach, describe, expect, it } from 'vitest'
import App from '../../app/App'
import { API_URL } from '../../lib/api'
import { server } from '../../test/msw/server'
import { MOCK_APPLICATIONS, publishMockFeedback } from '../../test/msw/state'
import { formatDate } from '../i18n/format'
import { translate, type Locale, type TranslationKey } from '../i18n/i18n'

const TRACKING_URL = `${API_URL}/v1/applications/tracking`
const text = (key: TranslationKey, locale: Locale = 'es') => translate(locale, key)
const RECEIVED = MOCK_APPLICATIONS.find((item) => item.stage === 'received')!

/** Cuenta las peticiones de seguimiento y el token de cada una, sin cambiar la respuesta. */
function watchRequests() {
  const tokens: (string | null)[] = []
  server.use(
    http.get(TRACKING_URL, ({ request }) => {
      tokens.push(request.headers.get('X-Tracking-Token'))
      // Sin respuesta: la petición sigue al handler del mock.
    }),
  )
  return tokens
}

function respondWith(body: Record<string, unknown>, status = 200) {
  server.use(http.get(TRACKING_URL, () => HttpResponse.json(body, { status })))
}

function tracking(stage: string, declaredSkills: { slug: string; name: string }[] = []) {
  return {
    job_opening: { id: '10000000-0000-4000-8000-000000000002', title: 'Data analyst', status: 'published' },
    applied_at: '2026-11-18T10:00:00.000Z',
    stage,
    declared_skills: declaredSkills,
    analysis_status: 'pending',
    analysis_error: null,
    ownership_challenge_code: null,
    verified_profile: { account: null, detected_skills: [], declared_only_skills: [] },
  }
}

function renderAt(url: string) {
  window.history.replaceState({}, '', url)
  return render(<App />)
}

/** El valor (`dd`) que sigue a un término (`dt`) del resumen. */
function field(key: TranslationKey, locale: Locale = 'es') {
  const term = screen.getByText(text(key, locale), { selector: 'dt' })
  const value = term.nextElementSibling
  if (!value) throw new Error(`Falta el valor de ${key}`)
  return value as HTMLElement
}

afterEach(() => {
  window.history.replaceState({}, '', '/')
})

describe('seguimiento: enlace no válido (T-FE-23.01, CA-B-08-06)', () => {
  it.each(['/tracking', '/tracking#'])('%s muestra «enlace no válido» sin reintento ni petición', async (url) => {
    const tokens = watchRequests()
    renderAt(url)

    expect(await screen.findByRole('heading', { level: 1, name: text('tracking.invalidLinkTitle') })).toBeInTheDocument()
    expect(screen.getByText(text('tracking.invalidLink'))).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: text('common.retry') })).not.toBeInTheDocument()
    expect(tokens).toEqual([])
  })

  it('el título del documento es el genérico tracking.title', async () => {
    renderAt('/tracking')

    await screen.findByRole('heading', { level: 1, name: text('tracking.invalidLinkTitle') })
    expect(document.title).toBe(`${text('tracking.title')} | ${text('common.appName')}`)
  })
})

describe('seguimiento cargado (T-FE-23.02, CA-B-08-01)', () => {
  it('con un token válido muestra la vacante, la fecha, la etapa visible y las habilidades', async () => {
    const tokens = watchRequests()
    renderAt(`/tracking#${RECEIVED.trackingToken}`)

    expect(await screen.findByRole('heading', { level: 1, name: text('tracking.title') })).toBeInTheDocument()
    expect(await screen.findByText('Data analyst')).toBeInTheDocument()
    expect(field('tracking.jobOpening')).toHaveTextContent('Data analyst')
    expect(field('tracking.appliedAt')).toHaveTextContent(formatDate('es', RECEIVED.createdAt))
    expect(within(field('tracking.appliedAt')).getByText(formatDate('es', RECEIVED.createdAt))).toHaveAttribute(
      'datetime',
      RECEIVED.createdAt,
    )
    expect(field('tracking.stage')).toHaveTextContent(text('tracking.stages.received'))
    expect(field('tracking.stage')).toHaveTextContent(text('tracking.stageDescriptions.received'))
    const skills = within(field('tracking.declaredSkills')).getAllByRole('listitem')
    expect(skills.map((item) => item.textContent)).toEqual(['PostgreSQL', 'Python'])
    expect(tokens).toEqual([RECEIVED.trackingToken])
  })

  it.each(['received', 'in_review', 'rejected'] as const)('traduce la etapa visible %s', async (stage) => {
    respondWith(tracking(stage))
    renderAt('/tracking#un-token')

    await screen.findByText('Data analyst')
    expect(field('tracking.stage')).toHaveTextContent(text(`tracking.stages.${stage}`))
    expect(field('tracking.stage')).toHaveTextContent(text(`tracking.stageDescriptions.${stage}`))
  })

  it('T-FE-26.04 el resumen es una lista de definición válida: cada par dt/dd va en un div hijo del dl', async () => {
    respondWith(tracking('in_review', [{ slug: 'python', name: 'Python' }]))
    const { container } = renderAt('/tracking#un-token')

    await screen.findByText('Data analyst')
    const list = container.querySelector('dl')
    expect(list).not.toBeNull()
    // Lighthouse (axe `definition-list` y `dlitem`): el dl solo admite dt, dd o
    // div, y cada div solo un par dt/dd, sin otro div en medio.
    const groups = [...(list?.children ?? [])]
    expect(groups).toHaveLength(4)
    for (const group of groups) {
      expect(group.tagName).toBe('DIV')
      expect([...group.children].map((child) => child.tagName)).toEqual(['DT', 'DD'])
    }
  })

  it('sin habilidades declaradas lo dice', async () => {
    respondWith(tracking('in_review'))
    renderAt('/tracking#un-token')

    await screen.findByText('Data analyst')
    expect(field('tracking.declaredSkills')).toHaveTextContent(text('tracking.noDeclaredSkills'))
  })

  it('al cambiar de idioma cambian la etapa y la fecha, pero no el título de la vacante', async () => {
    respondWith(tracking('in_review', [{ slug: 'python', name: 'Python' }]))
    renderAt('/tracking#un-token')
    const user = userEvent.setup()

    await screen.findByText('Data analyst')
    expect(field('tracking.stage')).toHaveTextContent(text('tracking.stages.in_review'))

    await user.selectOptions(screen.getByRole('combobox', { name: 'Idioma' }), 'en')

    expect(field('tracking.stage', 'en')).toHaveTextContent(text('tracking.stages.in_review', 'en'))
    expect(field('tracking.appliedAt', 'en')).toHaveTextContent(formatDate('en', '2026-11-18T10:00:00.000Z'))
    expect(field('tracking.jobOpening', 'en')).toHaveTextContent('Data analyst')
    expect(within(field('tracking.declaredSkills', 'en')).getByRole('listitem')).toHaveTextContent('Python')
  })

  it('el token no aparece en el título del documento', async () => {
    renderAt(`/tracking#${RECEIVED.trackingToken}`)

    await screen.findByText('Data analyst')
    expect(document.title).toBe(`${text('tracking.title')} | ${text('common.appName')}`)
    expect(document.title).not.toContain(RECEIVED.trackingToken)
  })
})

describe('seguimiento: 404, errores y cambio de fragmento (T-FE-23.03, CA-B-08-06)', () => {
  it('un 404 muestra «enlace no válido» sin reintento', async () => {
    renderAt('/tracking#no-existe')

    expect(await screen.findByRole('heading', { level: 1, name: text('tracking.invalidLinkTitle') })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: text('common.retry') })).not.toBeInTheDocument()
  })

  it('un 500 muestra un error con reintento que vuelve a pedir', async () => {
    let calls = 0
    server.use(
      http.get(TRACKING_URL, () => {
        calls += 1
        return calls === 1
          ? HttpResponse.json({ code: 'internal_error', message: 'interno' }, { status: 500 })
          : HttpResponse.json(tracking('received'))
      }),
    )
    renderAt('/tracking#un-token')
    const user = userEvent.setup()

    expect(await screen.findByRole('alert')).toHaveTextContent(text('errors.unknown'))
    await user.click(screen.getByRole('button', { name: text('common.retry') }))

    expect(await screen.findByText('Data analyst')).toBeInTheDocument()
    expect(calls).toBe(2)
  })

  it('un error de red muestra un error con reintento', async () => {
    server.use(http.get(TRACKING_URL, () => HttpResponse.error()))
    renderAt('/tracking#un-token')

    expect(await screen.findByRole('alert')).toHaveTextContent(text('errors.network'))
    expect(screen.getByRole('button', { name: text('common.retry') })).toBeInTheDocument()
  })

  it('al cambiar el fragmento se pide con el token nuevo', async () => {
    const tokens = watchRequests()
    const other = MOCK_APPLICATIONS.find((item) => item.stage === 'interview')!
    renderAt(`/tracking#${RECEIVED.trackingToken}`)

    await waitFor(() => expect(field('tracking.stage')).toHaveTextContent(text('tracking.stages.received')))

    act(() => {
      window.location.hash = other.trackingToken
    })

    await waitFor(() => expect(tokens).toEqual([RECEIVED.trackingToken, other.trackingToken]))
    await waitFor(() => expect(field('tracking.stage')).toHaveTextContent(text('tracking.stages.in_review')))
  })

  it('pasar de un token válido a un fragmento vacío muestra «enlace no válido» sin pedir', async () => {
    const tokens = watchRequests()
    renderAt(`/tracking#${RECEIVED.trackingToken}`)

    await screen.findByText('Data analyst')
    act(() => {
      window.location.hash = ''
    })

    expect(await screen.findByRole('heading', { level: 1, name: text('tracking.invalidLinkTitle') })).toBeInTheDocument()
    expect(tokens).toEqual([RECEIVED.trackingToken])
  })
})

describe('el seguimiento no muestra nada de F3 (T-FE-97, RF-B-08)', () => {
  /** Todos los textos de `fit.*` del idioma, sin la parte variable de las plantillas. */
  function fitTexts(locale: Locale): string[] {
    const keys: TranslationKey[] = [
      'fit.scoreColumn',
      'fit.coversRequired',
      'fit.sortBestFit',
      'fit.sortNewest',
      'fit.onlyCovering',
      'fit.requiredSummary.one',
      'fit.requiredSummary.other',
      'fit.preferredSummary.one',
      'fit.preferredSummary.other',
      'fit.statusMet',
      'fit.statusPartial',
      'fit.statusDeclared',
      'fit.statusNoEvidence',
      'fit.provisionalScoreNotice',
      'fit.analysisFailedScoreNotice',
      'fit.unverifiedEvidenceNotice',
      'fit.evidenceTruncated',
      'fit.computedAt',
      'fit.notComputed',
      'fit.emptyState',
      'fit.emptyFilteredState',
      'fit.errorState',
      'fit.retry',
    ] as TranslationKey[]
    return keys.map((key) => text(key, locale).split('{{')[0]!.trim()).filter((value) => value.length > 0)
  }

  /** Por error, la API devuelve los campos de F3 del panel al candidato. */
  const leakedFit = {
    ...tracking('in_review', [{ slug: 'python', name: 'Python' }]),
    fit_score: 67.86,
    covers_all_required_skills: true,
    fit: {
      score: 67.86,
      covers_all_required_skills: true,
      computed_at: '2026-11-20T10:00:00Z',
      required: { covered: 2, total: 2 },
      preferred: { covered: 0, total: 1 },
      requirements: [
        {
          skill: { slug: 'fastapi', name: 'FastAPI', category: 'framework' },
          requirement_type: 'required',
          status: 'met',
          repository_count: 4,
          last_activity_at: '2026-10-02T12:00:00Z',
          evidence_count: 7,
          unverified_evidence_count: 0,
          evidence: [
            {
              repository_full_name: 'laura-dev/fastapi-1',
              repository_url: 'https://github.com/laura-dev/fastapi-1',
              file_path: 'pyproject.toml',
              evidence_url: 'https://github.com/laura-dev/fastapi-1/blob/main/pyproject.toml',
            },
          ],
        },
      ],
    },
  }

  it.each(['es', 'en'] as const)('CA-API-45 (%s) no pinta la puntuación, los requisitos ni textos fit.*', async (locale) => {
    respondWith(leakedFit)
    window.localStorage.setItem('nexotech.locale', locale)
    renderAt('/tracking#un-token')

    await screen.findByText('Data analyst')
    await waitFor(() => expect(screen.getByText('Python')).toBeInTheDocument())
    expect(field('tracking.stage', locale)).toHaveTextContent(text('tracking.stages.in_review', locale))
    const page = document.body.textContent ?? ''

    expect(page).not.toMatch(/67([.,]86)?/)
    expect(page).not.toContain('FastAPI')
    expect(page).not.toContain('laura-dev')
    expect(document.querySelector('a[href*="laura-dev"]')).toBeNull()
    for (const fitText of [...fitTexts('es'), ...fitTexts('en')]) {
      expect(page).not.toContain(fitText)
    }
    expect(screen.queryByRole('region', { name: /encaje|fit/i })).not.toBeInTheDocument()
  })
})

describe('retroalimentación en el seguimiento (T-FE-134, RF-F6-04.3, .8, .10)', () => {
  const IVAN = MOCK_APPLICATIONS.find((item) => item.stage === 'rejected')!
  const feedbackHeading = (locale: Locale = 'es') =>
    screen.queryByRole('heading', { level: 2, name: text('tracking.feedback.title', locale) })

  it('CA-F6-04-03 con in_review y feedback: null no aparece la sección', async () => {
    renderAt(`/tracking#${IVAN.trackingToken}`)

    await screen.findByText('Data analyst')
    expect(field('tracking.stage')).toHaveTextContent(text('tracking.stages.in_review'))
    expect(feedbackHeading()).toBeNull()
    // El borrador sin publicar no llega al candidato.
    expect(screen.queryByText(/Gracias por tu interés/)).toBeNull()
  })

  it('CA-F6-04-08 después de publicar se ven la etapa "Descartada", el texto y la fecha', async () => {
    const result = publishMockFeedback(IVAN.id, 'Gracias, Iván.\nTe recomendamos https://www.postgresql.org/docs/')
    if (typeof result === 'string') throw new Error(result)
    const publishedAt = result.feedback!.publishedAt!
    renderAt(`/tracking#${IVAN.trackingToken}`)

    expect(await screen.findByRole('heading', { level: 2, name: text('tracking.feedback.title') })).toBeVisible()
    expect(field('tracking.stage')).toHaveTextContent(text('tracking.stages.rejected'))
    expect(screen.getByTestId('published-feedback-text').textContent).toBe(
      'Gracias, Iván.\nTe recomendamos https://www.postgresql.org/docs/',
    )
    expect(screen.getByRole('link', { name: 'https://www.postgresql.org/docs/' })).toHaveAttribute(
      'rel',
      'noopener noreferrer',
    )
    expect(screen.getByText(formatDate('es', publishedAt))).toBeVisible()
  })

  it('CA-F6-04-08 la sección cambia de idioma con la interfaz, pero el texto no se traduce', async () => {
    publishMockFeedback(IVAN.id, 'Texto en español')
    renderAt(`/tracking#${IVAN.trackingToken}`)
    const user = userEvent.setup()
    await screen.findByRole('heading', { level: 2, name: text('tracking.feedback.title') })

    await user.selectOptions(screen.getByRole('combobox', { name: 'Idioma' }), 'en')

    expect(feedbackHeading('en')).toBeVisible()
    expect(screen.getByTestId('published-feedback-text')).toHaveTextContent('Texto en español')
  })

  it('CA-F6-04-10 si la API devuelve campos internos en feedback, el DOM no muestra nota, avisos, origen ni puntuación', async () => {
    respondWith({
      ...tracking('rejected'),
      feedback: {
        text: 'Texto publicado.',
        published_at: '2026-11-24T12:00:00.000Z',
        source: 'template',
        fallback_reason: 'output_rejected',
        generated_without_analysis: true,
        learning_path_shortened: true,
        internal_note: 'NOTA-INTERNA-SECRETA',
        fit_score: 42.5,
      },
    })
    renderAt('/tracking#un-token')

    await screen.findByRole('heading', { level: 2, name: text('tracking.feedback.title') })
    const page = document.body.textContent ?? ''
    expect(screen.getByText('Texto publicado.')).toBeVisible()
    expect(page).not.toContain('NOTA-INTERNA-SECRETA')
    expect(page).not.toContain('42.5')
    expect(page).not.toContain('42,5')
    expect(page).not.toMatch(/template|output_rejected|llm/)
    for (const locale of ['es', 'en'] as const) {
      for (const key of [
        'feedback.notices.fallback.output_rejected',
        'feedback.notices.withoutAnalysis',
        'feedback.notices.learningPathShortened',
        'feedback.draftHint',
      ] as const) {
        expect(page).not.toContain(text(key, locale))
      }
    }
  })
})
