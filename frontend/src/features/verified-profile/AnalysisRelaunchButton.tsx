import { Button } from '../../components/ui/Button'
import { useTranslation } from '../i18n/useTranslation'
import type { AnalysisStatus } from './analysisLabels'

interface AnalysisRelaunchButtonProps {
  status: AnalysisStatus
  busy?: boolean
  onRelaunch: () => void
}

/**
 * Solo existe con `failed` (CA-F1-04-09). Es presentación: quién envía y cómo
 * se maneja el `202`/`409` lo decide la pantalla del panel (T-FE-52/53).
 */
export function AnalysisRelaunchButton({ status, busy = false, onRelaunch }: AnalysisRelaunchButtonProps) {
  const { t } = useTranslation()

  if (status !== 'failed') return null

  return (
    <Button variant="secondary" disabled={busy} onClick={onRelaunch}>
      {busy ? t('analysis.relaunching') : t('analysis.relaunch')}
    </Button>
  )
}
