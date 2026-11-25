import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ComponentProps } from 'react'
import { describe, expect, expectTypeOf, it, vi } from 'vitest'
import { formatDate } from '../i18n/format'
import { translate, translateWithValues, type TranslationKey } from '../i18n/i18n'
import { FeedbackGenerationFailed } from './FeedbackGenerationFailed'
import { FeedbackPublishedView } from './FeedbackPublishedView'
import { renderInLocale } from './feedbackRenderHelpers'

const t = (key: TranslationKey) => translate('es', key)
const PUBLISHED_AT = '2026-11-24T12:00:00Z'

describe('FeedbackPublishedView (T-FE-124, D-FE-65)', () => {
  it.each(['es', 'en'] as const)(
    'RF-F6-04.6 muestra el texto con whitespace-pre-wrap y la fecha formateada (%s)',
    (locale) => {
      renderInLocale(
        <FeedbackPublishedView text={'Línea 1\nLínea 2'} publishedAt={PUBLISHED_AT} />,
        locale,
      )

      const text = screen.getByText((_content, element) => element?.textContent === 'Línea 1\nLínea 2' && element.tagName === 'P')
      expect(text).toHaveClass('whitespace-pre-wrap')
      expect(
        screen.getByText(
          translateWithValues(locale, 'feedback.publishedOn', {
            date: formatDate(locale, PUBLISHED_AT),
          }),
        ),
      ).toBeVisible()
      expect(screen.getByText(translate(locale, 'feedback.publishedReadOnly'))).toBeVisible()
    },
  )

  it('RF-F6-04.6 no tiene botones, campos ni avisos', () => {
    renderInLocale(<FeedbackPublishedView text="Gracias." publishedAt={PUBLISHED_AT} />)

    expect(screen.queryAllByRole('button')).toHaveLength(0)
    expect(screen.queryAllByRole('textbox')).toHaveLength(0)
    expect(screen.queryByRole('list')).toBeNull()
  })

  it('D-FE-65 no recibe props de avisos ni de origen: solo texto y fecha', () => {
    expectTypeOf<ComponentProps<typeof FeedbackPublishedView>>().toEqualTypeOf<{
      text: string
      publishedAt: string
    }>()
  })
})

describe('FeedbackGenerationFailed (T-FE-124, RF-F6-02.10, .11)', () => {
  function renderFailed() {
    const handlers = { onSave: vi.fn(), onPublish: vi.fn(), onGenerate: vi.fn() }
    renderInLocale(
      <FeedbackGenerationFailed busy={false} pendingAction={null} errorKey={null} {...handlers} />,
    )
    return handlers
  }

  it('muestra feedback.generationFailed y un editor vacío', () => {
    renderFailed()

    expect(screen.getByText(t('feedback.generationFailed'))).toBeVisible()
    expect(screen.getByRole('textbox', { name: t('feedback.editorLabel') })).toHaveValue('')
  })

  it('el botón Generar llama a onGenerate', async () => {
    const user = userEvent.setup()
    const { onGenerate } = renderFailed()

    await user.click(screen.getByRole('button', { name: t('feedback.actions.generate') }))

    expect(onGenerate).toHaveBeenCalledWith({ hasUnsavedChanges: false })
    expect(screen.queryByRole('button', { name: t('feedback.actions.regenerate') })).toBeNull()
  })

  it('CA-F6-02-10 el editor vacío permite escribir y guardar', async () => {
    const user = userEvent.setup()
    const { onSave } = renderFailed()

    await user.type(screen.getByRole('textbox', { name: t('feedback.editorLabel') }), 'A mano')
    await user.click(screen.getByRole('button', { name: t('feedback.actions.save') }))

    expect(onSave).toHaveBeenCalledWith('A mano')
  })
})
