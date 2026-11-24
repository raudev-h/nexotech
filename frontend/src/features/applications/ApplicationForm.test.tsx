import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { delay, http, HttpResponse } from 'msw'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { API_URL } from '../../lib/api'
import { server } from '../../test/msw/server'
import {
  MOCK_CODE_HOST_USERNAMES,
  MOCK_PUBLISHED_JOB_OPENING_ID,
  MOCK_SKILLS,
} from '../../test/msw/state'
import { I18nProvider } from '../i18n/I18nProvider'
import { translate, type Locale, type TranslationKey } from '../i18n/i18n'
import { ApplicationForm } from './ApplicationForm'

const CREATE_URL = `${API_URL}/v1/job-openings/:id/applications`
const INTERNAL = 'MENSAJE_INTERNO_DEL_BACKEND'

function text(key: TranslationKey, locale: Locale = 'es') {
  return translate(locale, key)
}

/** Cuenta los POST de postulación sin cambiar la respuesta del mock. */
function countSubmissions() {
  const calls = { count: 0 }
  server.use(
    http.post(CREATE_URL, () => {
      calls.count += 1
      // Sin respuesta: la petición sigue al handler del mock.
    }),
  )
  return calls
}

function respondWith(body: Record<string, unknown>, status: number) {
  server.use(http.post(CREATE_URL, () => HttpResponse.json(body, { status })))
}

function renderForm(locale: Locale = 'es') {
  const onCreated = vi.fn()
  const user = userEvent.setup()
  render(
    <I18nProvider initialLocale={locale}>
      <ApplicationForm jobOpeningId={MOCK_PUBLISHED_JOB_OPENING_ID} onCreated={onCreated} />
    </I18nProvider>,
  )
  return { onCreated, user }
}

const fields = {
  name: () => screen.getByLabelText(text('applications.fields.candidateName')),
  email: () => screen.getByLabelText(text('applications.fields.candidateEmail')),
  github: () => screen.getByLabelText(text('applications.fields.githubUsername')),
  consent: (locale: Locale = 'es') =>
    screen.queryByRole('checkbox', {
      name: text('ownershipVerification.application.consentLabel', locale),
    }),
  language: () => screen.getByRole('group', { name: text('applications.fields.preferredLanguage') }),
  submit: () => screen.getByRole('button', { name: text('applications.submit') }),
}

async function fillIdentity(user: ReturnType<typeof userEvent.setup>) {
  await user.type(fields.name(), 'Nora Díaz')
  await user.type(fields.email(), 'nora@example.com')
}

async function pickSkill(user: ReturnType<typeof userEvent.setup>, name = 'Python') {
  await user.click(await screen.findByRole('checkbox', { name }))
}

afterEach(() => {
  vi.restoreAllMocks()
})

describe('campos básicos (T-FE-21.01, RF-B-07)', () => {
  it('encuentra por su etiqueta el nombre, el email, la cuenta de GitHub y el idioma', async () => {
    renderForm()

    expect(fields.name()).toHaveAttribute('autocomplete', 'name')
    expect(fields.email()).toHaveAttribute('type', 'email')
    expect(fields.email()).toHaveAttribute('autocomplete', 'email')
    expect(fields.github()).toHaveAttribute('spellcheck', 'false')
    expect(fields.github()).toHaveAttribute('autocapitalize', 'none')
    expect(within(fields.language()).getAllByRole('radio')).toHaveLength(2)
    expect(await screen.findByRole('checkbox', { name: 'Python' })).toBeInTheDocument()
  })

  it.each(['es', 'en'] as const)('con %s el idioma preferido sale marcado con el idioma activo', (locale) => {
    render(
      <I18nProvider initialLocale={locale}>
        <ApplicationForm jobOpeningId={MOCK_PUBLISHED_JOB_OPENING_ID} onCreated={vi.fn()} />
      </I18nProvider>,
    )

    const group = screen.getByRole('group', {
      name: text('applications.fields.preferredLanguage', locale),
    })
    expect(
      within(group).getByRole('radio', { name: text(`applications.languages.${locale}`, locale) }),
    ).toBeChecked()
  })

  it('el idioma preferido se puede cambiar y se envía el elegido', async () => {
    let body: Record<string, unknown> = {}
    server.use(
      http.post(CREATE_URL, async ({ request }) => {
        body = (await request.clone().json()) as Record<string, unknown>
      }),
    )
    const { user, onCreated } = renderForm('es')

    await fillIdentity(user)
    await pickSkill(user)
    await user.click(within(fields.language()).getByRole('radio', { name: text('applications.languages.en') }))
    await user.click(fields.submit())

    await waitFor(() => expect(onCreated).toHaveBeenCalled())
    expect(body.preferred_language).toBe('en')
  })
})

