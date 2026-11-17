import type { TranslationKey } from '../i18n/i18n'
import type { SkillCategory } from './skillApi'

export function skillCategoryKey(category: SkillCategory): TranslationKey {
  return `skills.category.${category}`
}
