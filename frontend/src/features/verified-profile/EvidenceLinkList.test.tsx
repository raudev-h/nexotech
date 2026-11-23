import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { SkillEvidence } from '../../lib/api/wire'
import { I18nProvider } from '../i18n/I18nProvider'
import { translate, type Locale } from '../i18n/i18n'
import { EvidenceLinkList } from './EvidenceLinkList'

function evidenceItem(index: number): SkillEvidence {
  const repositoryFullName = `laura-dev/repo-${index}`
  const repositoryUrl = `https://github.com/${repositoryFullName}`
  const filePath = `file-${index}.toml`
  return {
    provider: 'github',
    repositoryFullName,
    repositoryUrl,
    filePath,
    evidenceUrl: `${repositoryUrl}/blob/main/${filePath}`,
  }
}

const SIX_EVIDENCE: SkillEvidence[] = [1, 2, 3, 4, 5, 6].map(evidenceItem)

describe('EvidenceLinkList (T-FE-40, CA-F1-04-01, CA-F1-04-10)', () => {
  it('con 6 pruebas muestra como máximo 5, las primeras', () => {
    render(
      <I18nProvider initialLocale="es">
        <EvidenceLinkList evidence={SIX_EVIDENCE} />
      </I18nProvider>,
    )

    const links = screen.getAllByRole('link')
    expect(links).toHaveLength(5)
    for (const item of SIX_EVIDENCE.slice(0, 5)) {
      expect(screen.getByRole('link', { name: new RegExp(item.repositoryFullName) })).toHaveAttribute(
        'href',
        item.evidenceUrl,
      )
    }
    expect(screen.queryByText(/repo-6/)).not.toBeInTheDocument()
  })

  it('cada enlace se abre en pestaña nueva con rel noopener noreferrer', () => {
    render(
      <I18nProvider initialLocale="es">
        <EvidenceLinkList evidence={SIX_EVIDENCE} />
      </I18nProvider>,
    )

    for (const link of screen.getAllByRole('link')) {
      expect(link).toHaveAttribute('target', '_blank')
      expect(link).toHaveAttribute('rel', 'noopener noreferrer')
    }
  })

  it('sin pruebas dice sin evidencia en los dos idiomas y nunca no sabe', () => {
    for (const locale of ['es', 'en'] as Locale[]) {
      const { unmount } = render(
        <I18nProvider initialLocale={locale}>
          <EvidenceLinkList evidence={[]} />
        </I18nProvider>,
      )

      expect(screen.getByText(translate(locale, 'verifiedProfile.noEvidence'))).toBeInTheDocument()
      expect(screen.queryByText(/no sabe/i)).not.toBeInTheDocument()
      expect(screen.queryAllByRole('link')).toHaveLength(0)
      unmount()
    }
  })

  it('una prueba de lenguaje sin ruta muestra solo el nombre del repo', () => {
    const languageEvidence: SkillEvidence = {
      provider: 'github',
      repositoryFullName: 'laura-dev/api',
      repositoryUrl: 'https://github.com/laura-dev/api',
      filePath: '',
      evidenceUrl: 'https://github.com/laura-dev/api',
    }
    render(
      <I18nProvider initialLocale="es">
        <EvidenceLinkList evidence={[languageEvidence]} />
      </I18nProvider>,
    )

    expect(
      screen.getByRole('link', { name: 'laura-dev/api' }),
    ).toHaveAttribute('href', languageEvidence.evidenceUrl)
  })
})