describe('consentimiento condicional (T-FE-21.02, CA-B-07-03)', () => {
  it('no existe sin usuarios, aparece al escribir uno y desaparece al borrarlo', async () => {
    const { user } = renderForm()

    expect(fields.consent()).not.toBeInTheDocument()

    await user.type(fields.github(), 'nora-dev')
    expect(fields.consent()).toBeInTheDocument()
    expect(fields.consent()).not.toBeChecked()

    await user.click(fields.consent() as HTMLElement)
    await user.clear(fields.github())
    expect(fields.consent()).not.toBeInTheDocument()

    await user.type(fields.github(), 'nora')
    // Al volver a aparecer no conserva la marca anterior.
    expect(fields.consent()).not.toBeChecked()
  })

  it('al borrar la cuenta el consentimiento deja de enviarse (false)', async () => {
    let body: Record<string, unknown> = {}
    server.use(
      http.post(CREATE_URL, async ({ request }) => {
        body = (await request.clone().json()) as Record<string, unknown>
      }),
    )
    const { user, onCreated } = renderForm()

    await fillIdentity(user)
    await pickSkill(user)
    await user.type(fields.github(), 'nora-dev')
    await user.click(fields.consent() as HTMLElement)
    await user.clear(fields.github())
    await user.click(fields.submit())

    await waitFor(() => expect(onCreated).toHaveBeenCalled())
    expect(body).toMatchObject({ github_username: null, repo_analysis_consent: false })
  })
})

describe('habilidades declaradas (T-FE-21.03, CA-F1-07-02)', () => {
  const MANY_SKILLS = Array.from({ length: 16 }, (_, index) => ({
    id: `00000000-0000-4000-8000-${String(100 + index).padStart(12, '0')}`,
    slug: `skill-${index + 1}`,
    name: `Skill ${index + 1}`,
    category: 'tool',
  }))

  it('usa el catálogo de GET /v1/skills', async () => {
    renderForm()

    for (const skill of MOCK_SKILLS) {
      expect(await screen.findByRole('checkbox', { name: skill.name })).toBeInTheDocument()
    }
  })

  it('con 15 elegidas no se puede añadir la 16.ª y se anuncia el límite', async () => {
    server.use(http.get(`${API_URL}/v1/skills`, () => HttpResponse.json(MANY_SKILLS)))
    const { user } = renderForm()

    for (const skill of MANY_SKILLS.slice(0, 15)) {
      await user.click(await screen.findByRole('checkbox', { name: skill.name }))
    }

    const sixteenth = screen.getByRole('checkbox', { name: 'Skill 16' })
    expect(sixteenth).toBeDisabled()
    await user.click(sixteenth)
    expect(sixteenth).not.toBeChecked()

    const status = screen.getByText(text('applications.fields.declaredSkillsLimit'))
    expect(status.closest('[aria-live="polite"]')).not.toBeNull()

    // Quitar una vuelve a permitir elegir otra.
    await user.click(screen.getByRole('checkbox', { name: 'Skill 1' }))
    expect(screen.getByRole('checkbox', { name: 'Skill 16' })).toBeEnabled()
  })
})

