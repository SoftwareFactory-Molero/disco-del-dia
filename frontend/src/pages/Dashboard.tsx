import { useState } from 'react'
import { motion } from 'framer-motion'

const API = '/api'

export default function Dashboard() {
  const [status, setStatus] = useState<string>('')
  const [importing, setImporting] = useState(false)
  const [generating, setGenerating] = useState(false)

  const handleImport = async () => {
    setImporting(true)
    try {
      const res = await fetch(`${API}/spotify/import`, { method: 'POST' })
      const data = await res.json()
      setStatus(`✅ ${data.message}`)
    } catch (e: any) {
      setStatus(`❌ Error: ${e.message}`)
    }
    setImporting(false)
  }

  const handleGenerate = async () => {
    setGenerating(true)
    try {
      const res = await fetch(`${API}/calendar/generate-week`, { method: 'POST' })
      const data = await res.json()
      setStatus(`✅ ${data.message}`)
    } catch (e: any) {
      setStatus(`❌ Error: ${e.message}`)
    }
    setGenerating(false)
  }

  return (
    <div className="min-h-screen bg-[#121212] px-4 py-8">
      <div className="max-w-4xl mx-auto">
        <header className="flex items-center justify-between mb-8">
          <h1 className="text-2xl font-bold text-white">🎵 Disco del Día</h1>
          <div className="text-sm text-[#B3B3B3]">Dashboard v0.2</div>
        </header>

        {/* Status */}
        {status && (
          <motion.div
            initial={{ opacity: 0, y: -10 }}
            animate={{ opacity: 1, y: 0 }}
            className={`mb-6 p-4 rounded-xl text-sm ${status.startsWith('✅') ? 'bg-green-900/30 text-green-400 border border-green-800' : 'bg-red-900/30 text-red-400 border border-red-800'}`}
          >
            {status}
          </motion.div>
        )}

        {/* Actions */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-8">
          <div className="bg-[#181818] rounded-2xl p-6 border border-[#282828]">
            <h2 className="text-lg font-semibold mb-2 text-white">1️⃣ Importar Artistas</h2>
            <p className="text-[#B3B3B3] text-sm mb-4">
              Trae tus artistas seguidos y top de Spotify.
            </p>
            <button
              onClick={handleImport}
              disabled={importing}
              className="w-full bg-[#1DB954] hover:bg-[#1ed760] disabled:opacity-50 text-white font-bold py-3 px-4 rounded-lg transition-colors"
            >
              {importing ? '⏳ Importando...' : '🎧 Importar Artistas'}
            </button>
          </div>

          <div className="bg-[#181818] rounded-2xl p-6 border border-[#282828]">
            <h2 className="text-lg font-semibold mb-2 text-white">2️⃣ Generar Semana</h2>
            <p className="text-[#B3B3B3] text-sm mb-4">
              Crea los 7 discos recomendados para esta semana.
            </p>
            <button
              onClick={handleGenerate}
              disabled={generating}
              className="w-full bg-purple-600 hover:bg-purple-700 disabled:opacity-50 text-white font-bold py-3 px-4 rounded-lg transition-colors"
            >
              {generating ? '⏳ Generando...' : '📅 Generar 7 Discos'}
            </button>
          </div>
        </div>

        {/* Calendar placeholder */}
        <div className="bg-[#181818] rounded-2xl p-8 border border-[#282828]">
          <h2 className="text-xl font-semibold mb-4 text-white">📅 Calendario Semanal</h2>
          <div className="grid grid-cols-7 gap-2 text-center">
            {['Lun', 'Mar', 'Mie', 'Jue', 'Vie', 'Sab', 'Dom'].map((day) => (
              <div key={day} className="bg-[#282828] rounded-lg p-3 text-sm text-[#B3B3B3]">
                {day}
              </div>
            ))}
          </div>
          <p className="text-[#B3B3B3] text-sm mt-4 text-center">
            Los discos aparecerán aquí tras generar la semana.
          </p>
        </div>
      </div>
    </div>
  )
}
