import { useEffect, useRef, useState } from 'react'
import type { AnalysisStatus } from './analysisLabels'

export type AnalysisPollingState = 'active' | 'stopped' | 'timedOut'

export interface AnalysisPollingOptions {
  status: AnalysisStatus
  onPoll: () => void
  intervalMs?: number
  timeoutMs?: number
}

const DEFAULT_INTERVAL_MS = 5_000
const DEFAULT_TIMEOUT_MS = 120_000

export function useAnalysisPolling({
  status,
  onPoll,
  intervalMs = DEFAULT_INTERVAL_MS,
  timeoutMs = DEFAULT_TIMEOUT_MS,
}: AnalysisPollingOptions): AnalysisPollingState {
  const terminal = status === 'completed' || status === 'failed' || status === 'not_applicable'
  const [timedOut, setTimedOut] = useState(false)
  const onPollRef = useRef(onPoll)
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null)
  const timeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const timedOutRef = useRef(false)

  useEffect(() => {
    onPollRef.current = onPoll
  }, [onPoll])

  useEffect(() => {
    if (terminal || timedOutRef.current) {
      if (intervalRef.current !== null) {
        clearInterval(intervalRef.current)
        intervalRef.current = null
      }
      if (timeoutRef.current !== null) {
        clearTimeout(timeoutRef.current)
        timeoutRef.current = null
      }
      return
    }

    if (timeoutRef.current === null) {
      timeoutRef.current = setTimeout(() => {
        timedOutRef.current = true
        if (intervalRef.current !== null) {
          clearInterval(intervalRef.current)
          intervalRef.current = null
        }
        timeoutRef.current = null
        setTimedOut(true)
      }, timeoutMs)
    }

    if (intervalRef.current === null) {
      intervalRef.current = setInterval(() => onPollRef.current(), intervalMs)
    }

    return () => {
      if (intervalRef.current !== null) {
        clearInterval(intervalRef.current)
        intervalRef.current = null
      }
    }
  }, [terminal, intervalMs, timeoutMs])

  useEffect(
    () => () => {
      if (intervalRef.current !== null) {
        clearInterval(intervalRef.current)
      }
      if (timeoutRef.current !== null) {
        clearTimeout(timeoutRef.current)
      }
    },
    [],
  )

  return terminal ? 'stopped' : timedOut ? 'timedOut' : 'active'
}
