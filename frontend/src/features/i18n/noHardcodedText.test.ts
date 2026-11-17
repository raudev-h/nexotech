import { readFileSync, readdirSync, unlinkSync, writeFileSync } from 'node:fs'
import { join, relative, resolve } from 'node:path'
import { cwd } from 'node:process'
import ts from 'typescript'
import { describe, expect, it } from 'vitest'

const SRC = resolve(cwd(), 'src')
const TEXT_ATTRIBUTES = new Set([
  'aria-label',
  'alt',
  'placeholder',
  'title',
  'label',
  'description',
  'message',
  'retryLabel',
  'hint',
  'text',
])

function componentFiles(directory: string): string[] {
  return readdirSync(directory, { withFileTypes: true }).flatMap((entry) => {
    const path = join(directory, entry.name)
    if (entry.isDirectory()) {
      return componentFiles(path)
    }
    return entry.name.endsWith('.tsx') && !entry.name.includes('.test.')
      ? [path]
      : []
  })
}

function visibleLiterals(file: string): string[] {
  const source = ts.createSourceFile(
    file,
    readFileSync(file, 'utf8'),
    ts.ScriptTarget.Latest,
    true,
    ts.ScriptKind.TSX,
  )
  const issues: string[] = []

  function report(node: ts.Node, text: string) {
    const line = source.getLineAndCharacterOfPosition(node.getStart(source)).line + 1
    issues.push(`${relative(SRC, file)}:${line} "${text.trim()}"`)
  }

  function visit(node: ts.Node) {
    if (ts.isJsxText(node) && /\p{L}/u.test(node.text)) {
      report(node, node.text)
    }

    if (node.kind === ts.SyntaxKind.JsxAttribute) {
      const attribute = node as ts.JsxAttribute
      const initializer = attribute.initializer
      if (
        TEXT_ATTRIBUTES.has(attribute.name.getText(source)) &&
        initializer &&
        ts.isStringLiteral(initializer) &&
        /\p{L}/u.test(initializer.text)
      ) {
        report(node, initializer.text)
      }
    }

    ts.forEachChild(node, visit)
  }

  visit(source)
  return issues
}

describe('textos visibles centralizados (CA-07-04)', () => {
  it('ningún componente escribe texto fijo en el JSX', () => {
    const files = componentFiles(SRC)

    expect(files.length).toBeGreaterThan(5)
    expect(files.flatMap(visibleLiterals)).toEqual([])
  })

  it('detecta un literal visible añadido a un componente', () => {
    const sample = join(SRC, '__literalProbe.tsx')
    const original = componentFiles(SRC)
    expect(original).not.toContain(sample)

    writeFileSync(sample, 'export const Probe = () => <button>Texto fijo</button>\n')
    try {
      expect(visibleLiterals(sample)).toContain(
        '__literalProbe.tsx:1 "Texto fijo"',
      )
    } finally {
      unlinkSync(sample)
    }
  })
})
