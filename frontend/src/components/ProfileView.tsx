import { useEffect, useState } from 'react'
import { api, type Profile } from '../lib'
import { Icon } from './ui'

export default function ProfileView({ onDone, onError }: { onDone: (m: string) => void; onError: (m: string) => void }) {
  const [profile, setProfile] = useState<Profile | null>(null)
  const [importing, setImporting] = useState(false)

  useEffect(() => { api<Profile>('/profile').then(setProfile).catch(e => onError(e.message)) }, [importing, onError])

  const importArtists = async () => {
    setImporting(true)
    try { onDone((await api('/spotify/import', { method: 'POST' })).message) } catch (e: any) { onError(e.message) }
    setImporting(false)
  }

  const logout = async () => {
    await fetch('/api/auth/logout', { method: 'POST' }).catch(() => undefined)
    window.location.href = '/'
  }

  if (!profile) return <p className="text-sm text-spotify-text text-center py-16">Cargando…</p>

  return (
    <div className="max-w-xl">
      <div className="flex items-center gap-4 mb-8">
        <div className="w-24 h-24 rounded-full bg-spotify-hover flex items-center justify-center shrink-0"><Icon name="artists" className="w-12 h-12 text-spotify-text" /></div>
        <div className="min-w-0">
          <h2 className="text-3xl font-black truncate">{profile.display_name || profile.spotify_id}</h2>
          {profile.email && <p className="text-sm text-spotify-text truncate">{profile.email}</p>}
        </div>
      </div>
      <dl className="grid grid-cols-3 gap-3 mb-8">
        {[['Artistas', profile.stats.artists], ['Días', profile.stats.calendar_entries], ['Escuchados', profile.stats.listened]].map(([label, n]) => (
          <div key={label} className="bg-spotify-surface rounded-lg p-4">
            <dd className="text-2xl font-black">{n}</dd>
            <dt className="text-xs text-spotify-text">{label}</dt>
          </div>
        ))}
      </dl>
      <div className="flex flex-wrap gap-3">
        <button onClick={importArtists} disabled={importing} className="btn-primary">{importing ? 'Importando…' : 'Actualizar artistas de Spotify'}</button>
        <button onClick={logout} className="btn-ghost">Cerrar sesión</button>
      </div>
    </div>
  )
}
