import { useEffect, useState } from 'react'
import type { TranslationKey } from '../features/i18n/i18n'
import { useTranslation } from '../features/i18n/useTranslation'
import { API_URL } from '../lib/api'

type Estado = 'cargando' | 'conectada' | 'caida'

const statusKeys: Record<Estado, TranslationKey> = {
  cargando: 'apiStatus.checking',
  conectada: 'apiStatus.connected',
  caida: 'apiStatus.down',
}

export function ApiStatus() {
  const { t } = useTranslation()
  const [estado, setEstado] = useState<Estado>('cargando')
  const [intento, setIntento] = useState(0)

  useEffect(() => {
    const controller = new AbortController()

    async function comprobar() {
      setEstado('cargando')
      try {
        const res = await fetch(`${API_URL}/health`, { signal: controller.signal })
        const esJson = res.headers.get('content-type')?.includes('application/json')
        if (!res.ok || !esJson) throw new Error(`Respuesta inesperada: ${res.status}`)
        const data: unknown = await res.json()
        const valido = typeof data === 'object' && data !== null && 'status' in data
        setEstado(valido ? 'conectada' : 'caida')
      } catch (err) {
        if (err instanceof DOMException && err.name === 'AbortError') return
        setEstado('caida')
      }
    }

    comprobar()
    return () => controller.abort()
  }, [intento])

  const estilos: Record<Estado, string> = {
    cargando: 'bg-slate-700 text-slate-200',
    conectada: 'bg-emerald-600 text-white',
    caida: 'bg-red-600 text-white',
  }

  return (
    <div className="flex flex-col items-center gap-4">
      <span className={`rounded-full px-6 py-2 text-lg font-semibold ${estilos[estado]}`}>
        {t(statusKeys[estado])}
      </span>
      <button
        onClick={() => setIntento((n) => n + 1)}
        className="rounded-lg border border-slate-500 px-4 py-2 text-slate-200 hover:bg-slate-800"
      >
        {t('apiStatus.recheck')}
      </button>
    </div>
  )
}