import { useId, useState, type Ref } from 'react'
import { useTranslation } from '../i18n/useTranslation'
import type { ApplicationCreated } from './applicationApi'
import { ApplicationConfirmation } from './ApplicationConfirmation'
import { ApplicationForm } from './ApplicationForm'
import { buildTrackingLink } from './trackingLink'

interface ApplicationSectionProps {
  jobOpeningId: string
  /** Título de la sección: recibe el foco al mostrarla (`tabIndex=-1`). */
  headingRef?: Ref<HTMLHeadingElement>
}

/**
 * Sección de postulación del detalle público (plan §6.2): formulario →
 * confirmación. Al confirmar se sustituye el formulario, así no hay doble
 * envío. El enlace solo vive en este estado: nunca va a `localStorage`,
 * `sessionStorage`, la URL ni el título (T-FE-22.03).
 */
export function ApplicationSection({ jobOpeningId, headingRef }: ApplicationSectionProps) {
  const { t } = useTranslation()
  const headingId = useId()
  const [trackingLink, setTrackingLink] = useState<string | null>(null)
  const [ownershipCode, setOwnershipCode] = useState<string | null>(null)

  function handleCreated(created: ApplicationCreated) {
    setTrackingLink(buildTrackingLink(window.location.origin, created.trackingToken))
    setOwnershipCode(created.ownershipChallengeCode)
  }

  return (
    <section aria-labelledby={headingId} className="flex flex-col gap-4">
      {/* Tras enviar, la confirmación pasa a ser el título de la pantalla: no se
          repite «Postúlate a esta vacante». */}
      {trackingLink ? (
        <ApplicationConfirmation
          trackingLink={trackingLink}
          ownershipChallengeCode={ownershipCode}
          headingId={headingId}
        />
      ) : (
        <>
          {/* `h1`: en su pantalla sustituye a la descripción y su título. */}
          <h1
            id={headingId}
            ref={headingRef}
            tabIndex={-1}
            className="rounded text-3xl font-bold text-fg focus:outline-none focus-visible:ring-2 focus-visible:ring-focus/40"
          >
            {t('applications.title')}
          </h1>
          <ApplicationForm
            jobOpeningId={jobOpeningId}
            aria-labelledby={headingId}
            onCreated={handleCreated}
          />
        </>
      )}
    </section>
  )
}
