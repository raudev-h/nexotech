import { fold } from '../skills/skillSearch'

export interface TitlePart {
  text: string
  accent: boolean
}

const WORD_CHAR = /[\p{L}\p{N}]/u

/**
 * Normaliza el título carácter a carácter y guarda, para cada carácter
 * normalizado, el índice del original: así la coincidencia se busca sin
 * acentos ni mayúsculas, pero se corta el texto original.
 */
function foldWithOffsets(value: string) {
  let folded = ''
  const offsets: number[] = []
  let index = 0
  for (const char of value) {
    for (const piece of fold(char)) {
      folded += piece
      offsets.push(index)
    }
    index += char.length
  }
  offsets.push(value.length)
  return { folded, offsets }
}

function isBoundary(text: string, index: number) {
  return index < 0 || index >= text.length || !WORD_CHAR.test(text[index])
}

/**
 * Divide el título para resaltar en acento la primera habilidad obligatoria
 * (en el orden de la lista) que aparezca como palabra completa (T-FE-17b.02).
 */
export function highlightSkill(title: string, skills: readonly { name: string }[]): TitlePart[] {
  const { folded, offsets } = foldWithOffsets(title)

  for (const skill of skills) {
    const needle = fold(skill.name).trim()
    if (!needle) continue
    let from = folded.indexOf(needle)
    while (from !== -1) {
      const to = from + needle.length
      if (isBoundary(folded, from - 1) && isBoundary(folded, to)) {
        const start = offsets[from]
        const end = offsets[to]
        return [
          { text: title.slice(0, start), accent: false },
          { text: title.slice(start, end), accent: true },
          { text: title.slice(end), accent: false },
        ].filter((part) => part.text.length > 0)
      }
      from = folded.indexOf(needle, from + 1)
    }
  }

  return [{ text: title, accent: false }]
}
