import { useId, type ReactNode } from 'react'
import type {
  CodeHostProvider,
  DetectedSkillCandidate,
  SkillEvidence,
  VerifiedProfileCandidate,
  VerifiedProfileRecruiter,
} from '../../lib/api/wire'
import type { TranslationKey } from '../i18n/i18n'
import { useTranslation } from '../i18n/useTranslation'
import { skillCategoryKey } from '../skills/skillCategoryLabels'
import { AnalysisStatusBadge } from './AnalysisStatusBadge'
import { EvidenceLinkList } from './EvidenceLinkList'
import {
  evidenceLevelKey,
  ownershipStatusKey,
  type AnalysisError,
  type AnalysisStatus,
} from './analysisLabels'
import { groupDetectedSkills } from './groupDetectedSkills'

type VerifiedProfileViewProps = {
  analysisStatus: AnalysisStatus
  analysisError?: AnalysisError | null
} & (
  | { variant: 'candidate'; profile: VerifiedProfileCandidate }
  | { variant: 'recruiter'; profile: VerifiedProfileRecruiter }
)

const PROVIDER_KEYS = {
  github: 'verifiedProfile.provider.github',
  gitlab: 'verifiedProfile.provider.gitlab',
} as const satisfies Record<CodeHostProvider, TranslationKey>

const OWNERSHIP_CLASSES = {
  verified: 'text-success-fg',
  not_verified: 'text-warning-fg',
} as const

function ProfileSection({ title, children }: { title: string; children: ReactNode }) {
  const headingId = useId()
  return (
    <section aria-labelledby={headingId} className="flex flex-col gap-3">
      <h3 id={headingId} className="text-lg font-semibold text-fg">
        {title}
      </h3>
      {children}
    </section>
  )
}

function SkillMeta({ term, children }: { term: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-0.5">
      <dt className="text-fg-subtle">{term}</dt>
      <dd className="text-fg">{children}</dd>
    </div>
  )
}

/**
 * Una habilidad detectada con sus dos niveles. La marca de dependencia aparece
 * cuando difieren (CA-F1-04-08); las pruebas solo llegan en la variante del
 * reclutador: el candidato nunca las recibe (spec §11.2).
 */
function DetectedSkillCard({
  detected,
  evidence,
}: {
  detected: DetectedSkillCandidate
  evidence?: readonly SkillEvidence[]
}) {
  const { t, formatDate, formatNumber } = useTranslation()
  const levelsDiffer = detected.evidenceLevel !== detected.verifiedEvidenceLevel

  return (
    <li className="flex flex-col gap-3 rounded-xl border border-line bg-surface p-4">
      <div className="flex flex-wrap items-center gap-2">
        <p className="text-base font-semibold text-fg">{detected.skill.name}</p>
        {levelsDiffer ? (
          <span className="text-sm font-medium text-warning-fg">
            {t('verifiedProfile.dependsOnUnverified')}
          </span>
        ) : null}
      </div>
      <dl className="flex flex-wrap gap-x-8 gap-y-2 text-sm">
        <SkillMeta term={t('verifiedProfile.evidenceLevelLabel')}>
          {t(evidenceLevelKey(detected.evidenceLevel))}
        </SkillMeta>
        <SkillMeta term={t('verifiedProfile.verifiedEvidenceLevelLabel')}>
          {t(evidenceLevelKey(detected.verifiedEvidenceLevel))}
        </SkillMeta>
        <SkillMeta term={t('verifiedProfile.repositoryCountLabel')}>
          {formatNumber(detected.repositoryCount)}
        </SkillMeta>
        {detected.lastActivityAt ? (
          <SkillMeta term={t('verifiedProfile.lastActivityLabel')}>
            <time dateTime={detected.lastActivityAt}>{formatDate(detected.lastActivityAt)}</time>
          </SkillMeta>
        ) : null}
      </dl>
      {evidence ? <EvidenceLinkList evidence={evidence} /> : null}
    </li>
  )
}

function DetectedSkillGroups({
  skills,
  evidenceBySlug,
}: {
  skills: readonly DetectedSkillCandidate[]
  evidenceBySlug?: ReadonlyMap<string, readonly SkillEvidence[]>
}) {
  const { t } = useTranslation()
  const bySlug = new Map(skills.map((detected) => [detected.skill.slug, detected]))
  const groups = groupDetectedSkills(skills.map((detected) => detected.skill))

  return (
    <div className="flex flex-col gap-4">
      {groups.map((group) => (
        <div key={group.category} className="flex flex-col gap-2">
          <h4 className="text-sm font-semibold tracking-wide text-fg-muted uppercase">
            {t(skillCategoryKey(group.category))}
          </h4>
          <ul className="flex flex-col gap-3">
            {group.skills.map((summary) => {
              const detected = bySlug.get(summary.slug)
              if (!detected) return null
              return (
                <DetectedSkillCard
                  key={summary.slug}
                  detected={detected}
                  evidence={evidenceBySlug?.get(summary.slug)}
                />
              )
            })}
          </ul>
        </div>
      ))}
    </div>
  )
}

