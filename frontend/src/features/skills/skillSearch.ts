import type { Skill } from './skillApi'

/** Minúsculas y sin acentos, sin recortar: «Nó» → «no». */
export function fold(value: string): string {
  return value.normalize('NFD').replace(/\p{Diacritic}/gu, '').toLowerCase()
}

/** Minúsculas, sin acentos y sin espacios en los extremos: «Nóde » → «node». */
function normalize(value: string): string {
  return fold(value).trim()
}

/**
 * ¿La habilidad coincide con la búsqueda? Compara por nombre y por slug, sin
 * distinguir mayúsculas ni acentos (T-FE-17.09). Una búsqueda vacía coincide.
 */
export function matchesSkillQuery(skill: Pick<Skill, 'name' | 'slug'>, query: string): boolean {
  const needle = normalize(query)
  if (!needle) return true
  return normalize(skill.name).includes(needle) || normalize(skill.slug).includes(needle)
}
