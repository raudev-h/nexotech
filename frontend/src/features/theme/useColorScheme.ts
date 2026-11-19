import { useCallback, useEffect, useState } from 'react'
import {
  applyPreference,
  COLOR_SCHEME_STORAGE_KEY,
  isStoredScheme,
  onSystemSchemeChange,
  readPreference,
  systemScheme,
  writePreference,
  type ColorSchemePreference,
  type ResolvedColorScheme,
} from './colorScheme'

export interface ColorSchemeState {
  preference: ColorSchemePreference
  /** Esquema actual del sistema, para mostrarlo en la opción «Sistema». */
  system: ResolvedColorScheme
  setPreference: (preference: ColorSchemePreference) => void
}

export function useColorScheme(): ColorSchemeState {
  const [preference, setPreferenceState] = useState<ColorSchemePreference>(readPreference)
  const [system, setSystem] = useState<ResolvedColorScheme>(systemScheme)

  // El <meta> refleja siempre la preferencia actual.
  useEffect(() => {
    applyPreference(preference)
  }, [preference])

  // El sistema puede cambiar en cualquier momento (p. ej. por la hora del día).
  useEffect(() => onSystemSchemeChange(setSystem), [])

  // Otra pestaña puede cambiar la preferencia.
  useEffect(() => {
    const handleStorage = (event: StorageEvent) => {
      if (event.key !== COLOR_SCHEME_STORAGE_KEY) return
      setPreferenceState(isStoredScheme(event.newValue) ? event.newValue : 'system')
    }
    window.addEventListener('storage', handleStorage)
    return () => window.removeEventListener('storage', handleStorage)
  }, [])

  const setPreference = useCallback((next: ColorSchemePreference) => {
    writePreference(next)
    setPreferenceState(next)
  }, [])

  return { preference, system, setPreference }
}