function DeclaredOnlySkills({ skills }: { skills: VerifiedProfileCandidate['declaredOnlySkills'] }) {
  const { t } = useTranslation()
  return (
    <ul className="flex flex-wrap gap-2">
      {skills.map((skill) => (
        <li
          key={skill.slug}
          className="inline-flex flex-wrap items-center gap-2 rounded-full border border-line-strong px-3 py-1 text-sm text-fg"
        >
          <span>{skill.name}</span>
          <span className="text-xs text-fg-muted">{t('verifiedProfile.declaredOnlyLabel')}</span>
        </li>
      ))}
    </ul>
  )
}

function CandidateAccounts({ accounts }: { accounts: VerifiedProfileCandidate['accounts'] }) {
  const { t } = useTranslation()
  return (
    <ul className="flex flex-col gap-2">
      {accounts.map((account) => (
        <li key={account.provider} className="flex flex-wrap items-center gap-2 text-sm text-fg">
          <span className="font-medium">{t(PROVIDER_KEYS[account.provider])}</span>
          <span className={`font-semibold ${OWNERSHIP_CLASSES[account.ownershipStatus]}`}>
            {t(ownershipStatusKey(account.ownershipStatus))}
          </span>
        </li>
      ))}
    </ul>
  )
}

function RecruiterAccounts({ accounts }: { accounts: VerifiedProfileRecruiter['accounts'] }) {
  const { t, formatDate } = useTranslation()
  return (
    <ul className="flex flex-col gap-2">
      {accounts.map((account) => (
        <li key={account.provider} className="flex flex-wrap items-center gap-2 text-sm text-fg">
          <span className="font-medium">{t(PROVIDER_KEYS[account.provider])}</span>
          <span className="font-mono">{account.username}</span>
          <span className={`font-semibold ${OWNERSHIP_CLASSES[account.ownershipStatus]}`}>
            {t(ownershipStatusKey(account.ownershipStatus))}
          </span>
          {account.ownershipVerifiedAt ? (
            <span className="text-fg-muted">
              <span className="sr-only">{t('verifiedProfile.ownershipVerifiedAtLabel')}: </span>
              <time dateTime={account.ownershipVerifiedAt}>{formatDate(account.ownershipVerifiedAt)}</time>
            </span>
          ) : null}
        </li>
      ))}
    </ul>
  )
}

/**
 * Vista compartida del perfil verificado (D-FE-33/34). Solo presentación:
 * recibe datos ya normalizados, no conoce la sesión ni llama a la API.
 * Mientras el análisis no termina se pinta el estado, no un perfil vacío
 * (CA-F1-04-02); `not_applicable` muestra las declaradas con su estado
 * (CA-F1-04-05).
 */
export function VerifiedProfileView(props: VerifiedProfileViewProps) {
  const { t } = useTranslation()
  const { analysisStatus, analysisError = null, variant, profile } = props
  const showProfile = analysisStatus === 'completed' || analysisStatus === 'not_applicable'

  return (
    <div className="flex flex-col gap-6">
      <AnalysisStatusBadge status={analysisStatus} error={analysisError} />
      {showProfile ? (
        <>
          {profile.accounts.length > 0 ? (
            <ProfileSection title={t('verifiedProfile.accountsTitle')}>
              {variant === 'candidate' ? (
                <CandidateAccounts accounts={profile.accounts} />
              ) : (
                <RecruiterAccounts accounts={profile.accounts} />
              )}
            </ProfileSection>
          ) : null}
          {profile.detectedSkills.length > 0 ? (
            <ProfileSection title={t('verifiedProfile.detectedSkillsTitle')}>
              <DetectedSkillGroups
                skills={profile.detectedSkills}
                evidenceBySlug={
                  variant === 'recruiter'
                    ? new Map(profile.detectedSkills.map((detected) => [detected.skill.slug, detected.evidence]))
                    : undefined
                }
              />
            </ProfileSection>
          ) : null}
          {profile.declaredOnlySkills.length > 0 ? (
            <ProfileSection title={t('verifiedProfile.declaredOnlyTitle')}>
              <DeclaredOnlySkills skills={profile.declaredOnlySkills} />
            </ProfileSection>
          ) : null}
        </>
      ) : null}
    </div>
  )
}
