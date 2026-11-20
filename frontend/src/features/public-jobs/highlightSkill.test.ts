import { describe, expect, it } from 'vitest'
import { highlightSkill } from './highlightSkill'

const skills = (...names: string[]) => names.map((name) => ({ name }))

describe('highlightSkill (T-FE-17b.02)', () => {
  it('resalta la habilidad obligatoria que aparece en el título', () => {
    expect(highlightSkill('Desarrollador Frontend en React', skills('React'))).toEqual([
      { text: 'Desarrollador Frontend en ', accent: false },
      { text: 'React', accent: true },
    ])
  })

  it('sin coincidencia devuelve el título entero sin acento', () => {
    expect(highlightSkill('Data analyst', skills('Python'))).toEqual([{ text: 'Data analyst', accent: false }])
  })

  it('sin habilidades devuelve el título entero', () => {
    expect(highlightSkill('Data analyst', [])).toEqual([{ text: 'Data analyst', accent: false }])
  })

  it('no distingue mayúsculas ni acentos y respeta el texto original', () => {
    expect(highlightSkill('Especialista en PÝTHON y datos', skills('python'))).toEqual([
      { text: 'Especialista en ', accent: false },
      { text: 'PÝTHON', accent: true },
      { text: ' y datos', accent: false },
    ])
  })

  it('solo coincide con palabras completas', () => {
    expect(highlightSkill('Javascript developer', skills('Java'))).toEqual([
      { text: 'Javascript developer', accent: false },
    ])
  })

  it('admite nombres con signos (Node.js, C#)', () => {
    expect(highlightSkill('Backend con Node.js', skills('Node.js'))).toEqual([
      { text: 'Backend con ', accent: false },
      { text: 'Node.js', accent: true },
    ])
    expect(highlightSkill('C# senior', skills('C#'))).toEqual([
      { text: 'C#', accent: true },
      { text: ' senior', accent: false },
    ])
  })

  it('gana la primera habilidad obligatoria que aparezca, en el orden de la lista', () => {
    expect(highlightSkill('Python y Django', skills('Django', 'Python'))).toEqual([
      { text: 'Python y ', accent: false },
      { text: 'Django', accent: true },
    ])
  })
})
