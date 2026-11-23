export type CopyFeedback = 'copied' | 'manual'

export async function copyWithFallback(value: string): Promise<CopyFeedback> {
  try {
    await navigator.clipboard.writeText(value)
    return 'copied'
  } catch {
    return 'manual'
  }
}
