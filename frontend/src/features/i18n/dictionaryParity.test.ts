import { describe, expect, it } from 'vitest'
import en from '../../locales/en.json'
import es from '../../locales/es.json'
import { findParityIssues, translate, type LocaleDictionaries, type TranslationKey } from './i18n'

const dictionaries: LocaleDictionaries = { es, en }

function copyDictionaries(): LocaleDictionaries {
  return structuredClone(dictionaries)
}

describe('paridad de diccionarios (CA-10-05)', () => {
  it('todas las claves existen en los dos idiomas y no están vacías', () => {
    expect(findParityIssues(dictionaries)).toEqual([])
  })

  it('falla si falta una clave en un idioma', () => {
    const broken = copyDictionaries()
    delete (broken.en.auth as Record<string, unknown>).submit

    expect(findParityIssues(broken)).toContain('en: falta auth.submit')
  })

  it('falla si una clave está vacía', () => {
    const broken = copyDictionaries()
    ;(broken.es.common as Record<string, unknown>).appName = '   '

    expect(findParityIssues(broken)).toContain('es: vacía common.appName')
  })

  it('falla si un idioma tiene una clave que no existe en el otro', () => {
    const broken = copyDictionaries()
    ;(broken.en.common as Record<string, unknown>).extraKey = 'Extra'

    expect(findParityIssues(broken)).toContain('en: sobra common.extraKey')
  })
})

describe('textos de F1 (T-FE-27)', () => {
  const NAMESPACES = ['verifiedProfile', 'ownershipVerification', 'analysis'] as const
  const REQUIRED_KEYS = [
    'verifiedProfile.noEvidence',
    'verifiedProfile.dependsOnUnverified',
    'ownershipVerification.status.notVerified',
    'ownershipVerification.check.verified',
    'ownershipVerification.check.code_not_found',
    'ownershipVerification.check.user_not_found',
    'ownershipVerification.check.unavailable',
    'analysis.status.pending',
    'analysis.status.running',
    'analysis.status.completed',
    'analysis.status.failed',
    'analysis.status.not_applicable',
    'analysis.error.no_public_repos',
    'analysis.error.rate_limited',
    'analysis.error.network_error',
    'analysis.error.unexpected_error',
    'errors.analysisNotRelaunchable',
    'errors.applicationHasNoAccounts',
    'errors.tooManyOwnershipChecks',
  ] as const

  it('los dos idiomas incluyen los tres espacios nuevos con claves', () => {
    for (const locale of ['es', 'en'] as const) {
      for (const namespace of NAMESPACES) {
        const section = dictionaries[locale][namespace] as Record<string, unknown>
        expect(Object.keys(section).length).toBeGreaterThan(0)
      }
    }
  })

  it.each(REQUIRED_KEYS)('%s existe con texto en los dos idiomas', (key) => {
    for (const locale of ['es', 'en'] as const) {
      const text = translate(locale, key as TranslationKey)
      expect(text).not.toBe(key)
      expect(text.trim()).not.toBe('')
    }
  })
})

const FIT_KEYS = [
  'scoreColumn',
  'coversRequired',
  'sortBestFit',
  'sortNewest',
  'onlyCovering',
  'requiredSummary',
  'preferredSummary',
  'statusMet',
  'statusPartial',
  'statusDeclared',
  'statusNoEvidence',
  'provisionalScoreNotice',
  'analysisFailedScoreNotice',
  'unverifiedEvidenceNotice',
  'evidenceTruncated',
  'computedAt',
  'notComputed',
  'emptyState',
  'emptyFilteredState',
  'errorState',
  'retry',
] as const
const PLURAL_KEYS = ['requiredSummary', 'preferredSummary'] as const
const FORBIDDEN =
  /no sabe|no tiene|no conoce|no domina|doesn't know|does not know|doesn't have|does not have|lacks/i

function fitValues(section: unknown): string[] {
  if (typeof section === 'string') {
    return [section]
  }
  if (typeof section === 'object' && section !== null) {
    return Object.values(section).flatMap(fitValues)
  }
  return []
}

/** Problemas de las claves `fit.*`: ausentes, vacías o con palabras prohibidas (constitución IV). */
function findFitIssues(checked: LocaleDictionaries): string[] {
  const issues: string[] = []
  for (const [locale, dictionary] of Object.entries(checked)) {
    const fit = (dictionary.fit ?? {}) as Record<string, unknown>
    for (const key of FIT_KEYS) {
      const values = fitValues(fit[key])
      if (values.length === 0 || values.some((value) => !value.trim())) {
        issues.push(`${locale}: falta fit.${key}`)
      }
    }
    for (const [key, value] of Object.entries(fit)) {
      for (const text of fitValues(value)) {
        if (FORBIDDEN.test(text)) {
          issues.push(`${locale}: prohibido fit.${key} "${text}"`)
        }
      }
    }
  }
  return issues
}

