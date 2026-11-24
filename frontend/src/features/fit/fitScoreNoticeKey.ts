import type { AnalysisStatus } from '../../lib/api/wire'
import type { TranslationKey } from '../i18n/i18n'

export type FitScoreNotice = 'provisional' | 'analysisFailed' | null

/** Marca junto a la puntuación según el análisis de la 003 (Q-14, spec §10.1). */
export function fitScoreNotice(status: AnalysisStatus): FitScoreNotice {
  switch (status) {
    case 'pending':
    case 'running':
      return 'provisional'
    case 'failed':
      return 'analysisFailed'
    case 'completed':
    case 'not_applicable':
      return null
  }
}

const NOTICE_KEYS: Record<Exclude<FitScoreNotice, null>, TranslationKey> = {
  provisional: 'fit.provisionalScoreNotice',
  analysisFailed: 'fit.analysisFailedScoreNotice',
}

export function fitScoreNoticeKey(status: AnalysisStatus): TranslationKey | null {
  const notice = fitScoreNotice(status)
  return notice ? NOTICE_KEYS[notice] : null
}