describe('comprobación previa sin envío (T-FE-21.04, CA-B-07-02, CA-B-07-03)', () => {
  it('sin cuenta ni habilidad muestra application_requires_evidence_source sin petición', async () => {
    const calls = countSubmissions()
    const { user } = renderForm()

    await fillIdentity(user)
    await screen.findByRole('checkbox', { name: 'Python' })
    await user.click(fields.submit())

    expect(screen.getByText(text('applications.validation.requiresEvidenceSource'))).toBeInTheDocument()
    expect(fields.github()).toHaveFocus()
    expect(calls.count).toBe(0)
  })

  it('con usuario y sin consentimiento marca la casilla y no envía', async () => {
    const calls = countSubmissions()
    const { user } = renderForm()

    await fillIdentity(user)
    await user.type(fields.github(), 'nora-dev')
    await user.click(fields.submit())

    const consent = fields.consent() as HTMLElement
    expect(consent).toHaveAttribute('aria-invalid', 'true')
    expect(consent).toHaveAccessibleDescription(
      expect.stringContaining(text('applications.validation.consentRequired')),
    )
    expect(consent).toHaveFocus()
    expect(calls.count).toBe(0)
  })

  it('el foco va al primer campo inválido en orden del formulario', async () => {
    const calls = countSubmissions()
    const { user } = renderForm()

    await user.type(fields.email(), 'no-es-un-email')
    await user.click(fields.submit())

    expect(fields.name()).toHaveFocus()
    expect(fields.name()).toHaveAccessibleDescription(
      expect.stringContaining(text('applications.validation.nameRequired')),
    )
    expect(fields.email()).toHaveAttribute('aria-invalid', 'true')
    expect(calls.count).toBe(0)
  })

  it('el error de un campo desaparece al corregirlo', async () => {
    const { user } = renderForm()

    await user.click(fields.submit())
    expect(fields.name()).toHaveAttribute('aria-invalid', 'true')

    await user.type(fields.name(), 'Nora')
    expect(fields.name()).toHaveAttribute('aria-invalid', 'false')
  })
})

describe('envío y estado de envío (T-FE-21.05, CA-B-07-01)', () => {
  it('hace una sola petición aunque se pulse dos veces y deshabilita el botón mientras envía', async () => {
    const calls = { count: 0 }
    server.use(
      http.post(CREATE_URL, async () => {
        calls.count += 1
        await delay(80)
      }),
    )
    const { user, onCreated } = renderForm()

    await fillIdentity(user)
    await pickSkill(user)
    await user.dblClick(fields.submit())

    const pending = screen.getByRole('button', { name: text('applications.submitting') })
    expect(pending).toBeDisabled()

    await waitFor(() => expect(onCreated).toHaveBeenCalledTimes(1))
    expect(calls.count).toBe(1)
    expect(onCreated).toHaveBeenCalledWith({
      applicationId: expect.any(String),
      trackingToken: expect.any(String),
      jobOpening: { id: MOCK_PUBLISHED_JOB_OPENING_ID, title: 'Data analyst' },
      ownershipChallengeCode: null,
    })
  })
})

