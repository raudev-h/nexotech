import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { ApiComponents as components } from '../../lib/api/pendingContract'
import {
  fromWireVerifiedProfileCandidate,
  fromWireVerifiedProfileRecruiter,
  type SkillEvidence,
  type VerifiedProfileCandidate,
  type VerifiedProfileRecruiter,
} from '../../lib/api/wire'
import { formatDate } from '../i18n/format'
import { I18nProvider } from '../i18n/I18nProvider'
import { translate, type Locale } from '../i18n/i18n'
import { analysisErrorKey, analysisStatusKey, type AnalysisError, type AnalysisStatus } from './analysisLabels'
import { VerifiedProfileView } from './VerifiedProfileView'

type AppSchemas = components['schemas']

const OWNERSHIP_VERIFIED_AT = '2026-11-22T10:00:00Z'
const LAST_ACTIVITY_AT = '2026-10-02T12:00:00Z'

/** Cuerpo completo del panel (spec §11.1), tal como lo devolvería la API. */
const PANEL_PROFILE: AppSchemas['VerifiedProfileRecruiter'] = {
  account: {
    username: 'laura-dev',
    ownership_status: 'verified',
    ownership_verified_at: OWNERSHIP_VERIFIED_AT,
  },
  detected_skills: [
    {
      skill: { slug: 'python', name: 'Python', category: 'language' },
      evidence_level: 'strong',
      verified_evidence_level: 'weak',
      repository_count: 3,
      last_activity_at: LAST_ACTIVITY_AT,
      evidence: [
        {
          repository_full_name: 'laura-dev/api',
          repository_url: 'https://github.com/laura-dev/api',
          file_path: 'pyproject.toml',
          evidence_url: 'https://github.com/laura-dev/api/blob/main/pyproject.toml',
        },
        {
          repository_full_name: 'laura-dev/worker',
          repository_url: 'https://github.com/laura-dev/worker',
          file_path: 'requirements.txt',
          evidence_url: 'https://github.com/laura-dev/worker/blob/main/requirements.txt',
        },
      ],
    },
    {
      skill: { slug: 'fastapi', name: 'FastAPI', category: 'framework' },
      evidence_level: 'strong',
      verified_evidence_level: 'strong',
      repository_count: 2,
      last_activity_at: LAST_ACTIVITY_AT,
      evidence: [
        {
          repository_full_name: 'laura-dev/api',
          repository_url: 'https://github.com/laura-dev/api',
          file_path: 'app/main.py',
          evidence_url: 'https://github.com/laura-dev/api/blob/main/app/main.py',
        },
      ],
    },
    {
      skill: { slug: 'postgresql', name: 'PostgreSQL', category: 'database' },
      evidence_level: 'weak',
      verified_evidence_level: 'weak',
      repository_count: 1,
      last_activity_at: null,
      evidence: [],
    },
  ],
  declared_only_skills: [{ slug: 'docker', name: 'Docker', category: 'tool' }],
}

function renderCandidate(
  locale: Locale = 'es',
  status: AnalysisStatus = 'completed',
  error: AnalysisError | null = null,
) {
  return render(
    <I18nProvider initialLocale={locale}>
      <VerifiedProfileView
        variant="candidate"
        analysisStatus={status}
        analysisError={error}
        profile={fromWireVerifiedProfileCandidate(PANEL_PROFILE)}
      />
    </I18nProvider>,
  )
}

function renderRecruiter(locale: Locale = 'es', profile = fromWireVerifiedProfileRecruiter(PANEL_PROFILE)) {
  return render(
    <I18nProvider initialLocale={locale}>
      <VerifiedProfileView variant="recruiter" analysisStatus="completed" profile={profile} />
    </I18nProvider>,
  )
}

function sectionOf(heading: string): HTMLElement {
  const section = screen.getByRole('heading', { name: heading }).closest('section')
  if (!section) throw new Error(`Sin sección para ${heading}`)
  return section
}

