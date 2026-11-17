import { describe, expect, it } from 'vitest'
import { translate } from '../i18n/i18n'
import { skillCategoryKey } from './skillCategoryLabels'

describe('etiquetas de categoría (CA-02-03)', () => {
  it.each([
    ['language', 'Lenguaje', 'Language'],
    ['framework', 'Framework', 'Framework'],
    ['database', 'Base de datos', 'Database'],
    ['tool', 'Herramienta', 'Tool'],
    ['cloud', 'Nube', 'Cloud'],
  ] as const)('traduce la categoría %s', (category, spanish, english) => {
    const key = skillCategoryKey(category)

    expect(translate('es', key)).toBe(spanish)
    expect(translate('en', key)).toBe(english)
  })
})