describe('errores por campo del 422 (T-FE-21.06, CA-B-07-05, CA-B-07-06, CA-F1-07-02)', () => {
  it('invalid_code_host_accounts muestra account_is_organization junto a GitHub', async () => {
    const { user } = renderForm()

    await fillIdentity(user)
    await user.type(fields.github(), MOCK_CODE_HOST_USERNAMES.organization)
    await user.click(fields.consent() as HTMLElement)
    await user.click(fields.submit())

    await waitFor(() =>
      expect(fields.github()).toHaveAccessibleDescription(
        expect.stringContaining(text('applications.validation.accountIsOrganization')),
      ),
    )
    expect(fields.github()).toHaveAttribute('aria-invalid', 'true')
    expect(fields.github()).toHaveFocus()
  })

  it('T-FE-27.03 el formulario ya no tiene campo de GitLab ni lo envía (spec v0.5)', async () => {
    let body: Record<string, unknown> = {}
    server.use(
      http.post(CREATE_URL, async ({ request }) => {
        body = (await request.clone().json()) as Record<string, unknown>
      }),
    )
    const { user, onCreated } = renderForm()

    expect(screen.queryByLabelText(/gitlab/i)).not.toBeInTheDocument()
    expect(document.querySelector('[name="gitlab_username"]')).toBeNull()

    await fillIdentity(user)
    await pickSkill(user)
    await user.click(fields.submit())

    await waitFor(() => expect(onCreated).toHaveBeenCalled())
    expect(body).not.toHaveProperty('gitlab_username')
  })

  it('user_not_found aparece junto a su campo', async () => {
    const { user } = renderForm()

    await fillIdentity(user)
    await user.type(fields.github(), MOCK_CODE_HOST_USERNAMES.userNotFound)
    await user.click(fields.consent() as HTMLElement)
    await user.click(fields.submit())

    await waitFor(() =>
      expect(fields.github()).toHaveAccessibleDescription(
        expect.stringContaining(text('applications.validation.userNotFound')),
      ),
    )
  })

  it('invalid_declared_skills muestra todos sus motivos y marca las habilidades de unknownSkillIds', async () => {
    const python = MOCK_SKILLS.find((skill) => skill.name === 'Python')
    respondWith(
      {
        code: 'invalid_declared_skills',
        message: INTERNAL,
        fields: {
          declared_skill_ids: ['duplicate_skill', 'unknown_skill'],
          unknown_skill_ids: [python?.id],
        },
      },
      422,
    )
    const { user } = renderForm()

    await fillIdentity(user)
    await pickSkill(user, 'Python')
    await pickSkill(user, 'React')
    await user.click(fields.submit())

    expect(await screen.findByText(text('applications.validation.duplicateSkill'), { exact: false })).toBeInTheDocument()
    expect(screen.getByText(text('applications.validation.unknownSkill'), { exact: false })).toBeInTheDocument()
    expect(screen.getByRole('checkbox', { name: 'Python' })).toHaveAttribute('aria-invalid', 'true')
    expect(screen.getByRole('checkbox', { name: 'React' })).not.toHaveAttribute('aria-invalid', 'true')
  })

  it('un validation_error del servidor se pinta junto al campo', async () => {
    respondWith(
      {
        code: 'validation_error',
        message: INTERNAL,
        fields: { github_username: ['string_pattern_mismatch'] },
      },
      422,
    )
    const { user } = renderForm()

    await fillIdentity(user)
    await user.type(fields.github(), 'nora-dev')
    await user.click(fields.consent() as HTMLElement)
    await user.click(fields.submit())

    await waitFor(() =>
      expect(fields.github()).toHaveAccessibleDescription(
        expect.stringContaining(text('applications.validation.usernameInvalid')),
      ),
    )
  })

  it.each([
    ['invalid_code_host_accounts', { github_username: ['user_not_found'] }],
    ['invalid_declared_skills', { declared_skill_ids: ['unknown_skill'] }],
    ['validation_error', { candidate_name: ['string_too_long'] }],
  ])('el message del servidor no aparece nunca (%s)', async (code, fieldsBody) => {
    respondWith({ code, message: INTERNAL, fields: fieldsBody }, 422)
    const { user } = renderForm()

    await fillIdentity(user)
    await pickSkill(user)
    await user.click(fields.submit())

    await waitFor(() => expect(screen.getByRole('alert')).toBeInTheDocument())
    expect(document.body).not.toHaveTextContent(INTERNAL)
  })
})

