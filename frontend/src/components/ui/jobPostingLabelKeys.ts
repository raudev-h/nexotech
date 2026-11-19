import type { TranslationKey } from '../../features/i18n/i18n'
import type { components } from '../../lib/api/types.gen'

type Level = components['schemas']['SeniorityLevel']
type Modality = components['schemas']['JobPostingDetail']['modality']

/** Claves de traducción compartidas por el panel y la landing. */
export const levelKeys: Record<Level, TranslationKey> = {
  junior: 'jobPosting.level.junior',
  semi_senior: 'jobPosting.level.semiSenior',
  senior: 'jobPosting.level.senior',
}

export const modalityKeys: Record<Modality, TranslationKey> = {
  remote: 'jobPosting.modality.remote',
  onsite: 'jobPosting.modality.onsite',
  hybrid: 'jobPosting.modality.hybrid',
}
