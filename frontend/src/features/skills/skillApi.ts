import { request } from '../../lib/api/client'
import type { Skill, SkillCategory } from '../../lib/api/wire'

export type { Skill, SkillCategory }

export function getSkillsRequest(): Promise<Skill[]> {
  return request<Skill[]>('/v1/skills')
}
