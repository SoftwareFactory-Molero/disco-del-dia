import { motion } from 'framer-motion'
import { useEffect, useState } from 'react'

export default function Landing() {
  const [oauthError, setOauthError] = useState('')
  const [oauthDesc, setOauthDesc] = useState('')

  useEffect(() => {
    const params = new URLSearchParams(window.location.search)
    const error = params.get('oauth_error')
    const desc = params.get('oauth_desc')
    if (error) {
      setOauthError(error)
      setOauthDesc(desc || '')
      window.history.replaceState({}, '', '/')
    }
  }, [])

  return (
    <div className="min-h-screen flex flex-col items-center justify-center bg-[#121212] px-4">
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5 }}
        className="text-center max-w-md"
      >
        <div className="text-6xl mb-6">🎵</div>
        <h1 className="text-4xl font-bold mb-2 text-white">
          Disco del Día
        </h1>
        <p className="text-lg text-[#B3B3B3] mb-8">
          Descubre un disco nuevo cada día
          <br />
          de tu lista de Spotify.
        </p>

        {oauthError && (
          <motion.div
            initial={{ opacity: 0, y: -10 }}
            animate={{ opacity: 1, y: 0 }}
            className="mb-6 bg-red-900/40 border border-red-700 rounded-xl p-4 text-left text-sm"
          >
            <p className="text-red-400 font-bold mb-1">⚠️ Error de conexión con Spotify</p>
            <p className="text-[#B3B3B3] text-xs mb-1">Error: <span className="text-white font-mono">{oauthError}</span></p>
            {oauthDesc && (
              <p className="text-[#B3B3B3] text-xs break-all">{oauthDesc}</p>
            )}
            <p className="text-[#B3B3B3] text-xs mt-3">
              <strong>Solución:</strong> Ve a{' '}
              <a href="https://developer.spotify.com/dashboard" target="_blank" rel="noopener noreferrer"
                className="text-[#1DB954] underline">
                Spotify Developer Dashboard
              </a>{' '}
              → tu app → Editar Settings → Redirect URIs → añade{' '}
              <code className="bg-black/30 px-1 py-0.5 rounded text-white text-[10px]">
                https://aod.molero.org/api/auth/callback
              </code>
            </p>
          </motion.div>
        )}

        <a
          href="/api/auth/login"
          className="bg-[#1DB954] hover:bg-[#1ed760] text-white font-bold py-4 px-8 rounded-full text-lg transition-colors shadow-lg shadow-green-900/30 inline-block"
        >
          🎧 Conectar con Spotify
        </a>

        <p className="mt-6 text-sm text-[#B3B3B3]">
          Importará tus artistas favoritos y te recomendará un disco cada día
        </p>
      </motion.div>

      <div className="absolute bottom-6 text-xs text-[#B3B3B3]">
        v0.11 · Made with ❤️
      </div>
    </div>
  )
}
