import { useCallback, useEffect, useState } from 'react'
import { api, duration, longDate, type DayEntry } from '../lib'
import { Cover, Icon, Sheet } from './ui'
import Report from './Report'

type State = 'cargando' | 'sin_informe' | 'pendiente' | 'listo' | 'error'

function useReport(discId: number) {
  const [state, setState] = useState<State>('cargando')
  const [text, setText] = useState('')
  const [asked, setAsked] = useState(false)

  useEffect(() => {
    let alive = true
    let timer: number | undefined
    const check = async () => {
      try {
        const r = await api(`/informes/${discId}?solicitar=${asked}`)
        if (!alive) return
        if (r.generado) { setText(r.texto); setState('listo'); return }
        setState(r.estado)
        if (r.estado === 'pendiente') timer = window.setTimeout(check, 15000)
      } catch { if (alive) setState('error') }
    }
    check()
    return () => { alive = false; window.clearTimeout(timer) }
  }, [discId, asked])

  const request = useCallback(() => {
    setState('cargando')
    if (asked) { setAsked(false); window.setTimeout(() => setAsked(true)) } else setAsked(true)
  }, [asked])

  return { state, text, request }
}

interface Props {
  day: DayEntry
  busy: boolean
  onClose: () => void
  onListen: () => void
  onShuffle: () => void
}

export default function DiscView({ day, busy, onClose, onListen, onShuffle }: Props) {
  const d = day.disc!
  const [tab, setTab] = useState<'informe' | 'canciones'>('informe')
  const { state, text, request } = useReport(d.id)
  const left = 2 - day.randomize_count

  return (
    <Sheet onClose={onClose}>
      <header className="relative overflow-hidden">
        <div className="absolute inset-0 bg-cover bg-center blur-3xl scale-125 opacity-60" style={{ backgroundImage: `url("${d.cover_url}")` }} />
        <div className="absolute inset-0 bg-gradient-to-b from-black/20 to-spotify-dark" />
        <div className="relative flex flex-col sm:flex-row items-center sm:items-end gap-5 px-5 pt-12 pb-5 text-center sm:text-left">
          <Cover src={d.cover_url} className="w-44 h-44 shadow-2xl shadow-black/60 shrink-0" />
          <div className="min-w-0">
            <p className="text-xs font-semibold first-letter:uppercase text-white/80">{longDate(day.fecha)}</p>
            <h2 className="text-2xl md:text-4xl font-black tracking-tight leading-tight mt-1 break-words">{d.titulo}</h2>
            <p className="text-sm mt-2"><span className="font-bold">{d.artista}</span> <span className="text-white/60">· {d.anio}</span></p>
          </div>
        </div>
      </header>

      <div className="px-5 pb-10">
        <div className="flex flex-wrap items-center justify-center sm:justify-start gap-3 py-3">
          {d.spotify_url && (
            <a href={d.spotify_url} target="_blank" rel="noopener noreferrer" className="btn-primary">
              <Icon name="play" /> Escuchar
            </a>
          )}
          <button onClick={onListen} disabled={day.escuchado || busy} className="btn-ghost">
            <Icon name="check" className={`w-4 h-4 ${day.escuchado ? 'text-spotify-green' : ''}`} />
            {day.escuchado ? 'Escuchado' : 'Marcar escuchado'}
          </button>
          {!day.escuchado && left > 0 && (
            <button onClick={onShuffle} disabled={busy} className="btn-ghost" title={`Te quedan ${left} cambios`}>
              <Icon name="shuffle" className="w-4 h-4" /> Cambiar ({left})
            </button>
          )}
        </div>

        <div className="flex gap-6 border-b border-spotify-hover mb-6">
          {(['informe', 'canciones'] as const).map(t => (
            <button key={t} onClick={() => setTab(t)}
              className={`py-3 text-sm font-bold capitalize border-b-2 -mb-px ${tab === t ? 'border-spotify-green text-white' : 'border-transparent text-spotify-text hover:text-white'}`}>
              {t}
            </button>
          ))}
        </div>

        {tab === 'informe' && (
          <>
            {state === 'listo' && <Report text={text} disc={d} />}
            {state === 'cargando' && <p className="text-sm text-spotify-text py-8 text-center">Cargando…</p>}
            {state === 'pendiente' && (
              <div className="py-6" aria-live="polite">
                <p className="text-sm font-semibold">Investigando este disco…</p>
                <p className="text-sm text-spotify-text mt-1 mb-6">Suele tardar unos minutos. Puedes cerrar y volver después.</p>
                <div className="space-y-3 animate-pulse">
                  {[92, 100, 85, 96, 60].map((w, i) => <div key={i} className="h-3 rounded bg-spotify-hover" style={{ width: `${w}%` }} />)}
                </div>
              </div>
            )}
            {(state === 'sin_informe' || state === 'error') && (
              <div className="py-10 text-center">
                <p className="text-sm text-spotify-text mb-4">
                  {state === 'error' ? 'No se pudo pedir el informe.' : 'Este disco todavía no tiene informe.'}
                </p>
                <button onClick={request} className="btn-primary mx-auto">{state === 'error' ? 'Reintentar' : 'Preparar informe'}</button>
              </div>
            )}
          </>
        )}

        {tab === 'canciones' && (
          <ol>
            {d.canciones.map((c, i) => (
              <li key={i} className="flex items-center gap-4 px-2 py-2.5 rounded hover:bg-spotify-hover text-sm">
                <span className="w-5 text-right text-spotify-text tabular-nums">{i + 1}</span>
                <span className="flex-1 truncate">{c.name}</span>
                <span className="text-spotify-text tabular-nums">{duration(c.duration_ms)}</span>
              </li>
            ))}
            {!d.canciones.length && <p className="text-sm text-spotify-text text-center py-8">Sin lista de canciones.</p>}
          </ol>
        )}
      </div>
    </Sheet>
  )
}
