import { useCallback, useEffect, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { api, iso, loadMonthDays, type DayEntry } from '../lib'
import { Icon } from '../components/ui'
import CalendarView from '../components/CalendarView'
import ArtistsView from '../components/ArtistsView'
import ProfileView from '../components/ProfileView'
import DiscView from '../components/DiscView'

const TABS = [['inicio', 'Inicio', 'home'], ['artistas', 'Artistas', 'artists'], ['perfil', 'Perfil', 'user']] as const
type Tab = typeof TABS[number][0]

export default function Dashboard() {
  const [tab, setTab] = useState<Tab>('inicio')
  const [month, setMonth] = useState(new Date())
  const [days, setDays] = useState<DayEntry[]>([])
  const [today, setToday] = useState<DayEntry>()
  const [loading, setLoading] = useState(true)
  const [version, setVersion] = useState(0)
  const [selected, setSelected] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [toast, setToast] = useState<{ text: string; error: boolean } | null>(null)

  const onDone = useCallback((text: string) => { setToast({ text, error: false }); setVersion(v => v + 1) }, [])
  const onError = useCallback((text: string) => setToast({ text, error: true }), [])

  useEffect(() => {
    if (!toast) return
    const t = window.setTimeout(() => setToast(null), 4000)
    return () => window.clearTimeout(t)
  }, [toast])

  useEffect(() => {
    let alive = true
    setLoading(true)
    loadMonthDays(month)
      .then(list => {
        if (!alive) return
        setDays(list)
        const now = list.find(d => d.fecha === iso(new Date()))
        if (month.getMonth() === new Date().getMonth() && month.getFullYear() === new Date().getFullYear()) setToday(now)
      })
      .catch(e => alive && onError(e.message))
      .finally(() => alive && setLoading(false))
    return () => { alive = false }
  }, [month, version, onError])

  const day = selected ? days.find(d => d.fecha === selected) ?? (today?.fecha === selected ? today : undefined) : undefined

  const act = async (path: string, msg: (r: any) => string) => {
    setBusy(true)
    try { onDone(msg(await api(path, { method: 'PUT' }))) } catch (e: any) { onError(e.message) }
    setBusy(false)
  }

  const nav = (className: (active: boolean) => string) => TABS.map(([id, label, icon]) => (
    <button key={id} onClick={() => setTab(id)} aria-current={tab === id ? 'page' : undefined} className={className(tab === id)}>
      <Icon name={icon} className="w-6 h-6" /><span>{label}</span>
    </button>
  ))

  return (
    <div className="min-h-screen md:pl-56">
      <aside className="hidden md:flex fixed inset-y-0 left-0 w-56 bg-black flex-col gap-1 p-3">
        <h1 className="text-lg font-black px-3 py-4 flex items-center gap-2">
          <span className="w-7 h-7 rounded-full bg-spotify-green text-black flex items-center justify-center">♪</span>Disco del Día
        </h1>
        {nav(a => `flex items-center gap-4 px-3 py-3 rounded-md text-sm font-bold ${a ? 'bg-spotify-hover text-white' : 'text-spotify-text hover:text-white'}`)}
      </aside>

      <main className="max-w-5xl mx-auto px-4 md:px-8 pt-5 pb-28 md:pb-12">
        {tab === 'inicio' && (
          <CalendarView month={month} days={days} today={today} loading={loading} onMonth={setMonth}
            onOpen={d => setSelected(d.fecha)} onGenerated={onDone} onError={onError} />
        )}
        {tab === 'artistas' && <ArtistsView version={version} onError={onError} />}
        {tab === 'perfil' && <ProfileView onDone={onDone} onError={onError} />}
      </main>

      <nav className="md:hidden fixed bottom-0 inset-x-0 z-40 flex bg-black/95 backdrop-blur pb-[env(safe-area-inset-bottom)]">
        {nav(a => `flex-1 flex flex-col items-center gap-1 py-2.5 text-[11px] font-semibold ${a ? 'text-white' : 'text-spotify-text'}`)}
      </nav>

      <AnimatePresence>
        {day?.disc && (
          <DiscView key={`${day.fecha}-${day.disc_id}`} day={day} busy={busy} onClose={() => setSelected(null)}
            onListen={() => act(`/calendar/${day.fecha}/listen`, () => 'Marcado como escuchado')}
            onShuffle={() => act(`/calendar/${day.fecha}/randomize`, r => `Ahora toca: ${r.new_disc_title}`)} />
        )}
      </AnimatePresence>

      <AnimatePresence>
        {toast && (
          <motion.div role="status" initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: 16 }}
            className="fixed z-[60] bottom-24 md:bottom-8 inset-x-4 flex justify-center pointer-events-none">
            <span className={`rounded-lg px-4 py-3 text-sm font-semibold shadow-2xl ${toast.error ? 'bg-red-600 text-white' : 'bg-white text-black'}`}>{toast.text}</span>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
