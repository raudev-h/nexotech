import { fireEvent, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { formatNumber } from '../i18n/format'
import { translate, translateWithValues, type Locale, type TranslationKey } from '../i18n/i18n'
import { FeedbackEditor, type FeedbackEditorProps } from './FeedbackEditor'
import { renderInLocale } from './feedbackRenderHelpers'

const t = (key: TranslationKey) => translate('es', key)

function renderEditor(props: Partial<FeedbackEditorProps> = {}, locale: Locale = 'es') {
  const handlers = { onSave: vi.fn(), onPublish: vi.fn(), onGenerate: vi.fn() }
  renderInLocale(
    <FeedbackEditor
      initialText="Borrador inicial"
      busy={false}
      pendingAction={null}
      errorKey={null}
      {...handlers}
      {...props}
    />,
    locale,
  )
  return handlers
}

function textarea(locale: Locale = 'es') {
  return screen.getByRole('textbox', { name: translate(locale, 'feedback.editorLabel') })
}

function button(key: TranslationKey) {
  return screen.getByRole('button', { name: t(key) })
}

/** Cambia el texto de golpe (más rápido que teclear 8 001 caracteres). */
function setText(value: string) {
  fireEvent.change(textarea(), { target: { value } })
}

function counterText(locale: Locale, count: number) {
  return translateWithValues(locale, 'feedback.counter', {
    count: formatNumber(locale, count),
    max: formatNumber(locale, 8000),
  })
}

describe('FeedbackEditor: campo, contador y validación (T-FE-121, D-FE-60)', () => {
  it('el <textarea> tiene etiqueta y empieza con el texto base', () => {
    renderEditor()
    expect(textarea()).toHaveValue('Borrador inicial')
  })

  it('aria-describedby apunta al contador y, si lo hay, al error', async () => {
    const user = userEvent.setup()
    renderEditor()

    const counter = screen.getByText(counterText('es', 16))
    expect(textarea().getAttribute('aria-describedby')?.split(' ')).toContain(counter.id)

    setText('')
    await user.click(button('feedback.actions.save'))

    const error = screen.getByText(t('feedback.issues.empty'))
    expect(textarea().getAttribute('aria-describedby')?.split(' ')).toEqual(
      expect.arrayContaining([counter.id, error.id]),
    )
  })

  it.each(['es', 'en'] as const)(
    'el contador cuenta puntos de código y se formatea con formatNumber (%s)',
    (locale) => {
      renderEditor({ initialText: '😀'.repeat(1234) }, locale)
      expect(screen.getByText(counterText(locale, 1234))).toBeInTheDocument()
    },
  )

  it('el contador se actualiza al escribir', async () => {
    const user = userEvent.setup()
    renderEditor({ initialText: '' })

    await user.type(textarea(), 'Hola')

    expect(screen.getByText(counterText('es', 4))).toBeInTheDocument()
  })

  it.each<[string, string, TranslationKey]>([
    ['vacío', '', 'feedback.issues.empty'],
    ['solo espacios', '   \n', 'feedback.issues.empty'],
    ['demasiado largo', 'a'.repeat(8001), 'feedback.issues.tooLong'],
    ['con el carácter nulo', 'hola\u0000', 'feedback.issues.nullCharacter'],
  ])(
    'CA-F6-04-02 un texto %s muestra el error y no llama a onSave ni a onPublish',
    async (_label, text, issue) => {
      const user = userEvent.setup()
      const { onSave, onPublish } = renderEditor()
      setText(text)

      await user.click(button('feedback.actions.save'))
      expect(screen.getByText(t(issue))).toBeVisible()
      await user.click(button('feedback.actions.publish'))

      expect(onSave).not.toHaveBeenCalled()
      expect(onPublish).not.toHaveBeenCalled()
      expect(textarea()).toHaveAttribute('aria-invalid', 'true')
    },
  )

  it('con un texto válido Guardar llama a onSave con el texto', async () => {
    const user = userEvent.setup()
    const { onSave } = renderEditor()
    setText('Texto revisado\ncon dos líneas')

    await user.click(button('feedback.actions.save'))

    expect(onSave).toHaveBeenCalledWith('Texto revisado\ncon dos líneas')
  })

  it('el HTML no se valida en el cliente: <b>hola</b> se envía', async () => {
    const user = userEvent.setup()
    const { onSave } = renderEditor()
    setText('<b>hola</b>')

    await user.click(button('feedback.actions.save'))

    expect(onSave).toHaveBeenCalledWith('<b>hola</b>')
  })

  it('al volver a escribir desaparece el error local', async () => {
    const user = userEvent.setup()
    renderEditor()
    setText('')
    await user.click(button('feedback.actions.save'))

    await user.type(textarea(), 'x')

    expect(screen.queryByText(t('feedback.issues.empty'))).not.toBeInTheDocument()
  })

  it('CA-F6-04-02 un errorKey del servidor se muestra sin borrar lo escrito', () => {
    renderEditor({ errorKey: 'errors.htmlNotAllowed' })
    setText('<b>hola</b>')

    expect(screen.getByText(t('errors.htmlNotAllowed'))).toBeVisible()
    expect(textarea()).toHaveValue('<b>hola</b>')
  })
})

describe('FeedbackEditor: acciones y estado ocupado (T-FE-122, D-FE-59, D-FE-61, D-FE-67)', () => {
  it('D-FE-59 Publicar llama a onPublish con el texto local aunque no se haya guardado', async () => {
    const user = userEvent.setup()
    const { onPublish, onSave } = renderEditor()
    setText('Sin guardar')

    await user.click(button('feedback.actions.publish'))

    expect(onPublish).toHaveBeenCalledWith('Sin guardar')
    expect(onSave).not.toHaveBeenCalled()
  })

  it('D-FE-61 Regenerar sin cambios locales llama a onGenerate({ hasUnsavedChanges: false })', async () => {
    const user = userEvent.setup()
    const { onGenerate } = renderEditor()

    await user.click(button('feedback.actions.regenerate'))

    expect(onGenerate).toHaveBeenCalledWith({ hasUnsavedChanges: false })
  })

  it('D-FE-61 Regenerar con cambios locales llama a onGenerate({ hasUnsavedChanges: true })', async () => {
    const user = userEvent.setup()
    const { onGenerate } = renderEditor()
    await user.type(textarea(), '!')

    await user.click(button('feedback.actions.regenerate'))

    expect(onGenerate).toHaveBeenCalledWith({ hasUnsavedChanges: true })
  })

  it('volver al texto base cuenta como sin cambios', async () => {
    const user = userEvent.setup()
    const { onGenerate } = renderEditor()
    setText('otro')
    setText('Borrador inicial')

    await user.click(button('feedback.actions.regenerate'))

    expect(onGenerate).toHaveBeenCalledWith({ hasUnsavedChanges: false })
  })

  it('Regenerar no valida el texto (puede estar vacío)', async () => {
    const user = userEvent.setup()
    const { onGenerate } = renderEditor()
    setText('')

    await user.click(button('feedback.actions.regenerate'))

    expect(onGenerate).toHaveBeenCalledWith({ hasUnsavedChanges: true })
    expect(screen.queryByText(t('feedback.issues.empty'))).not.toBeInTheDocument()
  })

  it.each<[FeedbackEditorProps['pendingAction'], TranslationKey]>([
    ['save', 'feedback.actions.saving'],
    ['publish', 'feedback.actions.publishing'],
    ['generate', 'feedback.actions.generating'],
  ])('con busy y %s, los tres botones se deshabilitan y el pulsado muestra %s', (action, waiting) => {
    renderEditor({ busy: true, pendingAction: action })

    const buttons = screen.getAllByRole('button')
    expect(buttons).toHaveLength(3)
    for (const item of buttons) expect(item).toBeDisabled()
    expect(screen.getByRole('button', { name: t(waiting) })).toBeDisabled()
  })

  it('con busy por otra acción del detalle (sin pendingAction) todo se deshabilita sin texto de espera', () => {
    renderEditor({ busy: true, pendingAction: null })

    expect(button('feedback.actions.save')).toBeDisabled()
    expect(button('feedback.actions.publish')).toBeDisabled()
    expect(button('feedback.actions.regenerate')).toBeDisabled()
  })

  it('con busy no se llama a ningún callback', async () => {
    const user = userEvent.setup()
    const handlers = renderEditor({ busy: true, pendingAction: 'save' })

    for (const item of screen.getAllByRole('button')) await user.click(item)

    expect(handlers.onSave).not.toHaveBeenCalled()
    expect(handlers.onPublish).not.toHaveBeenCalled()
    expect(handlers.onGenerate).not.toHaveBeenCalled()
  })

  it('con generateKind = generate el botón dice "Generar borrador"', () => {
    renderEditor({ generateKind: 'generate' })
    expect(button('feedback.actions.generate')).toBeVisible()
    expect(screen.queryByRole('button', { name: t('feedback.actions.regenerate') })).toBeNull()
  })
})
