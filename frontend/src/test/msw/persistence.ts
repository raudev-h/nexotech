import { exportMockDatabase, importMockDatabase } from './state'

export const MOCK_DB_STORAGE_KEY = 'nexotech.mockDb'

/**
 * El mock vive en memoria y una recarga lo devuelve a los datos de ejemplo.
 * En el navegador se guarda en `sessionStorage` para que los cambios del panel
 * (por ejemplo, publicar) se vean al abrir la landing escribiendo la URL.
 */
export function saveMockDatabase(storage: Storage): void {
  try {
    storage.setItem(MOCK_DB_STORAGE_KEY, JSON.stringify(exportMockDatabase()))
  } catch {
    // Sin almacenamiento disponible, el mock sigue funcionando solo en memoria.
  }
}

export function loadMockDatabase(storage: Storage): boolean {
  try {
    const raw = storage.getItem(MOCK_DB_STORAGE_KEY)
    return raw ? importMockDatabase(JSON.parse(raw)) : false
  } catch {
    return false
  }
}