describe('errores generales y conservar lo escrito (T-FE-21.07, CA-B-07-07, CA-B-07-09, CA-B-07-14)', () => {
  async function fillEverything(user: ReturnType<typeof userEvent.setup>) {
    await fillIdentity(user)
    await user.type(fields.github(), 'nora-dev')
    await user.click(fields.consent() as HTMLElement)
    await pickSkill(user, 'Python')
    await user.click(within(fields.language()).getByRole('radio', { name: text('applications.languages.en') }))
  }

  function expectEverythingKept() {
    expect(fields.name()).toHaveValue('Nora Díaz')
    expect(fields.email()).toHaveValue('nora@example.com')
    expect(fields.github()).toHaveValue('nora-dev')
    expect(fields.consent()).toBeChecked()
    expect(screen.getByRole('checkbox', { name: 'Python' })).toBeChecked()
    expect(
      within(fields.language()).getByRole('radio', { name: text('applications.languages.en') }),
    ).toBeChecked()
  }

  it('CA-B-07-08 503 code_host_unavailable (también si GitHub no responde a tiempo) muestra el mensaje y conserva los siete valores', async () => {
    respondWith(
      { code: 'code_host_unavailable', message: INTERNAL, fields: { github_username: ['unavailable'] } },
      503,
    )
    const { user, onCreated } = renderForm()

    await fillEverything(user)
    await user.click(fields.submit())

    expect(await screen.findByRole('alert')).toHaveTextContent(
      text('applications.errors.codeHostUnavailable'),
    )
    expectEverythingKept()
    expect(fields.submit()).toBeEnabled()
    expect(onCreated).not.toHaveBeenCalled()
    expect(document.body).not.toHaveTextContent(INTERNAL)
  })

  it('un error de red muestra el mensaje y conserva los siete valores', async () => {
    server.use(http.post(CREATE_URL, () => HttpResponse.error()))
    const { user } = renderForm()

    await fillEverything(user)
    await user.click(fields.submit())

    expect(await screen.findByRole('alert')).toHaveTextContent(text('errors.network'))
    expectEverythingKept()
  })

  it.each([
    ['application_already_exists', 409, 'applications.errors.alreadyExists'],
    ['job_opening_not_accepting_applications', 409, 'applications.errors.notAcceptingApplications'],
    ['job_opening_not_found', 404, 'errors.jobPostingNotFound'],
  ] as const)('%s muestra su texto', async (code, status, key) => {
    respondWith({ code, message: INTERNAL }, status)
    const { user } = renderForm()

    await fillIdentity(user)
    await pickSkill(user)
    await user.click(fields.submit())

    expect(await screen.findByRole('alert')).toHaveTextContent(text(key))
    expect(document.body).not.toHaveTextContent(INTERNAL)
  })

  it('application_already_exists explica que el enlace no se recupera', async () => {
    const { user } = renderForm()

    await fillIdentity(user)
    // laura@example.com ya está postulada a esta vacante en el mock.
    await user.clear(fields.email())
    await user.type(fields.email(), 'laura@example.com')
    await pickSkill(user)
    await user.click(fields.submit())

    expect(await screen.findByRole('alert')).toHaveTextContent(text('applications.errors.alreadyExists'))
  })
})

describe('avisos del análisis y consentimiento (T-FE-32, CA-F1-06-12, RF-B-07)', () => {
  it('muestra los dos avisos, la casilla dice que la cuenta es del candidato y no envía peticiones', async () => {
    const calls = countSubmissions()
    const { user } = renderForm()

    expect(
      screen.getByText(text('ownershipVerification.application.pinnedReposNotice')),
    ).toBeInTheDocument()
    expect(
      screen.getByText(text('ownershipVerification.application.personalReposNotice')),
    ).toBeInTheDocument()

    await user.type(fields.github(), 'nora-dev')
    expect(fields.consent()).toHaveAccessibleName(
      text('ownershipVerification.application.consentLabel'),
    )
    expect(calls.count).toBe(0)
  })

  it('los avisos y la casilla están traducidos en inglés', async () => {
    const { user } = renderForm('en')

    expect(
      screen.getByText(text('ownershipVerification.application.pinnedReposNotice', 'en')),
    ).toBeInTheDocument()
    expect(
      screen.getByText(text('ownershipVerification.application.personalReposNotice', 'en')),
    ).toBeInTheDocument()

    // spec 003 v0.4: GitLab salió del MVP, no hay campo de usuario de GitLab.
    expect(screen.queryByLabelText(/gitlab/i)).not.toBeInTheDocument()
    await user.type(
      screen.getByLabelText(text('applications.fields.githubUsername', 'en')),
      'nora-dev',
    )
    expect(fields.consent('en')).toHaveAccessibleName(
      text('ownershipVerification.application.consentLabel', 'en'),
    )
  })
})
