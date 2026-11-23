import type { SkillCategory } from '../skills/skillApi'

export interface DetectedSkillSummary {
  slug: string
  name: string
  category: SkillCategory
}

export interface SkillCategoryGroup {
  category: SkillCategory
  skills: DetectedSkillSummary[]
}

export function groupDetectedSkills(
  skills: readonly DetectedSkillSummary[],
): SkillCategoryGroup[] {
  const groups = new Map<SkillCategory, SkillCategoryGroup>()

  for (const skill of skills) {
    let group = groups.get(skill.category)

    if (!group) {
      group = { category: skill.category, skills: [] }
      groups.set(skill.category, group)
    }

    group.skills.push({ ...skill })
  }

  return [...groups.values()]
}
