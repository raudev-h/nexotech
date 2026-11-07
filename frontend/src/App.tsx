import { ApiStatus } from './components/ApiStatus'

function App() {
  return (
    <main className="min-h-screen flex flex-col items-center justify-center gap-8 bg-slate-900">
      <h1 className="text-5xl font-bold text-blue-400">NEXOTECH</h1>
      <ApiStatus />
    </main>
  )
}

export default App