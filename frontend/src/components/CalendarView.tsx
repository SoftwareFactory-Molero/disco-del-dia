import { useState } from 'react'
import { api, iso, longDate, MESES, type DayEntry } from '../lib'
import { Cover, Icon } from './ui'

interface Week { start: string; label: string; done: boolean }

interface Props {
  month: Date
  days: DayEntry[]
  today?: DayEntry
  loading: boolean
  onMonth: (d: Date) => void
  onOpen: (d: DayEntry) => void
  onGenerated: (msg: string) => void
  onError: (msg: string) => void
}

async function upcomingWeeks(): Promise<Week[]> {
  const monday = new Date()
  monday.setHours(12, 0, 0, 0)
  monday.setDate(monday.getDate() - ((monday.getDay() + 6) % 7))
  const weeks = Array.from({ length: 8 }, (_, i) => Array.from({ length: 7 }, (_, j) => {
    const d = new Date(monday); d.setDate(d.getDate() + i * 7 + j); return d
  }))
  const months = [...new Set(weeks.flat().map(d => iso(d).slice(0, 7)))]
  const entries = await Promise.all(months.map(m => api<DayEntry[]>(`/calendar/month?year=${+m.slice(0, 4)}&month=${+m.slice(5)}`)))
  const taken = new Set(entries.flat().map(e => e.fecha))
  const short = (d: Date) => `${d.getDate()} ${MESES[d.getMonth()].slice(0, 3).toLowerCase()}`
  return weeks.map(w => ({ start: iso(w[0]), label: `${short(w[0])} – ${short(w[6])}`, done: w.every(d => taken.has(iso(d))) }))
}

