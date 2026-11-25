import { useState } from 'react'
import type { ChangeEvent } from 'react'
import { useTranslation } from '../../features/i18n/useTranslation'
import { controlClassName } from './control'
import { EyeIcon, EyeOffIcon } from './icons'

interface PasswordInputProps {
  id: string
  name: string
  autoComplete: 'current-password' | 'new-password'
  value: string
  onChange: (event: ChangeEvent<HTMLInputElement>) => void
  disabled?: boolean
  'aria-invalid'?: boolean
  /** Lo inyecta `Field` con `cloneElement`: se reenvía al `<input>`. */
  'aria-describedby'?: string
}

/**
 * Campo de contraseña con un botón a la derecha para mostrarla u ocultarla.
 * El botón es `type="button"` (no envía el formulario) y anuncia su estado
 * con `aria-pressed`; su nombre accesible cambia con la acción que hará.
 */
export function PasswordInput({
  id,
  disabled,
  'aria-describedby': describedBy,
  ...inputProps
}: PasswordInputProps) {
  const { t } = useTranslation()
  const [visible, setVisible] = useState(false)
  const Icon = visible ? EyeOffIcon : EyeIcon

  return (
    <div className="relative">
      <input
        id={id}
        type={visible ? 'text' : 'password'}
        disabled={disabled}
        aria-describedby={describedBy}
        className={`${controlClassName} w-full py-2 ps-3 pe-11`}
        {...inputProps}
      />
      <button
        type="button"
        onClick={() => setVisible((current) => !current)}
        disabled={disabled}
        aria-controls={id}
        aria-pressed={visible}
        aria-label={t(visible ? 'auth.hidePassword' : 'auth.showPassword')}
        className="absolute inset-y-0 end-0 flex w-11 items-center justify-center rounded-e-lg text-fg-muted transition-colors outline-none hover:text-fg focus-visible:ring-2 focus-visible:ring-focus disabled:cursor-not-allowed disabled:opacity-60"
      >
        <Icon />
      </button>
    </div>
  )
}
