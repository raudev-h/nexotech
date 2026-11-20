export function addSkillWithoutDuplicates(
  selectedSkillIds: string[],
  skillId: string,
): string[] {
  return [...new Set([...selectedSkillIds, skillId])]
}

export function removeSkill(selectedSkillIds: string[], skillId: string): string[] {
  return selectedSkillIds.filter((id) => id !== skillId)
}
