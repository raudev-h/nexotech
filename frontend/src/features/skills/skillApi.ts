import { request } from '../../lib/api/client'
import type { components } from '../../lib/api/types.gen'

export type Skill = components['schemas']['Skill']
export type SkillCategory = components['schemas']['SkillCategory']

export function getSkillsRequest(): Promise<Skill[]> {
  return request<Skill[]>('/skills')
}