export default function CalendarView({ month, days, today, loading, onMonth, onOpen, onGenerated, onError }: Props) {
  const [weeks, setWeeks] = useState<Week[] | null>(null)
  const [menu, setMenu] = useState(false)
  const [generating, setGenerating] = useState(false)

  const openMenu = async () => {
    setMenu(true); setWeeks(null)
    try { setWeeks(await upcomingWeeks()) } catch (e: any) { onError(e.message); setMenu(false) }
  }

  const generate = async (start: string) => {
    setMenu(false); setGenerating(true)
    try {
      const [y, m] = start.split('-')
      await api(`/calendar/generate-week?year=${+y}&month=${+m}&monday_date=${start}`, { method: 'POST' })
      onGenerated('Semana generada. Los informes se están preparando.')
    } catch (e: any) { onError(e.message) }
    setGenerating(false)
  }

  const offset = (new Date(month.getFullYear(), month.getMonth(), 1).getDay() + 6) % 7
  const count = new Date(month.getFullYear(), month.getMonth() + 1, 0).getDate()
  const byDate = new Map(days.map(d => [d.fecha, d]))
  const step = (n: number) => onMonth(new Date(month.getFullYear(), month.getMonth() + n, 1))

  return (
    <div className="space-y-8">
      {today?.disc && (
        <button onClick={() => onOpen(today)} className="relative w-full overflow-hidden rounded-xl text-left group">
          <div className="absolute inset-0 bg-cover bg-center blur-3xl scale-150 opacity-70" style={{ backgroundImage: `url("${today.disc.cover_url}")` }} />
          <div className="absolute inset-0 bg-gradient-to-r from-black/40 to-black/70" />
          <div className="relative flex items-center gap-4 md:gap-8 p-4 md:p-8">
            <Cover src={today.disc.cover_url} className="w-28 h-28 md:w-52 md:h-52 shadow-2xl shadow-black/60 shrink-0" />
            <div className="min-w-0 flex-1">
              <p className="text-xs font-bold uppercase tracking-widest text-white/70">El disco de hoy</p>
              <h2 className="text-xl md:text-5xl font-black tracking-tight leading-tight mt-1 line-clamp-2">{today.disc.titulo}</h2>
              <p className="text-sm md:text-base mt-2 truncate">{today.disc.artista} <span className="text-white/60">· {today.disc.anio}</span></p>
              <span className="btn-primary mt-4 inline-flex !py-2">Abrir</span>
            </div>
          </div>
        </button>
      )}

      <section className="md:max-w-3xl">
        <div className="flex items-center gap-1 mb-4">
          <h2 className="text-lg md:text-2xl font-bold mr-auto">{MESES[month.getMonth()]} <span className="text-spotify-text font-normal">{month.getFullYear()}</span></h2>
          <button onClick={() => step(-1)} className="icon-btn" aria-label="Mes anterior"><Icon name="left" /></button>
          <button onClick={() => onMonth(new Date())} className="text-xs font-bold text-spotify-text hover:text-white px-2">Hoy</button>
          <button onClick={() => step(1)} className="icon-btn" aria-label="Mes siguiente"><Icon name="right" /></button>
          <div className="relative ml-2">
            <button onClick={openMenu} disabled={generating} className="btn-ghost !px-3 md:!px-4" aria-label="Generar semana">
              <Icon name="plus" className="w-4 h-4" />
              <span className="hidden sm:inline">{generating ? 'Generando…' : 'Generar semana'}</span>
            </button>
            {menu && (
              <>
                <div className="fixed inset-0 z-30" onClick={() => setMenu(false)} />
                <div className="absolute right-0 mt-2 z-40 w-60 rounded-lg bg-[#282828] shadow-2xl p-1">
                  {!weeks && <p className="text-sm text-spotify-text p-3">Cargando semanas…</p>}
                  {weeks?.map(w => (
                    <button key={w.start} disabled={w.done} onClick={() => generate(w.start)}
                      className="w-full flex justify-between px-3 py-2.5 text-sm rounded hover:bg-[#3e3e3e] disabled:text-spotify-text disabled:hover:bg-transparent">
                      {w.label}{w.done && <Icon name="check" className="w-4 h-4 text-spotify-green" />}
                    </button>
                  ))}
                </div>
              </>
            )}
          </div>
        </div>
        {generating && <p className="text-sm text-spotify-text mb-3 animate-pulse">Eligiendo discos de tu Spotify…</p>}

        <div className="grid grid-cols-7 gap-1 md:gap-3 text-center text-xs font-bold text-spotify-text mb-2">
          {['L', 'M', 'X', 'J', 'V', 'S', 'D'].map(d => <div key={d}>{d}</div>)}
        </div>
        <div className={`grid grid-cols-7 gap-1 md:gap-3 ${loading ? 'opacity-40' : ''}`}>
          {Array.from({ length: offset }, (_, i) => <div key={`o${i}`} />)}
          {Array.from({ length: count }, (_, i) => {
            const fecha = iso(new Date(month.getFullYear(), month.getMonth(), i + 1))
            const e = byDate.get(fecha)
            const isToday = fecha === iso(new Date())
            if (!e?.disc) return (
              <div key={fecha} className={`aspect-square rounded-md flex items-center justify-center text-xs ${isToday ? 'ring-2 ring-spotify-green' : 'bg-spotify-surface text-[#666]'}`}>{i + 1}</div>
            )
            return (
              <button key={fecha} onClick={() => onOpen(e)} className="group text-left min-w-0"
                aria-label={`${longDate(fecha)}: ${e.disc.titulo}, ${e.disc.artista}`}>
                <div className={`relative aspect-square rounded-md overflow-hidden ${isToday ? 'ring-2 ring-spotify-green' : ''}`}>
                  <Cover src={e.disc.cover_url} className="w-full h-full transition-transform group-hover:scale-105" />
                  <span className="absolute top-0.5 left-0.5 md:top-1.5 md:left-1.5 text-[10px] md:text-xs font-bold bg-black/70 rounded px-1">{i + 1}</span>
                  {e.escuchado && (
                    <span className="absolute bottom-0.5 right-0.5 md:bottom-1.5 md:right-1.5 rounded-full bg-spotify-green text-black p-0.5">
                      <Icon name="check" className="w-2.5 h-2.5 md:w-3.5 md:h-3.5" />
                    </span>
                  )}
                </div>
                <p className="hidden md:block text-sm font-semibold truncate mt-2">{e.disc.titulo}</p>
                <p className="hidden md:block text-xs text-spotify-text truncate">{e.disc.artista}</p>
              </button>
            )
          })}
        </div>
      </section>
    </div>
  )
}
