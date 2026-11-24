import { act, renderHook } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { AnalysisStatus } from './analysisLabels'
import { useAnalysisPolling } from './useAnalysisPolling'

describe('useAnalysisPolling (T-FE-30, CA-F1-04-07)', () => {
  beforeEach(() => {
    vi.useFakeTimers()
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it('llama cada 5 s en pending y running, y para en completed', () => {
    const onPoll = vi.fn()
    const { rerender, result } = renderHook(
      ({ status }: { status: AnalysisStatus }) => useAnalysisPolling({ status, onPoll }),
      { initialProps: { status: 'pending' as AnalysisStatus } },
    )

    expect(result.current).toBe('active')
    act(() => vi.advanceTimersByTime(5_000))
    expect(onPoll).toHaveBeenCalledTimes(1)

    rerender({ status: 'running' })
    act(() => vi.advanceTimersByTime(5_000))
    expect(onPoll).toHaveBeenCalledTimes(2)

    rerender({ status: 'completed' })
    expect(result.current).toBe('stopped')
    act(() => vi.advanceTimersByTime(20_000))
    expect(onPoll).toHaveBeenCalledTimes(2)
  })

  it.each(['completed', 'failed'] as const)('para en %s sin más llamadas', (status) => {
    const onPoll = vi.fn()
    const { result } = renderHook(() => useAnalysisPolling({ status, onPoll }))

    expect(result.current).toBe('stopped')
    act(() => vi.advanceTimersByTime(20_000))
    expect(onPoll).not.toHaveBeenCalled()
  })

  it('corta a los 2 minutos desde el montaje y deja de llamar', () => {
    const onPoll = vi.fn()
    const { rerender, result } = renderHook(
      ({ status }: { status: AnalysisStatus }) => useAnalysisPolling({ status, onPoll }),
      { initialProps: { status: 'pending' as AnalysisStatus } },
    )

    act(() => vi.advanceTimersByTime(119_000))
    expect(result.current).toBe('active')
    rerender({ status: 'running' })

    act(() => vi.advanceTimersByTime(1_000))
    expect(result.current).toBe('timedOut')
    const callsAtTimeout = onPoll.mock.calls.length

    act(() => vi.advanceTimersByTime(15_000))
    expect(onPoll).toHaveBeenCalledTimes(callsAtTimeout)
  })

  it('no llama nunca en not_applicable', () => {
    const onPoll = vi.fn()
    const { result } = renderHook(() => useAnalysisPolling({ status: 'not_applicable', onPoll }))

    expect(result.current).toBe('stopped')
    act(() => vi.advanceTimersByTime(20_000))
    expect(onPoll).not.toHaveBeenCalled()
  })
})
