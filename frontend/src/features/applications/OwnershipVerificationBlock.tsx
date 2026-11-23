import { useId } from 'react'
import { Button } from '../../components/ui/Button'
import { FormError } from '../../components/ui/FormError'
import type { OwnershipCheck, VerifiedProfileAccountCandidate } from '../../lib/api/wire'
import type { TranslationKey } from '../i18n/i18n'
import { useTranslation } from '../i18n/useTranslation'
import {
  codeHostProviderKey,
  ownershipCheckKey,
  ownershipStatusKey,
} from '../verified-profile/analysisLabels'
import { OwnershipCodeCopy } from './OwnershipCodeCopy'

interface OwnershipVerificationBlockProps {
  code: string
  accounts: readonly VerifiedProfileAccountCandidate[]
  /** Resultado de la última comprobación, por proveedor; vacío si no se llamó. */
  checks: readonly OwnershipCheck[]
  submitting: boolean
  /** `429`: el botón queda deshabilitado; no hay reintento automático (D-FE-36). */
  rateLimited: boolean
  errorKey: TranslationKey | null
  onVerify: () => void
}

const NOTICE_KEYS = [
  'ownershipVerification.tracking.codeOnlyThisApplication',
  'ownershipVerification.tracking.bioDelay',
  'ownershipVerification.tracking.codeRemovable',
] as const satisfies readonly TranslationKey[]

/**
 * Bloque de verificación de propiedad del seguimiento (spec §16): el código
 * con su copia, los avisos, el estado y el resultado de cada cuenta, y el
 * botón «verificar». La verificación es explícita: nunca se dispara sola.
 */
export function OwnershipVerificationBlock({
  code,
  accounts,
  checks,
  submitting,
  rateLimited,
  errorKey,
  onVerify,
}: OwnershipVerificationBlockProps) {
  const { t } = useTranslation()
  const headingId = useId()

  return (
    <section
      aria-labelledby={headingId}
      className="flex flex-col gap-4 rounded-xl border border-line bg-surface p-4"
    >
      <h2 id={headingId} className="text-xl font-semibold text-fg">
        {t('ownershipVerification.tracking.title')}
      </h2>

      <OwnershipCodeCopy code={code} />

      <ul className="flex flex-col gap-1 text-sm text-fg-muted">
        {NOTICE_KEYS.map((key) => (
          <li key={key}>{t(key)}</li>
        ))}
      </ul>

      <ul className="flex flex-col gap-2">
        {accounts.map((account) => {
          const check = checks.find((item) => item.provider === account.provider)
          return (
            <li key={account.provider} className="flex flex-wrap items-center gap-2 text-sm text-fg">
              <span className="font-medium">{t(codeHostProviderKey(account.provider))}</span>
              <span className="font-semibold">{t(ownershipStatusKey(account.ownershipStatus))}</span>
              {check ? (
                <span className="text-fg-muted">{t(ownershipCheckKey(check.result))}</span>
              ) : null}
            </li>
          )
        })}
      </ul>

      {errorKey ? <FormError>{t(errorKey)}</FormError> : null}

      <Button
        variant="secondary"
        disabled={submitting || rateLimited}
        onClick={onVerify}
        className="self-start"
      >
        {submitting
          ? t('ownershipVerification.tracking.verifying')
          : t('ownershipVerification.tracking.verify')}
      </Button>
    </section>
  )
}