describe('claves fit.* (T-FE-67)', () => {
  it('las 21 claves existen en los dos idiomas y no hay ninguna de más', () => {
    for (const locale of ['es', 'en'] as const) {
      expect(Object.keys(dictionaries[locale].fit as Record<string, unknown>).sort()).toEqual(
        [...FIT_KEYS].sort(),
      )
    }
  })

  it.each(PLURAL_KEYS)('fit.%s tiene one y other con {{covered}} y {{total}}', (key) => {
    for (const locale of ['es', 'en'] as const) {
      const entry = (dictionaries[locale].fit as Record<string, Record<string, string>>)[key]
      expect(Object.keys(entry).sort()).toEqual(['one', 'other'])
      for (const text of Object.values(entry)) {
        expect(text).toContain('{{covered}}')
        expect(text).toContain('{{total}}')
      }
    }
  })

  it('fit.computedAt lleva {{date}} y fit.evidenceTruncated lleva {{count}}', () => {
    for (const locale of ['es', 'en'] as const) {
      expect(translate(locale, 'fit.computedAt')).toContain('{{date}}')
      expect(translate(locale, 'fit.evidenceTruncated')).toContain('{{count}}')
    }
  })
})

describe('textos fit.* sin juicios sobre el candidato', () => {
  it('CA-F3-02-10 todas las claves fit.* existen y ninguna usa palabras prohibidas', () => {
    expect(findFitIssues(dictionaries)).toEqual([])
  })

  it('CA-F3-02-10 falla si falta una clave en un idioma', () => {
    const broken = copyDictionaries()
    delete (broken.en.fit as Record<string, unknown>).retry

    expect(findFitIssues(broken)).toContain('en: falta fit.retry')
  })

  it('CA-F3-02-10 falla si un texto dice "no tiene", sin distinguir mayúsculas', () => {
    const broken = copyDictionaries()
    ;(broken.es.fit as Record<string, unknown>).statusNoEvidence = 'NO TIENE la habilidad'
    ;(broken.en.fit as Record<string, Record<string, string>>).requiredSummary.one = 'Lacks it'

    const issues = findFitIssues(broken)
    expect(issues).toContain('es: prohibido fit.statusNoEvidence "NO TIENE la habilidad"')
    expect(issues).toContain('en: prohibido fit.requiredSummary "Lacks it"')
  })
})

/** Claves `feedback.*` del panel (plan 005 §6). */
const FEEDBACK_KEYS = [
  'feedback.title',
  'feedback.draftHint',
  'feedback.generatedAt',
  'feedback.generationFailed',
  'feedback.notices.fallback.no_llm_configured',
  'feedback.notices.fallback.llm_error',
  'feedback.notices.fallback.llm_timeout',
  'feedback.notices.fallback.output_rejected',
  'feedback.notices.withoutAnalysis',
  'feedback.notices.learningPathShortened',
  'feedback.editorLabel',
  'feedback.counter',
  'feedback.issues.empty',
  'feedback.issues.tooLong',
  'feedback.issues.nullCharacter',
  'feedback.actions.generate',
  'feedback.actions.save',
  'feedback.actions.saving',
  'feedback.actions.publish',
  'feedback.actions.publishing',
  'feedback.actions.regenerate',
  'feedback.actions.generating',
  'feedback.publishDialog.title',
  'feedback.publishDialog.description',
  'feedback.publishDialog.irreversible',
  'feedback.publishDialog.confirm',
  'feedback.discardEditsDialog.title',
  'feedback.discardEditsDialog.description',
  'feedback.discardEditsDialog.confirm',
  'feedback.saved',
  'feedback.published',
  'feedback.regenerated',
  'feedback.publishedOn',
  'feedback.publishedReadOnly',
  'feedback.overdueBadge',
] as const

/** Claves `tracking.feedback.*` del seguimiento del candidato. */
const TRACKING_FEEDBACK_KEYS = ['tracking.feedback.title', 'tracking.feedback.publishedOn'] as const

const LOCALES = ['es', 'en'] as const

function text(locale: (typeof LOCALES)[number], key: string): string {
  return translate(locale, key as TranslationKey)
}

