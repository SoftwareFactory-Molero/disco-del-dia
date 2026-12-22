import { useEffect, useState } from 'react'

export default function Landing() {
  const [error, setError] = useState('')

  useEffect(() => {
    const params = new URLSearchParams(window.location.search)
    const code = params.get('oauth_error')
    if (code) {
      setError([code, params.get('oauth_desc')].filter(Boolean).join(': '))
      window.history.replaceState({}, '', '/')
    }
  }, [])

  return (
    <div className="min-h-screen flex flex-col items-center justify-center px-6 text-center bg-gradient-to-b from-[#1a3d29] to-spotify-dark">
      <div className="w-20 h-20 rounded-full bg-spotify-green text-black text-4xl flex items-center justify-center mb-8">♪</div>
      <h1 className="text-4xl md:text-6xl font-black tracking-tight">Disco del Día</h1>
      <p className="text-spotify-text mt-4 mb-10 max-w-sm">Un disco cada día, elegido entre tus artistas de Spotify, con todo lo que conviene saber antes de darle al play.</p>
      {error && (
        <p role="alert" className="mb-6 max-w-sm rounded-lg bg-red-900/50 p-4 text-sm break-words">No se pudo conectar con Spotify ({error})</p>
      )}
      <a href="/api/auth/login" className="btn-primary !px-8 !py-4">Conectar con Spotify</a>
    </div>
  )
}
