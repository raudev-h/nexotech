import { useId } from 'react'
import type { PublishedFeedback as PublishedFeedbackData } from '../../lib/api/wire'
import { useTranslation } from '../i18n/useTranslation'
import { splitTextIntoLinkSegments } from './splitTextIntoLinkSegments'

interface PublishedFeedbackProps {
  feedback: PublishedFeedbackData
}

/**
 * Retroalimentación publicada en el seguimiento del candidato (RF-F6-04.8, .9).
 * Solo texto y fecha: no comparte nada con el panel (D-FE-56), así que no puede
 * mostrar avisos, origen ni nota (RF-F6-04.10). El texto se pinta tal cual, sin
 * traducir, con nodos de React: solo `http(s)` se enlaza (D-FE-63).
 */
export function PublishedFeedback({ feedback }: PublishedFeedbackProps) {
  const { t, translateWithValues, formatDate } = useTranslation()
  const titleId = useId()
  // La fecha va en un <time>: se parte la plantilla por su marcador.
  const template = t('tracking.feedback.publishedOn')
  const [before = '', after = ''] = template.split('{{date}}')
  const hasMarker = template.includes('{{date}}')
  const segments = splitTextIntoLinkSegments(feedback.text)

  return (
    <section aria-labelledby={titleId} className="flex flex-col gap-3">
      <h2 id={titleId} className="text-xl font-semibold text-fg">
        {t('tracking.feedback.title')}
      </h2>
      <p className="text-sm text-fg-muted">
        {!hasMarker ? (
          translateWithValues('tracking.feedback.publishedOn', { date: formatDate(feedback.publishedAt) })
        ) : (
          <>
            {before}
            <time dateTime={feedback.publishedAt}>{formatDate(feedback.publishedAt)}</time>
            {after}
          </>
        )}
      </p>
      <p
        data-testid="published-feedback-text"
        className="max-w-[65ch] rounded-lg border border-line bg-sunken px-4 py-3 break-words whitespace-pre-wrap text-fg"
      >
        {segments.map((segment, index) =>
          segment.kind === 'link' ? (
            <a
              key={index}
              href={segment.href}
              target="_blank"
              rel="noopener noreferrer"
              className="text-link underline hover:text-link-hover"
            >
              {segment.value}
            </a>
          ) : (
            <span key={index}>{segment.value}</span>
          ),
        )}
      </p>
    </section>
  )
}
