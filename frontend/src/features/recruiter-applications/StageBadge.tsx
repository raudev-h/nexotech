import { useTranslation } from '../i18n/useTranslation'
import { STAGE_LABEL_KEYS } from './stageLabels'
import type { Stage } from './stageTransitions'

/** El color acompaña; el texto visible es lo que distingue cada etapa. */
const STAGE_CLASSES: Record<Stage, string> = {
  received: 'border-line-strong text-fg-muted',
  in_review: 'border-brand text-fg',
  interview: 'border-brand bg-brand/10 text-fg',
  offer: 'border-success text-success-fg',
  rejected: 'border-danger text-danger-fg',
}

export function StageBadge({ stage }: { stage: Stage }) {
  const { t } = useTranslation()

  return (
    <span
      data-stage={stage}
      className={`inline-block rounded-full border px-3 py-1 text-sm font-semibold whitespace-nowrap ${STAGE_CLASSES[stage]}`}
    >
      {t(STAGE_LABEL_KEYS[stage])}
    </span>
  )
}
