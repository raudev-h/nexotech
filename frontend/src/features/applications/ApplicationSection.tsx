import { useId, useState, type Ref } from 'react'
import { useTranslation } from '../i18n/useTranslation'
import type { ApplicationCreated } from './applicationApi'
import { ApplicationForm } from './ApplicationForm'

interface ApplicationSectionProps {
  jobOpeningId: string
  /** Título de la sección: recibe el foco al mostrarla (`tabIndex=-1`). */
  headingRef?: Ref<HTMLHeadingElement>
}

/**
 * Sección de postulación del detalle público (plan §6.2): formulario →
 * confirmación. Al confirmar se sustituye el formulario, así no hay doble
 * envío. La confirmación completa (enlace, copiar, foco) es la fase 22.
 */
export function ApplicationSection({ jobOpeningId, headingRef }: ApplicationSectionProps) {
  const { t } = useTranslation()
  const headingId = useId()
  const [created, setCreated] = useState<ApplicationCreated | null>(null)

  return (
    <section aria-labelledby={headingId} className="flex flex-col gap-4">
      {/* `h1`: en su pantalla sustituye a la descripción y su título. */}
      <h1
        id={headingId}
        ref={headingRef}
        tabIndex={-1}
        className="rounded text-3xl font-bold text-fg focus:outline-none focus-visible:ring-2 focus-visible:ring-focus/40"
      >
        {t('applications.title')}
      </h1>
      {created ? (
        <p role="status" className="text-lg font-semibold text-fg">
          {t('applications.confirmation.title')}
        </p>
      ) : (
        <ApplicationForm
          jobOpeningId={jobOpeningId}
          aria-labelledby={headingId}
          onCreated={setCreated}
        />
      )}
    </section>
  )
}
