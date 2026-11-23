import { useRef, useState } from 'react'
import { Button } from '../../components/ui/Button'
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
  const [message, setMessage] = useState('')
  const lastMessage = useRef('')
  // El código llega agrupado con guiones (spec §8.1): se conservan para que la
  // copia manual (seleccionar lo visible) dé el código exacto que busca la API.
  const dashed = code.includes('-')
  const groups = dashed ? code.split('-') : (code.match(/.{1,4}/g) ?? [])
  const separator = dashed ? '-' : ' '

  async function handleCopy() {
    const feedback = await copyWithFallback(code)
    let text = t(FEEDBACK_KEYS[feedback])
    // Los lectores de pantalla no repiten un aviso idéntico: se alterna un
    // espacio duro al final para que la segunda copia también se anuncie.
    if (text === lastMessage.current) text += '\u00a0'
    lastMessage.current = text
    setMessage(text)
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
      {/* No se deshabilita: copiar es idempotente y se puede repetir tras un fallo. */}
      <Button onClick={() => void handleCopy()} className="min-h-11 self-start">
        {t('ownershipVerification.copy.copy')}
      </Button>
      <p role="status" aria-live="polite" className="text-sm text-fg-muted empty:hidden">
        {message}
      </p>
    </div>
  )
}
