import { useState } from 'react'
import { useTranslation } from '../i18n/useTranslation'
import type { TranslationKey } from '../i18n/i18n'
import { copyWithFallback, type CopyFeedback } from './copyWithFallback'

const FEEDBACK_KEYS: Record<CopyFeedback, TranslationKey> = {
  copied: 'ownershipVerification.copy.copied',
  manual: 'ownershipVerification.copy.manual',
}

interface OwnershipCodeCopyProps {
  code: string
}

export function OwnershipCodeCopy({ code }: OwnershipCodeCopyProps) {
  const { t } = useTranslation()
  const [feedback, setFeedback] = useState<CopyFeedback | null>(null)
  // El código llega agrupado con guiones (spec §8.1): se conservan para que la
  // copia manual (seleccionar lo visible) dé el código exacto que busca la API.
  const dashed = code.includes('-')
  const groups = dashed ? code.split('-') : (code.match(/.{1,4}/g) ?? [])
  const separator = dashed ? '-' : ' '

  async function handleCopy() {
    setFeedback(await copyWithFallback(code))
  }

  return (
    <div className="flex flex-col gap-2">
      <code
        data-testid="ownership-code"
        className="select-all break-all rounded-md border border-line bg-sunken px-3 py-2 font-mono text-fg"
      >
        {groups.map((group, index) => (
          <span key={`${group}-${index}`}>
            {group}
            {index < groups.length - 1 ? separator : ''}
          </span>
        ))}
      </code>
      <button
        type="button"
        onClick={handleCopy}
        className="self-start rounded-lg bg-brand px-4 py-2 font-semibold text-on-brand hover:bg-brand-hover"
      >
        {t('ownershipVerification.copy.copy')}
      </button>
      <p role="status" aria-live="polite" className="text-sm text-fg-muted empty:hidden">
        {feedback ? t(FEEDBACK_KEYS[feedback]) : null}
      </p>
    </div>
  )
}