function cardOf(skillName: string): HTMLElement {
  const card = screen.getByText(skillName).closest('li')
  if (!card) throw new Error(`Sin tarjeta para ${skillName}`)
  return card
}

describe('VerifiedProfileView · candidato (T-FE-39)', () => {
  it('con datos del panel no pinta usuarios, repos, enlaces ni fechas de verificación (CA-F1-04-04)', () => {
    for (const locale of ['es', 'en'] as Locale[]) {
      const { container, unmount } = renderCandidate(locale)
      const text = container.textContent ?? ''

      expect(screen.getByText('Python')).toBeInTheDocument()
      expect(text).not.toContain('laura-dev')
      expect(text).not.toContain('github.com')
      expect(text).not.toContain('gitlab.com')
      expect(text).not.toContain(OWNERSHIP_VERIFIED_AT)
      expect(text).not.toContain(formatDate(locale, OWNERSHIP_VERIFIED_AT))
      expect(screen.queryAllByRole('link')).toHaveLength(0)
      unmount()
    }
  })

  it('las declaradas sin detectar van en su bloque, aparte de las detectadas (CA-F1-07-03, CA-F1-07-04)', () => {
    renderCandidate()

    const declared = within(sectionOf(translate('es', 'verifiedProfile.declaredOnlyTitle')))
    expect(declared.getByText('Docker')).toBeInTheDocument()
    expect(declared.getByText(translate('es', 'verifiedProfile.declaredOnlyLabel'))).toBeInTheDocument()
    expect(declared.queryByText('Python')).not.toBeInTheDocument()

    const detected = within(sectionOf(translate('es', 'verifiedProfile.detectedSkillsTitle')))
    expect(detected.getByText('Python')).toBeInTheDocument()
    expect(detected.queryByText('Docker')).not.toBeInTheDocument()
  })

  it('agrupa las detectadas por categoría en el orden de la API (CA-F1-04-01)', () => {
    renderCandidate()

    const categories = screen.getAllByRole('heading', { level: 4 }).map((heading) => heading.textContent)
    expect(categories).toEqual([
      translate('es', 'skills.category.language'),
      translate('es', 'skills.category.framework'),
      translate('es', 'skills.category.database'),
    ])
  })

  it('sin cuenta pinta las declaradas y el estado, no un estado vacío (CA-F1-04-05)', () => {
    const empty: VerifiedProfileCandidate = {
      account: null,
      detectedSkills: [],
      declaredOnlySkills: [{ slug: 'docker', name: 'Docker', category: 'tool' }],
    }
    render(
      <I18nProvider initialLocale="es">
        <VerifiedProfileView variant="candidate" analysisStatus="not_applicable" profile={empty} />
      </I18nProvider>,
    )

    expect(screen.getByText(translate('es', 'analysis.status.not_applicable'))).toBeInTheDocument()
    expect(screen.getByText('Docker')).toBeInTheDocument()
    expect(
      screen.queryByRole('heading', { name: translate('es', 'verifiedProfile.accountsTitle') }),
    ).not.toBeInTheDocument()
    expect(
      screen.queryByRole('heading', { name: translate('es', 'verifiedProfile.detectedSkillsTitle') }),
    ).not.toBeInTheDocument()
  })

  it.each(['pending', 'running'] as const)(
    'con %s muestra el estado en lugar de un perfil vacío (T-FE-41, CA-F1-04-02)',
    (status) => {
      renderCandidate('es', status)

      expect(screen.getByText(translate('es', analysisStatusKey(status)))).toBeInTheDocument()
      expect(screen.queryByText('Python')).not.toBeInTheDocument()
      expect(screen.queryByText('Docker')).not.toBeInTheDocument()
      expect(
        screen.queryByRole('heading', { name: translate('es', 'verifiedProfile.detectedSkillsTitle') }),
      ).not.toBeInTheDocument()
    },
  )

  it('con failed muestra el motivo y no el perfil (T-FE-41, CA-F1-04-02)', () => {
    renderCandidate('es', 'failed', 'rate_limited')

    expect(screen.getByText(translate('es', analysisErrorKey('rate_limited')))).toBeInTheDocument()
    expect(screen.queryByText('Python')).not.toBeInTheDocument()
    expect(screen.queryByText('Docker')).not.toBeInTheDocument()
  })
})