describe('claves feedback.* del panel (T-FE-105)', () => {
  it.each(FEEDBACK_KEYS)('CA-F6-T-01 %s existe con texto en los dos idiomas', (key) => {
    for (const locale of LOCALES) {
      const value = text(locale, key)
      expect(value).not.toBe(key)
      expect(value.trim()).not.toBe('')
    }
  })

  it('no hay claves feedback.* fuera de la tabla del plan §6', () => {
    for (const locale of LOCALES) {
      const keys = fitValuesWithPaths(dictionaries[locale].feedback, 'feedback')
      expect(keys.sort()).toEqual([...FEEDBACK_KEYS].sort())
    }
  })

  it('las plantillas llevan sus variables', () => {
    for (const locale of LOCALES) {
      expect(text(locale, 'feedback.generatedAt')).toContain('{{date}}')
      expect(text(locale, 'feedback.publishedOn')).toContain('{{date}}')
      expect(text(locale, 'feedback.counter')).toContain('{{count}}')
      expect(text(locale, 'feedback.counter')).toContain('{{max}}')
    }
  })

  it('cada texto se redacta en su idioma, no se copia', () => {
    for (const key of FEEDBACK_KEYS) {
      if (key === 'feedback.counter') {
        continue
      }
      expect(text('es', key), key).not.toBe(text('en', key))
    }
  })

  it('el aviso de output_rejected no dice qué regla falló (CA-F6-02-14)', () => {
    for (const locale of LOCALES) {
      expect(text(locale, 'feedback.notices.fallback.output_rejected')).not.toMatch(
        /url|enlace|link|habilidad|skill|json|longitud|length|caracteres|characters/i,
      )
    }
  })

  it('el diálogo de descarte anuncia que prepara el borrador (RF-F6-02.1)', () => {
    expect(text('es', 'recruiterApplications.rejectDialog.rejecting')).toBe(
      'Descartando y preparando el borrador…',
    )
    expect(text('en', 'recruiterApplications.rejectDialog.rejecting')).toMatch(/draft/i)
  })
})

describe('claves tracking.feedback.* del candidato (T-FE-106)', () => {
  it.each(TRACKING_FEEDBACK_KEYS)('RF-F6-T.1 %s existe con texto en los dos idiomas', (key) => {
    for (const locale of LOCALES) {
      const value = text(locale, key)
      expect(value).not.toBe(key)
      expect(value.trim()).not.toBe('')
    }
  })

  it('tracking.feedback.publishedOn lleva {{date}}', () => {
    for (const locale of LOCALES) {
      expect(text(locale, 'tracking.feedback.publishedOn')).toContain('{{date}}')
    }
  })

  it('la descripción de la etapa rejected remite a la retroalimentación de debajo (RF-F6-04.8)', () => {
    expect(text('es', 'tracking.stageDescriptions.rejected')).toMatch(/abajo/i)
    expect(text('es', 'tracking.stageDescriptions.rejected')).toMatch(/retroalimentación/i)
    expect(text('en', 'tracking.stageDescriptions.rejected')).toMatch(/below/i)
    expect(text('en', 'tracking.stageDescriptions.rejected')).toMatch(/feedback/i)
  })
})

/** Rutas completas de las hojas de una sección (`feedback.actions.save`…). */
function fitValuesWithPaths(section: unknown, prefix: string): string[] {
  if (typeof section === 'string') {
    return [prefix]
  }
  if (typeof section === 'object' && section !== null) {
    return Object.entries(section).flatMap(([key, value]) =>
      fitValuesWithPaths(value, `${prefix}.${key}`),
    )
  }
  return []
}

/** Textos con palabras prohibidas en `feedback.*` y `tracking.feedback.*` (constitución IV). */
function findFeedbackForbidden(checked: LocaleDictionaries): string[] {
  const issues: string[] = []
  for (const [locale, dictionary] of Object.entries(checked)) {
    const sections: [string, unknown][] = [
      ['feedback', dictionary.feedback],
      ['tracking.feedback', (dictionary.tracking as Record<string, unknown>).feedback],
    ]
    for (const [prefix, section] of sections) {
      for (const path of fitValuesWithPaths(section, prefix)) {
        const value = resolvePath(dictionary, path)
        if (FORBIDDEN.test(value)) {
          issues.push(`${locale}: prohibido ${path} "${value}"`)
        }
      }
    }
  }
  return issues
}

function resolvePath(dictionary: unknown, path: string): string {
  const value = path
    .split('.')
    .reduce<unknown>((node, part) => (node as Record<string, unknown> | undefined)?.[part], dictionary)
  return typeof value === 'string' ? value : ''
}

describe('textos de F6 sin juicios sobre el candidato (T-FE-107)', () => {
  it('CA-F6-T-01 ningún texto feedback.* ni tracking.feedback.* usa palabras prohibidas', () => {
    expect(findFeedbackForbidden(dictionaries)).toEqual([])
  })

  it('CA-F6-T-01 falla si una copia del diccionario dice "no sabe"', () => {
    const broken = copyDictionaries()
    ;(broken.es.feedback as Record<string, unknown>).draftHint = 'El candidato no sabe React'
    ;(
      (broken.en.tracking as Record<string, Record<string, string>>).feedback as Record<
        string,
        string
      >
    ).title = 'The candidate lacks experience'

    const issues = findFeedbackForbidden(broken)
    expect(issues).toContain('es: prohibido feedback.draftHint "El candidato no sabe React"')
    expect(issues.some((issue) => issue.startsWith('en: prohibido tracking.feedback.title'))).toBe(
      true,
    )
  })
})
