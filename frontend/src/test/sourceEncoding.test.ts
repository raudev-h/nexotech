import { describe, expect, it } from 'vitest'

// Todo el código y los textos se guardan en UTF-8 válido (T-FE-14.06).
const sources = import.meta.glob<string>(['/src/**/*.{ts,tsx,json,css}'], {
  query: '?raw',
  import: 'default',
  eager: true,
})

describe('codificación de los fuentes (T-FE-14.06)', () => {
  it('ningún archivo contiene el carácter de sustitución U+FFFD', () => {
    const broken = Object.entries(sources)
      .filter(([, content]) => content.includes('�'))
      .map(([path]) => path)

    expect(Object.keys(sources).length).toBeGreaterThan(50)
    expect(broken).toEqual([])
  })
})
