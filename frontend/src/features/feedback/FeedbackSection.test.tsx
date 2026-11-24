import { fireEvent, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import type { RecruiterFeedback } from '../../lib/api/wire'
import { formatDate } from '../i18n/format'
import { I18nProvider } from '../i18n/I18nProvider'
import { translate, translateWithValues, type TranslationKey } from '../i18n/i18n'
import { FeedbackSection, type FeedbackSectionProps } from './FeedbackSection'
import { renderInLocale } from './feedbackRenderHelpers'
import { recruiterFeedback } from './feedbackTestFixtures'

const t = (key: TranslationKey) => translate('es', key)
const NOTICE = 'feedback.notices.fallback.llm_timeout' as const

const WITH_NOTICE: Partial<RecruiterFeedback> = { source: 'template', fallbackReason: 'llm_timeout' }

function sectionProps(overrides: Partial<FeedbackSectionProps> = {}): FeedbackSectionProps {
  return {
    feedback: recruiterFeedback(WITH_NOTICE),
    actionCount: 0,
    busy: false,
    pendingAction: null,
    errorKey: null,
    onSave: vi.fn(),
    onPublish: vi.fn(),
    onGenerate: vi.fn(),
    ...overrides,
  }
}

function editor() {
  return screen.queryByRole('textbox', { name: t('feedback.editorLabel') })
}

describe('FeedbackSection: elección de vista (T-FE-125, D-FE-62)', () => {
  it('tiene el título feedback.title como <h2>', () => {
    renderInLocale(<FeedbackSection {...sectionProps()} />)
    expect(screen.getByRole('heading', { level: 2, name: t('feedback.title') })).toBeVisible()
  })

  it('draft: editor con el texto, pista, fecha de generación y avisos', () => {
    renderInLocale(<FeedbackSection {...sectionProps()} />)

    expect(editor()).toHaveValue('Gracias por tu interés en la vacante.')
    expect(screen.getByText(t('feedback.draftHint'))).toBeVisible()
    expect(
      screen.getByText(
        translateWithValues('es', 'feedback.generatedAt', {
          date: formatDate('es', '2026-11-24T10:00:00Z'),
        }),
      ),
    ).toBeVisible()
    expect(screen.getByText(t(NOTICE))).toBeVisible()
    expect(screen.getByRole('button', { name: t('feedback.actions.regenerate') })).toBeVisible()
  })

  it('generationFailed: mensaje, Generar, editor vacío y avisos', () => {
    renderInLocale(
      <FeedbackSection
        {...sectionProps({
          feedback: recruiterFeedback({ text: null, generatedAt: null, generatedWithoutAnalysis: true }),
        })}
      />,
    )

    expect(screen.getByText(t('feedback.generationFailed'))).toBeVisible()
    expect(editor()).toHaveValue('')
    expect(screen.getByRole('button', { name: t('feedback.actions.generate') })).toBeVisible()
    expect(screen.getByText(t('feedback.notices.withoutAnalysis'))).toBeVisible()
  })

  it('RF-F6-04.12 published: vista de solo lectura, sin editor, sin botones y sin avisos', () => {
    renderInLocale(
      <FeedbackSection
        {...sectionProps({
          feedback: recruiterFeedback({
            ...WITH_NOTICE,
            generatedWithoutAnalysis: true,
            learningPathShortened: true,
            text: 'Texto publicado',
            publishedAt: '2026-11-24T12:00:00Z',
          }),
        })}
      />,
    )

    expect(screen.getByText('Texto publicado')).toBeVisible()
    expect(screen.getByText(t('feedback.publishedReadOnly'))).toBeVisible()
    expect(editor()).toBeNull()
    expect(screen.queryAllByRole('button')).toHaveLength(0)
    expect(screen.queryByText(t(NOTICE))).toBeNull()
    expect(screen.queryByText(t('feedback.notices.withoutAnalysis'))).toBeNull()
    expect(screen.queryByText(t('feedback.draftHint'))).toBeNull()
  })

  it('pasa busy, pendingAction y errorKey al editor', () => {
    renderInLocale(
      <FeedbackSection
        {...sectionProps({ busy: true, pendingAction: 'save', errorKey: 'errors.htmlNotAllowed' })}
      />,
    )

    expect(screen.getByRole('button', { name: t('feedback.actions.saving') })).toBeDisabled()
    expect(screen.getByText(t('errors.htmlNotAllowed'))).toBeVisible()
  })
})

describe('FeedbackSection: reinicio del editor (T-FE-125, D-FE-62)', () => {
  function renderAndType(props: FeedbackSectionProps) {
    const view = renderInLocale(<FeedbackSection {...props} />)
    fireEvent.change(editor()!, { target: { value: 'Lo que estoy escribiendo' } })
    const rerender = (next: FeedbackSectionProps) =>
      view.rerender(
        <I18nProvider initialLocale="es">
          <FeedbackSection {...next} />
        </I18nProvider>,
      )
    return rerender
  }

  it('RF-F6-02.22 con la misma clave se conserva lo escrito aunque cambie el objeto feedback (sondeo)', () => {
    const props = sectionProps()
    const rerender = renderAndType(props)

    // Un sondeo trae un objeto nuevo con los mismos generatedAt y publishedAt.
    rerender({ ...props, feedback: { ...props.feedback, edited: true, text: 'Otro texto del servidor' } })

    expect(editor()).toHaveValue('Lo que estoy escribiendo')
  })

  it('si sube el contador de acciones, el editor se reinicia con el texto del servidor', () => {
    const props = sectionProps()
    const rerender = renderAndType(props)

    rerender({
      ...props,
      actionCount: 1,
      feedback: { ...props.feedback, edited: true, text: 'Guardado en el servidor' },
    })

    expect(editor()).toHaveValue('Guardado en el servidor')
  })

  it('si cambia generatedAt (regenerado), el editor se reinicia', () => {
    const props = sectionProps()
    const rerender = renderAndType(props)

    rerender({
      ...props,
      feedback: { ...props.feedback, text: 'Nuevo borrador', generatedAt: '2026-11-24T11:00:00Z' },
    })

    expect(editor()).toHaveValue('Nuevo borrador')
  })
})
