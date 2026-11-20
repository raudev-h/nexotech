import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { describe, expect, it, vi } from 'vitest'
import { API_URL } from '../../lib/api'
import { server } from '../../test/msw/server'
import { I18nProvider } from '../i18n/I18nProvider'
import { translate, type TranslationKey } from '../i18n/i18n'
import { RequirementsEditor } from '../job-postings/RequirementsEditor'
import type { Skill, SkillCategory } from './skillApi'
import { SkillPicker } from './SkillPicker'
import { matchesSkillQuery } from './skillSearch'

const label = (key: TranslationKey) => translate('es', key)

/** Catálogo como el real: 33 habilidades en las cinco categorías. */
const NAMES: [string, string, SkillCategory][] = [
  ['Python', 'python', 'language'], ['JavaScript', 'javascript', 'language'],
  ['TypeScript', 'typescript', 'language'], ['Go', 'go', 'language'], ['Java', 'java', 'language'],
  ['Rust', 'rust', 'language'], ['C#', 'csharp', 'language'], ['PHP', 'php', 'language'],
  ['FastAPI', 'fastapi', 'framework'], ['Django', 'django', 'framework'],
  ['React', 'react', 'framework'], ['Vue.js', 'vuejs', 'framework'],
  ['Node.js', 'nodejs', 'framework'], ['Spring', 'spring', 'framework'],
  ['SQLAlchemy', 'sqlalchemy', 'framework'], ['Next.js', 'nextjs', 'framework'],
  ['PostgreSQL', 'postgresql', 'database'], ['MySQL', 'mysql', 'database'],
  ['MongoDB', 'mongodb', 'database'], ['Redis', 'redis', 'database'],
  ['SQLite', 'sqlite', 'database'], ['Docker', 'docker', 'tool'], ['Git', 'git', 'tool'],
  ['GitLab CI', 'gitlab-ci', 'tool'], ['GitHub Actions', 'github-actions', 'tool'],
  ['Kubernetes', 'kubernetes', 'tool'], ['Linux', 'linux', 'tool'], ['Terraform', 'terraform', 'tool'],
  ['AWS', 'aws', 'cloud'], ['Azure', 'azure', 'cloud'], ['Google Cloud', 'gcp', 'cloud'],
  ['Heroku', 'heroku', 'cloud'], ['Cloudflare', 'cloudflare', 'cloud'],
]
const CATALOG: Skill[] = NAMES.map(([name, slug, category], index) => ({
  id: `00000000-0000-4000-8000-${String(index + 1).padStart(12, '0')}`,
  name,
  slug,
  category,
}))
const id = (name: string) => CATALOG.find((skill) => skill.name === name)!.id

function serveCatalog() {
  server.use(http.get(`${API_URL}/v1/skills`, () => HttpResponse.json(CATALOG)))
}

function renderPicker(selected: string[] = []) {
  serveCatalog()
  const onSelectionChange = vi.fn()
  render(
    <I18nProvider initialLocale="es">
      <SkillPicker selectedSkillIds={selected} onSelectionChange={onSelectionChange} />
    </I18nProvider>,
  )
  return { onSelectionChange }
}

function search() {
  return screen.getByRole('searchbox', { name: label('skills.searchLabel') })
}

function visibleSkills() {
  return screen
    .getAllByRole<HTMLInputElement>('checkbox')
    .map((box) => box.labels?.[0]?.textContent?.trim() ?? '')
}

describe('búsqueda de habilidades (T-FE-17.09)', () => {
  it('el catálogo de prueba tiene 33 habilidades', () => {
    expect(CATALOG).toHaveLength(33)
  })

  it('normaliza mayúsculas y acentos y busca por nombre o slug', () => {
    const node = CATALOG.find((skill) => skill.slug === 'nodejs')!
    expect(matchesSkillQuery(node, 'NODE')).toBe(true)
    expect(matchesSkillQuery(node, 'nodejs')).toBe(true)
    expect(matchesSkillQuery(node, '  nóde ')).toBe(true)
    expect(matchesSkillQuery(node, 'react')).toBe(false)
    expect(matchesSkillQuery(node, '')).toBe(true)
  })

  it('filtra al escribir y mantiene la agrupación por categoría', async () => {
    renderPicker()
    const user = userEvent.setup()
    await screen.findByRole('checkbox', { name: 'Python' })
    expect(screen.getAllByRole('checkbox')).toHaveLength(33)

    await user.type(search(), 'git')

    expect(visibleSkills().sort()).toEqual(['Git', 'GitHub Actions', 'GitLab CI'])
    const tools = screen.getByRole('group', { name: label('skills.category.tool') })
    expect(within(tools).getAllByRole('checkbox')).toHaveLength(3)
    expect(screen.queryByRole('group', { name: label('skills.category.language') })).toBeNull()
  })

  it('las habilidades seleccionadas siguen visibles aunque no coincidan', async () => {
    renderPicker([id('Python')])
    const user = userEvent.setup()
    await screen.findByRole('checkbox', { name: 'Python' })

    await user.type(search(), 'docker')

    expect(screen.getByRole('checkbox', { name: 'Python' })).toBeChecked()
    expect(screen.getByRole('checkbox', { name: 'Docker' })).toBeInTheDocument()
    expect(screen.queryByRole('checkbox', { name: 'Redis' })).toBeNull()
  })

  it('sin coincidencias lo dice', async () => {
    renderPicker()
    const user = userEvent.setup()
    await screen.findByRole('checkbox', { name: 'Python' })

    await user.type(search(), 'cobol')

    expect(screen.getByText(label('skills.searchEmpty'))).toBeInTheDocument()
    expect(screen.queryAllByRole('checkbox')).toHaveLength(0)
  })

  it('se usa solo con teclado: escribir, Tab hasta la casilla y Espacio', async () => {
    const { onSelectionChange } = renderPicker()
    const user = userEvent.setup()
    await screen.findByRole('checkbox', { name: 'Python' })

    search().focus()
    await user.keyboard('postgre')
    await user.tab()
    expect(screen.getByRole('checkbox', { name: 'PostgreSQL' })).toHaveFocus()
    await user.keyboard(' ')

    expect(onSelectionChange).toHaveBeenCalledWith([id('PostgreSQL')])
  })

  it('en el editor, los requisitos elegidos aparecen antes que el buscador', async () => {
    serveCatalog()
    render(
      <I18nProvider initialLocale="es">
        <RequirementsEditor
          requirements={[{ skillId: id('Python'), kind: 'required' }]}
          onChange={vi.fn()}
        />
      </I18nProvider>,
    )
    await screen.findByRole('checkbox', { name: 'Python' })

    const kindSelect = screen.getByRole('combobox', {
      name: `Python ${label('jobPosting.form.kind')}`,
    })
    expect(
      kindSelect.compareDocumentPosition(search()) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy()
  })
})
