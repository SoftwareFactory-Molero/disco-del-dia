export interface Track { name: string; duration_ms: number }
export interface Disco {
  id: number; titulo: string; anio: number; artista: string; cover_url: string
  canciones: Track[]; contexto_historico: string; spotify_url: string; sello?: string
}
export interface DayEntry {
  fecha: string; dia: number; es_hoy: boolean; es_pasado: boolean; escuchado: boolean
  randomize_count: number; disc_id?: number; disc?: Disco
}
export interface ArtistAlbum {
  id: number; titulo: string; anio: number; cover_url: string; spotify_url: string; fecha: string; escuchado: boolean
}
export interface Artist {
  id: number; nombre: string; spotify_id: string; cover_url: string
  total_days: number; listened_count: number; genres?: string[]; albums_in_calendar: ArtistAlbum[]
}
export interface Profile {
  spotify_id: string; display_name?: string; email?: string
  stats: { artists: number; calendar_entries: number; listened: number }
}

export const MESES = ['Enero', 'Febrero', 'Marzo', 'Abril', 'Mayo', 'Junio', 'Julio', 'Agosto', 'Septiembre', 'Octubre', 'Noviembre', 'Diciembre']

export async function api<T = any>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`/api${path}`, init)
  if (res.status === 401) {
    // Sesión caducada o cerrada en otra pestaña: de vuelta al login
    window.location.replace('/')
    throw new Error('Sesión caducada')
  }
  const data = await res.json().catch(() => null)
  if (!res.ok) throw new Error(data?.detail || `Error ${res.status}`)
  return data as T
}

export const iso = (d: Date) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`

export const longDate = (fecha: string) =>
  new Date(`${fecha}T12:00:00`).toLocaleDateString('es-ES', { weekday: 'long', day: 'numeric', month: 'long' })

export const duration = (ms: number) =>
  `${Math.floor(ms / 60000)}:${String(Math.floor((ms % 60000) / 1000)).padStart(2, '0')}`

export async function loadMonthDays(d: Date): Promise<DayEntry[]> {
  const days = await api<DayEntry[]>(`/calendar/month?year=${d.getFullYear()}&month=${d.getMonth() + 1}`)
  return Promise.all(days.map(async e =>
    e.disc_id ? { ...e, disc: await api<Disco>(`/calendar/disc/${e.disc_id}`).catch(() => undefined) } : e))
}
