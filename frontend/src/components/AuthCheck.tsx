import { useEffect, useState } from 'react'
import Dashboard from '../pages/Dashboard'

const API = '/api'

export default function AuthCheck() {
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let cancelled = false

    fetch(`${API}/auth/status`, { credentials: 'include' })
      .then(res => res.json())
      .then(data => {
        if (cancelled) return
        if (!data.authenticated) {
          // Redirect to Spotify OAuth login
          window.location.href = `${API}/auth/login`
        } else {
          setLoading(false)
        }
      })
      .catch(() => {
        if (cancelled) return
        // If fetch fails (network/server down), redirect to login
        window.location.href = `${API}/auth/login`
      })

    return () => { cancelled = true }
  }, [])

  if (loading) {
    return (
      <div className="min-h-screen bg-[#121212] flex items-center justify-center">
        <div className="text-center">
          <span className="text-4xl block mb-3">🎵</span>
          <p className="text-[#B3B3B3] text-sm">Cargando Disco del Día...</p>
        </div>
      </div>
    )
  }

  return <Dashboard />
}
