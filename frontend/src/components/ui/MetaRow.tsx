import type { ComponentType, SVGProps } from 'react'
import { useTranslation } from '../../features/i18n/useTranslation'
import type { TranslationKey } from '../../features/i18n/i18n'
import type { components } from '../../lib/api/types.gen'
import { CalendarIcon, LaptopIcon, PinIcon } from './icons'
import { modalityKeys } from './jobPostingLabelKeys'

interface MetaRowProps {
  modality: components['schemas']['WorkMode']
  location?: string | null
  publishedAt?: string | null
}

interface Item {
  key: string
  label: TranslationKey
  value: string
  Icon: ComponentType<SVGProps<SVGSVGElement>>
}

/**
 * Fila de datos del estilo banner (T-FE-17b.03): icono y valor, separados por
 * líneas verticales. El nombre de cada dato queda para lectores de pantalla.
 */
export function MetaRow({ modality, location, publishedAt }: MetaRowProps) {
  const { t, formatDate } = useTranslation()

  const items: Item[] = [
    { key: 'modality', label: 'jobPosting.form.modality', value: t(modalityKeys[modality]), Icon: LaptopIcon },
  ]
  if (location) items.push({ key: 'location', label: 'jobPosting.form.location', value: location, Icon: PinIcon })
  if (publishedAt) {
    items.push({
      key: 'publishedAt',
      label: 'jobPosting.detail.publishedAt',
      value: formatDate(publishedAt),
      Icon: CalendarIcon,
    })
  }

  return (
    <ul
      aria-label={t('jobPosting.detail.summary')}
      className="flex flex-wrap items-center gap-x-6 gap-y-3 text-base text-fg-soft"
    >
      {items.map(({ key, label, value, Icon }, index) => (
        <li
          key={key}
          className={`flex items-center gap-2.5 ${index > 0 ? 'sm:border-l sm:border-line sm:pl-6' : ''}`}
        >
          <Icon className="h-5 w-5 shrink-0 text-fg-soft" />
          <span>
            <span className="sr-only">{t(label)}: </span>
            {value}
          </span>
        </li>
      ))}
    </ul>
  )
}
