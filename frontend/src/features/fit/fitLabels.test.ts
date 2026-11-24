import { describe, expect, it } from 'vitest'
import type { ApplicationFit, MatchExplanation } from '../../lib/api/wire'
import { ANALYSIS_STATUSES } from '../verified-profile/analysisLabels'
import { fitScoreNotice, fitScoreNoticeKey } from './fitScoreNoticeKey'
import { fitStatusLabelKey } from './fitStatusLabelKey'
import { fitSummarySegments } from './fitSummarySegments'

describe('fitScoreNoticeKey (T-FE-71)', () => {
  const EXPECTED = {
    pending: 'fit.provisionalScoreNotice',
    running: 'fit.provisionalScoreNotice',
    failed: 'fit.analysisFailedScoreNotice',
    completed: null,
    not_applicable: null,
  } as const

  it.each(ANALYSIS_STATUSES)('CA-F3-02-06 %s da su marca', (status) => {
    expect(fitScoreNoticeKey(status)).toBe(EXPECTED[status])
  })

  it('recorre los 5 estados del análisis', () => {
    expect(ANALYSIS_STATUSES).toHaveLength(5)
    expect(ANALYSIS_STATUSES.map(fitScoreNotice)).toEqual([
      'provisional',
      'provisional',
      null,
      'analysisFailed',
      null,
    ])
  })
})

describe('fitStatusLabelKey (T-FE-72)', () => {
  it.each<[MatchExplanation, string]>([
    ['met', 'fit.statusMet'],
    ['partial', 'fit.statusPartial'],
    ['declared', 'fit.statusDeclared'],
    ['no_evidence', 'fit.statusNoEvidence'],
  ])('CA-F3-02-04 %s → %s', (status, key) => {
    expect(fitStatusLabelKey(status)).toBe(key)
  })
})

describe('fitSummarySegments (T-FE-72)', () => {
  function fitWith(
    required: { covered: number; total: number },
    preferred: { covered: number; total: number },
  ): ApplicationFit {
    return {
      score: 50,
      coversAllRequiredSkills: false,
      computedAt: '2026-11-20T10:00:00Z',
      required,
      preferred,
      requirements: [],
    }
  }

  it('CA-F3-02-11 devuelve required y después preferred', () => {
    expect(fitSummarySegments(fitWith({ covered: 2, total: 2 }, { covered: 0, total: 1 }))).toEqual([
      { kind: 'required', key: 'fit.requiredSummary', covered: 2, total: 2 },
      { kind: 'preferred', key: 'fit.preferredSummary', covered: 0, total: 1 },
    ])
  })

  it('CA-F3-02-11 omite preferred cuando preferred.total = 0', () => {
    expect(fitSummarySegments(fitWith({ covered: 1, total: 2 }, { covered: 0, total: 0 }))).toEqual([
      { kind: 'required', key: 'fit.requiredSummary', covered: 1, total: 2 },
    ])
  })

  it('no muta la entrada', () => {
    const fit = Object.freeze(
      fitWith(Object.freeze({ covered: 2, total: 2 }), Object.freeze({ covered: 0, total: 1 })),
    )
    const snapshot = structuredClone(fit)

    fitSummarySegments(fit)

    expect(fit).toEqual(snapshot)
  })
})
