import { motion } from 'framer-motion'

export default function Landing() {
  const handleSpotifyLogin = () => {
    window.location.href = `/api/auth/spotify/login`
  }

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

        <motion.button
          whileHover={{ scale: 1.05 }}
          whileTap={{ scale: 0.95 }}
          onClick={handleSpotifyLogin}
          className="bg-[#1DB954] hover:bg-[#1ed760] text-white font-bold py-4 px-8 rounded-full text-lg transition-colors shadow-lg shadow-green-900/30"
        >
          🎧 Conectar con Spotify
        </motion.button>

        <p className="mt-6 text-sm text-[#B3B3B3]">
          Importará tus artistas favoritos y te recomendará un disco cada día
        </p>
      </motion.div>

      <div className="absolute bottom-6 text-xs text-[#B3B3B3]">
        v0.1.0 · Made with ❤️
      </div>
    </div>
  )
}