describe('VerifiedProfileView · reclutador (T-FE-40)', () => {
  it('muestra la cuenta de GitHub con su usuario, estado y fecha de verificación (CA-F1-06-09)', () => {
    renderRecruiter()

    expect(screen.getByText('GitHub')).toBeInTheDocument()
    expect(screen.getByText('laura-dev')).toBeInTheDocument()
    expect(screen.getByText(translate('es', 'ownershipVerification.status.verified'))).toBeInTheDocument()
    expect(screen.queryByText(translate('es', 'ownershipVerification.status.notVerified'))).not.toBeInTheDocument()
    expect(screen.getByText(formatDate('es', OWNERSHIP_VERIFIED_AT))).toBeInTheDocument()
    expect(screen.queryByText(/gitlab/i)).not.toBeInTheDocument()
  })

  it('con la cuenta sin verificar muestra su estado y ninguna fecha de verificación (CA-F1-06-09)', () => {
    const base = fromWireVerifiedProfileRecruiter(PANEL_PROFILE)
    renderRecruiter('es', {
      ...base,
      account: { username: 'laura-dev', ownershipStatus: 'not_verified', ownershipVerifiedAt: null },
    })

    expect(screen.getByText('laura-dev')).toBeInTheDocument()
    expect(screen.getByText(translate('es', 'ownershipVerification.status.notVerified'))).toBeInTheDocument()
    expect(screen.queryByText(formatDate('es', OWNERSHIP_VERIFIED_AT))).not.toBeInTheDocument()
  })

  it('muestra los dos niveles y marca la dependencia solo si difieren (CA-F1-04-08)', () => {
    for (const locale of ['es', 'en'] as Locale[]) {
      const { unmount } = renderRecruiter(locale)

      const python = within(cardOf('Python'))
      expect(python.getByText(translate(locale, 'verifiedProfile.evidenceLevelLabel'))).toBeInTheDocument()
      expect(python.getByText(translate(locale, 'verifiedProfile.verifiedEvidenceLevelLabel'))).toBeInTheDocument()
      expect(python.getByText(translate(locale, 'verifiedProfile.evidenceLevel.strong'))).toBeInTheDocument()
      expect(python.getByText(translate(locale, 'verifiedProfile.evidenceLevel.weak'))).toBeInTheDocument()
      expect(python.getByText(translate(locale, 'verifiedProfile.dependsOnUnverified'))).toBeInTheDocument()

      const fastapi = within(cardOf('FastAPI'))
      expect(fastapi.queryByText(translate(locale, 'verifiedProfile.dependsOnUnverified'))).not.toBeInTheDocument()
      expect(screen.getAllByText(translate(locale, 'verifiedProfile.dependsOnUnverified'))).toHaveLength(1)
      unmount()
    }
  })

  it('con la cuenta sin verificar el nivel verificado llega null y se pinta sin evidencia (CA-F1-03-04)', () => {
    const profile = fromWireVerifiedProfileRecruiter({
      ...PANEL_PROFILE,
      account: { username: 'laura-dev', ownership_status: 'not_verified', ownership_verified_at: null },
      detected_skills: PANEL_PROFILE.detected_skills.map((skill) => ({
        ...skill,
        verified_evidence_level: null,
      })),
    })
    renderRecruiter('es', profile)

    const python = within(cardOf('Python'))
    expect(python.getByText(translate('es', 'verifiedProfile.evidenceLevel.strong'))).toBeInTheDocument()
    expect(python.getByText(translate('es', 'verifiedProfile.noEvidence'))).toBeInTheDocument()
    expect(python.getByText(translate('es', 'verifiedProfile.dependsOnUnverified'))).toBeInTheDocument()
    expect(screen.getAllByText(translate('es', 'verifiedProfile.dependsOnUnverified'))).toHaveLength(3)
  })

  it('una prueba de lenguaje llega sin file_path y se pinta solo con el repo', () => {
    const profile = fromWireVerifiedProfileRecruiter({
      ...PANEL_PROFILE,
      detected_skills: [
        {
          ...PANEL_PROFILE.detected_skills[0],
          evidence: [
            {
              repository_full_name: 'laura-dev/api',
              repository_url: 'https://github.com/laura-dev/api',
              file_path: null,
              evidence_url: 'https://github.com/laura-dev/api',
            },
          ],
        },
      ],
    })
    renderRecruiter('es', profile)

    expect(within(cardOf('Python')).getByRole('link', { name: /laura-dev\/api/ })).toHaveTextContent(
      /^laura-dev\/api$/,
    )
  })

  it('muestra el número de repos y la última actividad con el idioma activo (CA-F1-04-01)', () => {
    renderRecruiter()

    const python = within(cardOf('Python'))
    expect(python.getByText(translate('es', 'verifiedProfile.repositoryCountLabel'))).toBeInTheDocument()
    expect(python.getByText('3')).toBeInTheDocument()
    expect(python.getByText(translate('es', 'verifiedProfile.lastActivityLabel'))).toBeInTheDocument()
    expect(python.getByText(formatDate('es', LAST_ACTIVITY_AT))).toBeInTheDocument()

    const postgresql = within(cardOf('PostgreSQL'))
    expect(postgresql.queryByText(translate('es', 'verifiedProfile.lastActivityLabel'))).not.toBeInTheDocument()
  })

  it('las pruebas enlazan al archivo y se abren en pestaña nueva (CA-F1-04-01, CA-F1-04-10)', () => {
    renderRecruiter()

    const links = screen.getAllByRole('link')
    expect(links.length).toBeGreaterThan(0)
    for (const link of links) {
      expect(link).toHaveAttribute('target', '_blank')
      expect(link).toHaveAttribute('rel', 'noopener noreferrer')
    }
    expect(
      screen.getByRole('link', { name: 'laura-dev/api · pyproject.toml' }),
    ).toHaveAttribute('href', 'https://github.com/laura-dev/api/blob/main/pyproject.toml')
  })

  it('una habilidad sin pruebas dice sin evidencia, nunca no sabe', () => {
    renderRecruiter()

    const postgresql = within(cardOf('PostgreSQL'))
    expect(postgresql.getByText(translate('es', 'verifiedProfile.noEvidence'))).toBeInTheDocument()
    expect(screen.queryByText(/no sabe/i)).not.toBeInTheDocument()
  })

  it('con 6 pruebas de una habilidad muestra como máximo 5 (CA-F1-04-01)', () => {
    const base = fromWireVerifiedProfileRecruiter(PANEL_PROFILE)
    const sixEvidence: SkillEvidence[] = [1, 2, 3, 4, 5, 6].map((index) => ({
      repositoryFullName: `laura-dev/repo-${index}`,
      repositoryUrl: `https://github.com/laura-dev/repo-${index}`,
      filePath: `file-${index}.toml`,
      evidenceUrl: `https://github.com/laura-dev/repo-${index}/blob/main/file-${index}.toml`,
    }))
    const withSix: VerifiedProfileRecruiter = {
      account: null,
      detectedSkills: [{ ...base.detectedSkills[0], evidence: sixEvidence }],
      declaredOnlySkills: [],
    }
    renderRecruiter('es', withSix)

    expect(screen.getAllByRole('link')).toHaveLength(5)
    expect(screen.queryByText(/repo-6/)).not.toBeInTheDocument()
  })
})
