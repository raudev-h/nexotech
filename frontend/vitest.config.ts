import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    restoreMocks: true,
    // Node ≥ 25 trae su propio `localStorage` y avisa (ExperimentalWarning) en
    // cuanto algo lo toca sin `--localstorage-file`. Los tests usan el de jsdom,
    // así que se apaga el de Node: la salida queda sin avisos (T-FE-26.01).
    poolOptions: {
      forks: { execArgv: ['--no-experimental-webstorage'] },
    },
  },
})
