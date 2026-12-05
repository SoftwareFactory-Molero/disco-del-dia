import { useState, useEffect } from 'react'
import { motion, AnimatePresence } from 'framer-motion'

const API = '/api'

interface Disco {
  id: number
  titulo: string
  anio: number
  artista: string
  genero: string
  sello: string
  cover_url: string
  canciones: { name: string; duration_ms: number }[]
  contexto_historico: string
  spotify_url: string
}

interface DayEntry {
  fecha: string
  es_hoy: boolean
  es_pasado: boolean
  escuchado: number
  randomize_count: number
  disc_id?: number
  disc?: Disco
}

export default function Dashboard() {
  const [status, setStatus] = useState('')
  const [importing, setImporting] = useState(false)
  const [generating, setGenerating] = useState(false)
  const [weekData, setWeekData] = useState<DayEntry[]>([])
  const [selectedDisc, setSelectedDisc] = useState<Disco | null>(null)
  const [randomizing, setRandomizing] = useState<string | null>(null)
  const [listening, setListening] = useState<string | null>(null)
  const [artistsCount, setArtistsCount] = useState(0)

  useEffect(() => {
    loadWeek()
  }, [])

  const loadWeek = async () => {
    try {
      const res = await fetch(`${API}/calendar/week`)
      const data = await res.json()

      const weekWithDiscs = await Promise.all(
        data.map(async (entry: DayEntry) => {
          if (entry.disc_id) {
            const discRes = await fetch(`${API}/calendar/disc/${entry.disc_id}`)
            const disc = await discRes.json()
            return { ...entry, disc }
          }
          return entry
        })
      )
      setWeekData(weekWithDiscs)
    } catch (e: any) {
      console.error('Failed to load week:', e)
    }
  }

  const handleImport = async () => {
    setImporting(true)
    try {
      const res = await fetch(`${API}/spotify/import`, { method: 'POST' })
      const data = await res.json()
      setStatus(`✅ ${data.message}`)
      if (data.artists_count) setArtistsCount(data.artists_count)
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
      loadWeek()
    } catch (e: any) {
      setStatus(`❌ Error: ${e.message}`)
    }
    setGenerating(false)
  }

  const handleRandomize = async (fecha: string) => {
    setRandomizing(fecha)
    try {
      const res = await fetch(`${API}/calendar/${fecha}/randomize`, { method: 'PUT' })
      const data = await res.json()
      setStatus(`✅ Disco cambiado: ${data.new_disc_title} (${data.randomize_remaining} intento${data.randomize_remaining !== 1 ? 's' : 'o'} restante${data.randomize_remaining !== 1 ? 's' : ''})`)
      loadWeek()
    } catch (e: any) {
      const message = e instanceof Error ? e.message : 'Error al randomizar'
      setStatus(`❌ ${message}`)
    }
    setRandomizing(null)
  }

  const handleListen = async (fecha: string) => {
    setListening(fecha)
    try {
      await fetch(`${API}/calendar/${fecha}/listen`, { method: 'PUT' })
      setStatus(`✅ ¡Marcado como escuchado!`)
      loadWeek()
    } catch (e: any) {
      setStatus(`❌ Error`)
    }
    setListening(null)
  }

  return (
    <div className="min-h-screen bg-[#121212] px-4 py-8">
      <div className="max-w-4xl mx-auto">
        <header className="flex items-center justify-between mb-8">
          <div>
            <h1 className="text-2xl font-bold text-white">🎵 Disco del Día</h1>
            <p className="text-[#B3B3B3] text-sm mt-1">Tu calendario de descubrimiento musical</p>
          </div>
          <div className="text-sm text-[#B3B3B3]">v0.3</div>
        </header>

        {/* Status */}
        <AnimatePresence>
          {status && (
            <motion.div
              initial={{ opacity: 0, y: -10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -10 }}
              className={`mb-6 p-4 rounded-xl text-sm ${status.startsWith('✅') ? 'bg-green-900/30 text-green-400 border border-green-800' : 'bg-red-900/30 text-red-400 border border-red-800'}`}
            >
              {status}
            </motion.div>
          )}
        </AnimatePresence>

        {/* Actions */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-8">
          <div className="bg-[#181818] rounded-2xl p-6 border border-[#282828]">
            <h2 className="text-lg font-semibold mb-2 text-white">1️⃣ Importar Artistas</h2>
            <p className="text-[#B3B3B3] text-sm mb-4">
              {artistsCount > 0 ? `${artistsCount} artistas importados` : 'Trae tus artistas seguidos y top de Spotify.'}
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
              Crea los 7 discos recomendados para esta semana con algoritmo de scoring.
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

        {/* Calendar */}
        <div className="bg-[#181818] rounded-2xl p-6 border border-[#282828]">
          <h2 className="text-xl font-semibold mb-4 text-white">📅 Calendario Semanal</h2>

          <div className="space-y-3">
            {weekData.map((entry) => (
              <div
                key={entry.fecha}
                className={`rounded-xl p-4 transition-colors ${
                  entry.escuchado ? 'bg-green-900/20 border border-green-800/50' :
                  entry.es_hoy ? 'bg-[#1DB954]/10 border border-[#1DB954]/50' :
                  'bg-[#282828] border border-[#383838]'
                }`}
              >
                <div className="flex items-center gap-4">
                  {/* Date */}
                  <div className="text-center min-w-[60px]">
                    <div className="text-[#B3B3B3] text-xs">{new Date(entry.fecha).toLocaleDateString('es-ES', { weekday: 'short' })}</div>
                    <div className="text-white text-xl font-bold">{new Date(entry.fecha).getDate()}</div>
                  </div>

                  {/* Disc info */}
                  <div className="flex-1 flex items-center gap-3" onClick={() => entry.disc && setSelectedDisc(entry.disc)}>
                    {entry.disc ? (
                      <>
                        <img
                          src={entry.disc.cover_url}
                          alt={entry.disc.titulo}
                          className="w-12 h-12 rounded object-cover"
                          onError={(e) => { (e.target as HTMLImageElement).src = 'https://via.placeholder.com/48' }}
                        />
                        <div className="flex-1 min-w-0">
                          <div className="text-white font-medium truncate">{entry.disc.titulo}</div>
                          <div className="text-[#B3B3B3] text-sm">{entry.disc.artista} • {entry.disc.anio}</div>
                        </div>
                        {entry.disc.spotify_url && (
                          <a
                            href={entry.disc.spotify_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="text-[#1DB954] text-sm hover:underline"
                          >
                            ▶ Spotify
                          </a>
                        )}
                      </>
                    ) : (
                      <div className="text-[#B3B3B3] text-sm">Sin asignar</div>
                    )}
                  </div>

                  {/* Actions */}
                  <div className="flex items-center gap-2">
                    {entry.escuchado ? (
                      <span className="text-green-400 text-sm">✅ Escuchado</span>
                    ) : (
                      <>
                        <button
                          onClick={() => handleRandomize(entry.fecha)}
                          disabled={randomizing === entry.fecha || entry.randomize_count >= 2}
                          className="text-xs bg-[#282828] hover:bg-[#383838] text-white px-3 py-2 rounded-lg transition-colors disabled:opacity-30"
                          title={`Cambiar disco (${entry.randomize_count}/2 usados)`}
                        >
                          🎲 {entry.randomize_count < 2 ? `${2 - entry.randomize_count}x` : '❌'}
                        </button>
                        <button
                          onClick={() => handleListen(entry.fecha)}
                          disabled={listening === entry.fecha}
                          className="text-xs bg-[#1DB954] hover:bg-[#1ed760] text-white px-3 py-2 rounded-lg transition-colors disabled:opacity-50"
                        >
                          ✓ Listo
                        </button>
                      </>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>

          {weekData.length === 0 && (
            <div className="text-center py-12">
              <div className="text-4xl mb-4">🎵</div>
              <p className="text-[#B3B3B3]">Importa artistas y genera una semana para ver tu calendario</p>
            </div>
          )}
        </div>

        {/* Disc Detail Modal */}
        <AnimatePresence>
          {selectedDisc && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="fixed inset-0 bg-black/80 backdrop-blur-sm z-50 flex items-center justify-center p-4"
              onClick={() => setSelectedDisc(null)}
            >
              <motion.div
                initial={{ scale: 0.9, opacity: 0 }}
                animate={{ scale: 1, opacity: 1 }}
                exit={{ scale: 0.9, opacity: 0 }}
                className="bg-[#181818] rounded-2xl max-w-2xl w-full max-h-[90vh] overflow-y-auto border border-[#282828]"
                onClick={(e) => e.stopPropagation()}
              >
                {/* Header */}
                <div className="relative p-6 pb-0">
                  <button
                    onClick={() => setSelectedDisc(null)}
                    className="absolute top-4 right-4 text-[#B3B3B3] hover:text-white text-2xl"
                  >
                    ✕
                  </button>
                  <div className="flex gap-4">
                    <img
                      src={selectedDisc.cover_url}
                      alt={selectedDisc.titulo}
                      className="w-32 h-32 rounded-lg object-cover shadow-2xl"
                      onError={(e) => { (e.target as HTMLImageElement).src = 'https://via.placeholder.com/128' }}
                    />
                    <div className="flex-1">
                      <h2 className="text-2xl font-bold text-white mb-1">{selectedDisc.titulo}</h2>
                      <p className="text-[#1DB954] text-lg">{selectedDisc.artista}</p>
                      <div className="text-[#B3B3B3] text-sm mt-2">
                        {selectedDisc.anio} • {selectedDisc.genero}
                        {selectedDisc.sello && ` • ${selectedDisc.sello}`}
                      </div>
                    </div>
                  </div>
                </div>

                {/* Context */}
                {selectedDisc.contexto_historico && (
                  <div className="p-6 pt-4">
                    <h3 className="text-sm font-semibold text-[#B3B3B3] uppercase tracking-wide mb-2">📖 Contexto</h3>
                    <p className="text-white text-sm leading-relaxed">{selectedDisc.contexto_historico}</p>
                  </div>
                )}

                {/* Tracks */}
                {selectedDisc.canciones.length > 0 && (
                  <div className="px-6 pb-6">
                    <h3 className="text-sm font-semibold text-[#B3B3B3] uppercase tracking-wide mb-3">🎶 Canciones</h3>
                    <div className="space-y-2">
                      {selectedDisc.canciones.map((cancion, idx) => (
                        <div key={idx} className="flex items-center gap-3 text-sm">
                          <span className="text-[#B3B3B3] w-6">{idx + 1}</span>
                          <span className="text-white flex-1">{cancion.name}</span>
                          {cancion.duration_ms && (
                            <span className="text-[#B3B3B3] text-xs">
                              {Math.floor(cancion.duration_ms / 60)}:{String(Math.floor((cancion.duration_ms % 60) / 1000)).padStart(2, '0')}
                            </span>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Footer */}
                {selectedDisc.spotify_url && (
                  <div className="p-6 pt-0">
                    <a
                      href={selectedDisc.spotify_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="w-full bg-[#1DB954] hover:bg-[#1ed760] text-white font-bold py-3 px-4 rounded-lg text-center transition-colors block"
                    >
                      ▶ Escuchar en Spotify
                    </a>
                  </div>
                )}
              </motion.div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  )
}
