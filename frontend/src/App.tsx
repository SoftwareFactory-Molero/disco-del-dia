import { useEffect, useState, type ReactNode } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import Landing from './pages/Landing'
import Dashboard from './pages/Dashboard'

type Session = 'cargando' | 'dentro' | 'fuera'

/** Pregunta al servidor si hay sesión (la cookie es HttpOnly, el cliente no puede leerla). */
function useSession(): Session {
  const [session, setSession] = useState<Session>('cargando')

  useEffect(() => {
    let alive = true
    const check = () =>
      fetch('/api/auth/status', { credentials: 'include', cache: 'no-store' })
        .then(r => r.json())
        .then(d => alive && setSession(d.authenticated ? 'dentro' : 'fuera'))
        .catch(() => alive && setSession('fuera'))
    check()
    // Al volver con "atrás" desde la caché del navegador hay que revalidar
    const onShow = (e: PageTransitionEvent) => e.persisted && check()
    window.addEventListener('pageshow', onShow)
    return () => { alive = false; window.removeEventListener('pageshow', onShow) }
  }, [])

  return session
}

function Splash() {
  return <div className="min-h-screen flex items-center justify-center text-spotify-text text-sm">Cargando…</div>
}

function AppRoutes() {
  const session = useSession()
  if (session === 'cargando') return <Splash />

  const only = (when: Session, el: ReactNode, to: string) =>
    session === when ? el : <Navigate to={to} replace />

  return (
    <Routes>
      <Route path="/" element={only('fuera', <Landing />, '/dashboard')} />
      <Route path="/dashboard" element={only('dentro', <Dashboard />, '/')} />
      <Route path="*" element={<Navigate to={session === 'dentro' ? '/dashboard' : '/'} replace />} />
    </Routes>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  )
}
