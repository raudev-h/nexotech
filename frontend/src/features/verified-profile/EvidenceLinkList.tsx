import type { SkillEvidence } from '../../lib/api/wire'
import { useTranslation } from '../i18n/useTranslation'
import { noEvidenceKey } from './analysisLabels'

/** Tope de la spec (§11.1): aunque lleguen más, nunca se pintan más de 5. */
const MAX_EVIDENCE_LINKS = 5

interface EvidenceLinkListProps {
  evidence: readonly SkillEvidence[]
}

function evidenceLabel(item: SkillEvidence): string {
  return item.filePath ? `${item.repositoryFullName} · ${item.filePath}` : item.repositoryFullName
}

/** Pruebas de una habilidad detectada; solo la variante del reclutador las recibe. */
export function EvidenceLinkList({ evidence }: EvidenceLinkListProps) {
  const { t } = useTranslation()

  if (evidence.length === 0) {
    return <p className="text-sm text-fg-muted">{t(noEvidenceKey())}</p>
  }

  return (
    <ul aria-label={t('verifiedProfile.evidenceTitle')} className="flex flex-col gap-1">
      {evidence.slice(0, MAX_EVIDENCE_LINKS).map((item) => (
        <li key={item.evidenceUrl} className="break-all text-sm">
          <a
            href={item.evidenceUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="text-link underline hover:text-link-hover"
          >
            {evidenceLabel(item)}
          </a>
        </li>
      ))}
    </ul>
  )
}
