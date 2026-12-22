import { useState, useEffect, useCallback } from 'react'
import { motion, AnimatePresence } from 'framer-motion'

const API = '/api'

interface Disco {
  id: number
  titulo: string
  anio: number
  artista: string
  genero: string
  sello: string
  cover_url: string
  canciones: { name: string; duration_ms: number }[]
  contexto_historico: string
  spotify_url: string
  spotify_album_id?: string
  is_classic?: boolean
}

interface DayEntry {
  fecha: string
  dia: number
  es_hoy: boolean
  es_pasado: boolean
  escuchado: boolean
  randomize_count: number
  disc_id?: number
  disc?: Disco
  top5?: Disco[]
}

interface ArtistAlbum {
  id: number
  titulo: string
  anio: number
  cover_url: string
  spotify_url: string
  fecha: string
  escuchado: boolean
}

interface ArtistData {
  id: number
  nombre: string
  spotify_id: string
  cover_url: string
  albums_in_calendar: ArtistAlbum[]
  total_days: number
  listened_count: number
}

interface ArtistDetail {
  id: number
  nombre: string
  spotify_id: string
  cover_url: string
  genres: string[]
  albums_in_calendar: ArtistAlbum[]
  total_days: number
  listened_count: number
}

interface Pagination {
  page: number
  per_page: number
  total: number
  total_pages: number
}

const MESES = ['Enero', 'Febrero', 'Marzo', 'Abril', 'Mayo', 'Junio', 'Julio', 'Agosto', 'Septiembre', 'Octubre', 'Noviembre', 'Diciembre']
type Tab = 'calendario' | 'artistas' | 'perfil'
type SortField = 'nombre' | 'total_days' | 'listened_count'
type SortOrder = 'asc' | 'desc'

export default function Dashboard() {
  const [activeTab, setActiveTab] = useState<Tab>('calendario')
  const [status, setStatus] = useState('')
  const [importing, setImporting] = useState(false)
  const [generatingWeek, setGeneratingWeek] = useState<string | null>(null)
  const [month, setMonth] = useState(new Date())
  const [monthData, setMonthData] = useState<DayEntry[]>([])
  const [selectedDay, setSelectedDay] = useState<DayEntry | null>(null)
  const [selectedArtist, setSelectedArtist] = useState<ArtistDetail | null>(null)
  const [randomizing, setRandomizing] = useState<string | null>(null)
  const [listening, setListening] = useState<string | null>(null)
  const [showWeekMenu, setShowWeekMenu] = useState(false)
  const [reporte, setReporte] = useState<string | null>(null)
  const [reporteCargando, setReporteCargando] = useState(false)
  const [artists, setArtists] = useState<ArtistData[]>([])
  const [pagination, setPagination] = useState<Pagination>({ page: 1, per_page: 50, total: 0, total_pages: 0 })
  const [sortField, setSortField] = useState<SortField>('nombre')
  const [sortOrder, setSortOrder] = useState<SortOrder>('asc')
  const [page, setPage] = useState(1)
  const [search, setSearch] = useState('')
  const [profile, setProfile] = useState<{ spotify_id: string; display_name?: string; email?: string; stats: { artists: number; calendar_entries: number; listened: number } } | null>(null)
  const [loadingProfile, setLoadingProfile] = useState(false)

  const loadMonth = useCallback(async (d: Date) => {
    const year = d.getFullYear()
    const m = d.getMonth() + 1
    try {
      const res = await fetch(`${API}/calendar/month?year=${year}&month=${m}`)
      const data = await res.json()
      const monthWithDiscs = await Promise.all(
        data.map(async (entry: DayEntry) => {
          if (entry.disc_id) {
            const discRes = await fetch(`${API}/calendar/disc/${entry.disc_id}`)
            return { ...entry, disc: await discRes.json() }
          }
          return entry
        })
      )
      setMonthData(monthWithDiscs)
    } catch (e: any) { console.error('Failed to load month:', e) }
  }, [])

  const loadArtists = useCallback(async () => {
    try {
      const params = new URLSearchParams({
        sort: sortField,
        order: sortOrder,
        page: String(page),
        per_page: String(pagination.per_page),
      })
      if (search.trim()) params.set('search', search.trim())
      const res = await fetch(`${API}/artists?${params}`)
      const data = await res.json()
      setArtists(data.data)
      setPagination(data.pagination)
    } catch (e: any) { console.error('Failed to load artists:', e) }
  }, [sortField, sortOrder, page, pagination.per_page, search])

  const loadProfile = useCallback(async () => {
    setLoadingProfile(true)
    try {
      const res = await fetch(`${API}/profile`)
      const data = await res.json()
      setProfile(data)
    } catch { setProfile(null) }
    setLoadingProfile(false)
  }, [])

  useEffect(() => { if (activeTab === 'perfil') loadProfile() }, [activeTab, loadProfile])

  useEffect(() => { loadMonth(month) }, [month, loadMonth])
  useEffect(() => { if (activeTab === 'artistas') loadArtists() }, [activeTab, loadArtists])

  // Reset page when search changes
  useEffect(() => { if (search) setPage(1) }, [search])

  const openDay = async (day: DayEntry) => {
    if (!day.disc_id || !day.disc) return
    let top5: Disco[] = []
    try {
      const top5Res = await fetch(`${API}/calendar/top5/${day.disc_id}`)
      const top5Data = await top5Res.json()
      if (Array.isArray(top5Data)) {
        top5 = await Promise.all(top5Data.map(async (t: any) => {
          const dRes = await fetch(`${API}/calendar/disc/${t.id}`)
          return dRes.json()
        }))
      }
    } catch {}
    setSelectedDay({ ...day, disc: day.disc, top5 })
  }

  const openArtist = async (artistId: number) => {
    try {
      const res = await fetch(`${API}/artists/${artistId}/detail`)
      const data = await res.json()
      setSelectedArtist(data)
    } catch (e: any) { console.error('Failed to load artist:', e) }
  }

  const handleImport = async () => {
    setImporting(true)
    try {
      const res = await fetch(`${API}/spotify/import`, { method: 'POST' })
      const data = await res.json()
      setStatus(`✅ ${data.message}`)
      loadMonth(month)
      if (activeTab === 'artistas') loadArtists()
    } catch (e: any) { setStatus(`❌ ${e instanceof Error ? e.message : 'Error'}`) }
    setImporting(false)
  }

  const handleGenerateWeek = async (weekStart: string, weekEnd: string) => {
    setGeneratingWeek(`${weekStart}-${weekEnd}`)
    try {
      const parts = weekStart.split('-')
      const year = parseInt(parts[0])
      const monthNum = parseInt(parts[1])
      // monday_date = el propio weekStart (que es siempre un lunes)
      const res = await fetch(
        `${API}/calendar/generate-week?year=${year}&month=${monthNum}&monday_date=${weekStart}`,
        { method: 'POST' }
      )
      const data = await res.json()
      setStatus(`✅ ${data.message}`)
      loadMonth(month)
    } catch (e: any) { setStatus(`❌ Error: ${e instanceof Error ? e.message : 'Error'}`) }
    setGeneratingWeek(null)
  }

  // Calcular semanas desde hoy hacia adelante
  const today = new Date()
  const todayMonday = new Date(today)
  todayMonday.setDate(today.getDate() - today.getDay() + 1) // Lunes de esta semana
  const semanasGenerar = []
  for (let i = 0; i < 12; i++) { // Mostrar 12 semanas (3 meses)
    const wMon = new Date(todayMonday)
    wMon.setDate(todayMonday.getDate() + i * 7)
    const wSun = new Date(wMon)
    wSun.setDate(wMon.getDate() + 6)
    const startStr = `${wMon.getFullYear()}-${String(wMon.getMonth() + 1).padStart(2, '0')}-${String(wMon.getDate()).padStart(2, '0')}`
    const endStr = `${wSun.getFullYear()}-${String(wSun.getMonth() + 1).padStart(2, '0')}-${String(wSun.getDate()).padStart(2, '0')}`
    semanasGenerar.push({
      start: startStr,
      end: endStr,
      label: `${wMon.getDate()} ${MESES[wMon.getMonth()].slice(0, 3)} – ${wSun.getDate()} ${MESES[wSun.getMonth()].slice(0, 3)}`,
      key: `${startStr}-${endStr}`,
      isCurrent: i === 0,
    })
  }

  const handleRandomize = async (fecha: string) => {
    setRandomizing(fecha)
    try {
      const res = await fetch(`${API}/calendar/${fecha}/randomize`, { method: 'PUT' })
      const data = await res.json()
      setStatus(`✅ ${data.new_disc_title}`)
      loadMonth(month)
    } catch (e: any) { setStatus(`❌ ${e instanceof Error ? e.message : 'Error'}`) }
    setRandomizing(null)
  }

  const handleListen = async (fecha: string) => {
    setListening(fecha)
    try {
      await fetch(`${API}/calendar/${fecha}/listen`, { method: 'PUT' })
      setStatus(`✅ ¡Escuchado!`)
      loadMonth(month)
    } catch { setStatus('❌ Error') }
    setListening(null)
  }

  const handleReport = async (day: DayEntry) => {
    if (!day.disc) return
    const dur = day.disc.canciones.reduce((a, c) => a + (c.duration_ms || 0), 0)
    const h = Math.floor(dur / 3600000), m = Math.floor((dur % 3600000) / 60000)
    const report = `📊 **INFORME: ${day.disc.titulo}**\n🎤 ${day.disc.artista} | 📅 ${day.disc.anio}\n🎶 ${day.disc.canciones.length} canciones (${h}h ${m}m)\n${day.disc.contexto_historico ? '📖 ' + day.disc.contexto_historico : ''}`
    setStatus('📋 Informe copiado')
    if (navigator.clipboard) navigator.clipboard.writeText(report)
  }

  // El informe lo redacta un agente de Hermes (investiga el disco): puede tardar minutos.
  // Mientras esté 'pendiente' se vuelve a preguntar cada 15 s (máx. ~10 min).
  const fetchReporte = async (discId: number) => {
    setReporteCargando(true)
    try {
      for (let intento = 0; intento < 40; intento++) {
        const res = await fetch(`${API}/informes/${discId}`)
        const data = await res.json()
        if (data.generado) { setReporte(data.texto); setStatus(''); break }
        if (data.estado === 'error') { setStatus('❌ No se pudo pedir el informe a Hermes'); break }
        setStatus('⏳ Hermes está investigando el disco… el informe aparecerá aquí')
        await new Promise(r => setTimeout(r, 15000))
      }
    } catch (e: any) { setStatus(`❌ Error al cargar informe: ${e.message}`) }
    setReporteCargando(false)
  }

  const handleLogout = async () => {
    try {
      await fetch(`${API}/auth/logout`, { method: 'POST' })
    } catch { /* ignore errors */ }
    window.location.href = '/'
  }

  const prevMonth = () => setMonth(new Date(month.getFullYear(), month.getMonth() - 1, 1))
  const nextMonth = () => setMonth(new Date(month.getFullYear(), month.getMonth() + 1, 1))
  const goToToday = () => setMonth(new Date())
  const isCurrentMonth = month.getFullYear() === new Date().getFullYear() && month.getMonth() === new Date().getMonth()

  const firstDow = (new Date(month.getFullYear(), month.getMonth(), 1).getDay() + 6) % 7
  const daysInMonth = new Date(month.getFullYear(), month.getMonth() + 1, 0).getDate()
  const DIAS = ['L', 'M', 'X', 'J', 'V', 'S', 'D']
  const grid: (DayEntry | null)[] = []
  const dayNumbers: number[] = []
  for (let i = 0; i < firstDow; i++) { grid.push(null); dayNumbers.push(0) }
  for (let d = 1; d <= daysInMonth; d++) {
    const fecha = `${month.getFullYear()}-${String(month.getMonth()+1).padStart(2,'0')}-${String(d).padStart(2,'0')}`
    const e = monthData.find(x => x.fecha === fecha)
    grid.push(e || null)
    dayNumbers.push(d)
  }

  const toggleSort = (field: SortField) => {
    if (sortField === field) {
      setSortOrder(sortOrder === 'asc' ? 'desc' : 'asc')
    } else {
      setSortField(field)
      setSortOrder('asc')
    }
  }

  return (
    <div className="min-h-screen bg-[#121212] px-2 pt-4 pb-20 md:px-6 md:py-8 md:pb-8">
      <div className="max-w-7xl mx-auto">
        <header className="flex items-center justify-between mb-4">
          <div>
            <h1 className="text-xl md:text-2xl font-bold text-white">🎵 Disco del Día</h1>
            <p className="text-[#B3B3B3] text-xs">Calendario de descubrimiento musical</p>
          </div>
          <span className="text-[10px] text-[#B3B3B3]">v0.12</span>
        </header>

        {/* Desktop tabs */}
        <div className="hidden md:flex gap-1 mb-6 bg-[#1a1a1a] rounded-xl p-1 border border-[#2a2a2a] max-w-md">
          <button onClick={() => setActiveTab('calendario')}
            className={`flex-1 py-2 px-4 rounded-lg text-sm font-semibold transition-all ${
              activeTab === 'calendario' ? 'bg-[#1DB954] text-white shadow-lg' : 'text-[#B3B3B3] hover:text-white'
            }`}>
            📅 Calendario
          </button>
          <button onClick={() => setActiveTab('artistas')}
            className={`flex-1 py-2 px-4 rounded-lg text-sm font-semibold transition-all ${
              activeTab === 'artistas' ? 'bg-[#1DB954] text-white shadow-lg' : 'text-[#B3B3B3] hover:text-white'
            }`}>
            🎤 Artistas
          </button>
          <button onClick={() => setActiveTab('perfil')}
            className={`flex-1 py-2 px-4 rounded-lg text-sm font-semibold transition-all ${
              activeTab === 'perfil' ? 'bg-[#1DB954] text-white shadow-lg' : 'text-[#B3B3B3] hover:text-white'
            }`}>
            👤 Perfil
          </button>
          </div>

        <AnimatePresence>
          {status && (
            <motion.div initial={{ opacity:0,y:-10 }} animate={{ opacity:1,y:0 }} exit={{ opacity:0,y:-10 }}
              className={`mb-3 p-2 rounded-lg text-xs ${status.startsWith('✅')?'bg-green-900/30 text-green-400 border border-green-800':'bg-red-900/30 text-red-400 border border-red-800'}`}>
              {status}
            </motion.div>
          )}
        </AnimatePresence>

        {activeTab === 'calendario' && (
          <>
            <div className="mb-4 flex items-center justify-between">
              <span className="text-[#555] text-[10px]">Genera semana por semana</span>
              <div className="relative">
                <button onClick={() => setShowWeekMenu(!showWeekMenu)}
                  disabled={!!generatingWeek}
                  className="bg-[#282828] hover:bg-[#383838] disabled:opacity-50 text-white text-sm py-1.5 px-2.5 rounded-lg transition-all">
                  📅
                </button>
                {showWeekMenu && (
                  <>
                    <div className="fixed inset-0 z-40" onClick={() => setShowWeekMenu(false)} />
                    <div className="absolute right-0 top-full mt-1 z-50 bg-[#1a1a1a] border border-[#282828] rounded-xl shadow-xl max-h-80 overflow-y-auto min-w-[200px]">
                      {semanasGenerar.map(w => (
                        <button key={w.key}
                          onClick={() => { handleGenerateWeek(w.start, w.end); setShowWeekMenu(false) }}
                          disabled={!!generatingWeek}
                          className={`w-full text-left px-3 py-2 text-xs hover:bg-[#282828] transition-all flex items-center gap-2 ${
                            w.isCurrent ? 'text-purple-400 font-semibold' : 'text-[#B3B3B3]'
                          } ${generatingWeek === w.key ? 'opacity-50' : ''}`}>
                          {generatingWeek === w.key ? '⏳' : w.isCurrent ? '📌' : '📅'}
                          <span className="truncate">{w.label}</span>
                        </button>
                      ))}
                    </div>
                  </>
                )}
              </div>
            </div>

            <div className="bg-[#181818] rounded-xl border border-[#282828] overflow-hidden">
              <div className="flex items-center justify-between px-3 py-2 border-b border-[#282828]">
                <button onClick={prevMonth} className="text-white hover:text-[#1DB954] text-xl">◀</button>
                <div className="text-center">
                  <span className="text-white font-bold text-sm">{MESES[month.getMonth()]} {month.getFullYear()}</span>
                  {!isCurrentMonth && (
                    <button onClick={goToToday} className="block mx-auto mt-0.5 text-[10px] text-[#1DB954] underline">Ir a hoy</button>
                  )}
                </div>
                <button onClick={nextMonth} className="text-white hover:text-[#1DB954] text-xl">▶</button>
              </div>
              <div className="grid grid-cols-7">
                {DIAS.map(d => <div key={d} className="text-center py-1.5 text-[#B3B3B3] text-[10px] font-bold">{d}</div>)}
              </div>
              <div className="grid grid-cols-7">
                {grid.map((entry, idx) => (
                  entry ? (
                    <motion.button key={entry.fecha} whileTap={{ scale: 0.92 }} onClick={() => openDay(entry)}
                      className={`relative aspect-square p-0.5 border-t border-[#282828] flex flex-col items-center ${
                        entry.escuchado ? 'bg-green-900/10' : entry.es_hoy ? 'bg-[#1DB954]/15' : 'hover:bg-[#222]'
                      }`}
                      title={entry.disc ? `${entry.disc.titulo} - ${entry.disc.artista}` : ''}>
                      <span className={`text-[9px] font-bold leading-tight ${entry.es_hoy?'text-[#1DB954]':entry.escuchado?'text-green-400':'text-[#B3B3B3]'}`}>
                        {entry.dia}
                      </span>
                      <div className="flex-1 flex items-center justify-center w-full overflow-hidden">
                        {entry.disc ? (
                          <img src={entry.disc.cover_url} alt=""
                            className="w-[80%] h-auto rounded-sm object-contain max-h-full"
                            onError={(e) => {(e.target as HTMLImageElement).src='https://via.placeholder.com/48'}} />
                        ) : (
                          <span className="text-[10px] opacity-15">🎵</span>
                        )}
                      </div>
                      <div className="text-[7px] text-white font-semibold truncate w-full text-center px-0.5 leading-tight" title={entry.disc?.titulo}>
                        {entry.disc?.titulo || ''}
                      </div>
                      <div className="text-[6px] text-[#B3B3B3] truncate w-full text-center px-0.5 leading-tight" title={entry.disc?.artista}>
                        {entry.disc?.artista || ''}
                      </div>
                      {entry.escuchado && (
                        <span className="absolute bottom-0 right-0.5 text-[6px] bg-green-500 text-white rounded-full w-2.5 h-2.5 flex items-center justify-center">✓</span>
                      )}
                    </motion.button>
                  ) : (
                    <div key={`e${idx}`}
                      className={`aspect-square border-t border-[#282828] flex flex-col items-center justify-center ${
                        dayNumbers[idx] === 0 ? 'bg-transparent' : 'bg-[#111]'
                      }`}>
                      {dayNumbers[idx] > 0 && (
                        <span className="text-[9px] font-bold text-[#B3B3B3]">{dayNumbers[idx]}</span>
                      )}
                    </div>
                  )
                ))}
              </div>
            </div>

            <AnimatePresence>
              {selectedDay && selectedDay.disc && (
                <motion.div initial={{opacity:0}} animate={{opacity:1}} exit={{opacity:0}}
                  className="fixed inset-0 bg-black/85 backdrop-blur-sm z-50 flex items-end md:items-center justify-center"
                  onClick={() => setSelectedDay(null)}>
                  <motion.div initial={{y:'100%'}} animate={{y:0}} exit={{y:'100%'}}
                    transition={{type:'spring',damping:25,stiffness:300}}
                    className="bg-[#181818] rounded-t-2xl md:rounded-2xl max-w-3xl w-full max-h-[85vh] md:max-h-[90vh] overflow-y-auto border border-t-0 md:border border-[#282828]"
                    onClick={e => e.stopPropagation()}>
                    <ModalContent day={selectedDay} onClose={() => { setSelectedDay(null); setReporte(null) }}
                      onRandomize={handleRandomize} onListen={handleListen} onReport={handleReport}
                      randomize={randomizing === selectedDay.fecha} listen={listening === selectedDay.fecha}
                      fetchReporte={fetchReporte} reporte={reporte} reporteCargando={reporteCargando} discId={selectedDay.disc_id} />
                  </motion.div>
                </motion.div>
              )}
            </AnimatePresence>
          </>
        )}

        {activeTab === 'artistas' && (
          <div className="space-y-3">
            {/* Search + Controls */}
            <div className="flex flex-wrap items-center gap-2">
              <div className="relative flex-1 min-w-[200px]">
                <input
                  type="text"
                  value={search}
                  onChange={e => setSearch(e.target.value)}
                  placeholder="🔍 Buscar artista..."
                  className="w-full bg-[#181818] border border-[#282828] rounded-lg px-3 py-2 text-white text-sm placeholder-[#555] focus:outline-none focus:border-[#1DB954]/50"
                />
                {search && (
                  <button onClick={() => setSearch('')}
                    className="absolute right-2.5 top-1/2 -translate-y-1/2 text-[#555] hover:text-white text-xs">✕</button>
                )}
              </div>
              <button onClick={handleImport} disabled={importing}
                className="bg-[#1DB954] hover:bg-[#1ed760] disabled:opacity-50 text-white font-bold py-2 px-3 rounded-lg text-xs">
                {importing ? '⏳ Importando...' : '🎧 Importar'}
              </button>
              <span className="text-[#B3B3B3] text-xs hidden sm:inline">|</span>
              {(['nombre', 'total_days', 'listened_count'] as SortField[]).map(f => (
                <button key={f} onClick={() => toggleSort(f)}
                  className={`px-2 py-1 rounded text-xs font-medium transition-all hidden sm:inline ${
                    sortField === f
                      ? 'bg-[#1DB954] text-white'
                      : 'bg-[#282828] text-[#B3B3B3] hover:text-white'
                  }`}
                  title={f === 'nombre' ? 'Nombre' : f === 'total_days' ? 'Días' : 'Escuchados'}>
                  {f === 'nombre' ? 'Nombre' : f === 'total_days' ? 'Días' : 'Escuchados'}
                  {sortField === f && <span className="ml-1">{sortOrder === 'asc' ? '↑' : '↓'}</span>}
                </button>
              ))}
              <span className="text-[#B3B3B3] text-xs ml-auto">
                {pagination.total} artistas
              </span>
            </div>

            {pagination.total === 0 ? (
              <div className="text-center py-12 text-[#B3B3B3]">
                <span className="text-4xl block mb-3">🎤</span>
                {search ? (
                  <>
                    <p className="text-sm">No se encontraron artistas con "{search}"</p>
                    <button onClick={() => setSearch('')} className="text-[#1DB954] text-xs mt-2 underline">Borrar búsqueda</button>
                  </>
                ) : (
                  <>
                    <p>Sin artistas importados</p>
                    <p className="text-xs mt-1">Pulsa "Importar" para añadir tus artistas de Spotify</p>
                  </>
                )}
              </div>
            ) : (
              <>
                {/* Compact vertical list */}
                {artists.map(artist => (
                  <motion.button
                    key={artist.id}
                    initial={{ opacity: 0, y: 5 }}
                    animate={{ opacity: 1, y: 0 }}
                    onClick={() => openArtist(artist.id)}
                    className="w-full text-left bg-[#181818] hover:bg-[#222] rounded-lg border border-[#282828] hover:border-[#1DB954]/30 transition-all p-2 mb-1 group">
                    <div className="flex items-center gap-2.5">
                      <img src={artist.cover_url || 'https://via.placeholder.com/48'} alt=""
                        className="w-10 h-10 rounded-full object-cover flex-shrink-0 ring-2 ring-transparent group-hover:ring-[#1DB954]/50 transition-all"
                        onError={(e) => {(e.target as HTMLImageElement).src='https://via.placeholder.com/48'}} />
                      <div className="min-w-0 flex-1">
                        <div className="text-white text-sm font-semibold truncate">{artist.nombre}</div>
                        <div className="flex gap-2 text-[10px] text-[#B3B3B3]">
                          <span>📅 {artist.total_days} días</span>
                          {artist.listened_count > 0 && (
                            <span className="text-green-400">✅ {artist.listened_count}</span>
                          )}
                        </div>
                      </div>
                      <div className="flex items-center gap-1.5 flex-shrink-0">
                        <a href={`https://open.spotify.com/artist/${artist.spotify_id}`} target="_blank" rel="noopener noreferrer"
                          onClick={e => e.stopPropagation()}
                          className="text-[#1DB954] text-[10px] hover:underline">Spotify</a>
                        <span className="text-[#555] text-xs">›</span>
                      </div>
                    </div>
                  </motion.button>
                ))}

                {/* Pagination */}
                {pagination.total_pages > 1 && (
                  <div className="flex items-center justify-center gap-2 py-4">
                    <button onClick={() => setPage(p => Math.max(1, p - 1))} disabled={page === 1}
                      className="px-3 py-1.5 bg-[#282828] hover:bg-[#383838] disabled:opacity-30 text-white text-xs rounded-lg">← Anterior</button>
                    <span className="text-[#B3B3B3] text-xs">Página {pagination.page} de {pagination.total_pages}</span>
                    <button onClick={() => setPage(p => Math.min(pagination.total_pages, p + 1))} disabled={page === pagination.total_pages}
                      className="px-3 py-1.5 bg-[#282828] hover:bg-[#383838] disabled:opacity-30 text-white text-xs rounded-lg">Siguiente →</button>
                  </div>
                )}
              </>
            )}
          </div>
        )}

        {activeTab === 'perfil' && (
          <div className="space-y-3">
            {loadingProfile ? (
              <div className="text-center py-12 text-[#B3B3B3]">
                <span className="text-4xl block mb-3">⏳</span>
                <p className="text-sm">Cargando perfil...</p>
              </div>
            ) : profile ? (
              <>
                <div className="bg-[#181818] rounded-xl border border-[#282828] p-4">
                  <div className="flex items-center gap-4 mb-4">
                    <div className="w-16 h-16 rounded-full bg-[#1DB954]/20 flex items-center justify-center text-3xl">👤</div>
                    <div>
                      <h2 className="text-white font-bold text-lg">{profile.display_name || 'Desconocido'}</h2>
                      <p className="text-[#B3B3B3] text-xs font-mono mt-0.5">{profile.email || 'Sin email'}</p>
                      <p className="text-[#555] text-[10px] font-mono mt-1">{profile.spotify_id}</p>
                    </div>
                  </div>
                  <div className="grid grid-cols-3 gap-3">
                    <div className="bg-[#1a1a1a] rounded-lg p-3 text-center">
                      <div className="text-2xl font-bold text-[#1DB954]">{profile.stats.artists}</div>
                      <div className="text-[10px] text-[#B3B3B3] mt-1">Artistas</div>
                    </div>
                    <div className="bg-[#1a1a1a] rounded-lg p-3 text-center">
                      <div className="text-2xl font-bold text-[#1DB954]">{profile.stats.calendar_entries}</div>
                      <div className="text-[10px] text-[#B3B3B3] mt-1">Días calendario</div>
                    </div>
                    <div className="bg-[#1a1a1a] rounded-lg p-3 text-center">
                      <div className="text-2xl font-bold text-[#1DB954]">{profile.stats.listened}</div>
                      <div className="text-[10px] text-[#B3B3B3] mt-1">Escuchados</div>
                    </div>
                  </div>
                  <button onClick={handleLogout}
                    className="w-full mt-4 bg-[#282828] hover:bg-red-900/40 text-[#B3B3B3] hover:text-white text-xs font-medium py-2.5 rounded-lg transition-all flex items-center justify-center gap-2">
                    <span>🚪</span>
                    <span>Cerrar sesión</span>
                  </button>
                </div>
              </>
            ) : (
              <div className="text-center py-12 text-[#B3B3B3]">
                <span className="text-4xl block mb-3">👤</span>
                <p className="text-sm">No se pudo cargar el perfil</p>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Mobile bottom tab bar */}
      <div className="fixed bottom-0 left-0 right-0 bg-[#181818]/95 backdrop-blur-md border-t border-[#282828] md:hidden z-40">
        <div className="flex items-center justify-around py-2">
          <button onClick={() => setActiveTab('calendario')}
            className={`flex flex-col items-center gap-0.5 py-1 px-5 rounded-lg transition-all ${
              activeTab === 'calendario' ? 'text-[#1DB954]' : 'text-[#B3B3B3]'
            }`}>
            <span className="text-xl">📅</span>
            <span className="text-[10px] font-semibold">Calendario</span>
          </button>
          <button onClick={() => setActiveTab('artistas')}
            className={`flex flex-col items-center gap-0.5 py-1 px-5 rounded-lg transition-all ${
              activeTab === 'artistas' ? 'text-[#1DB954]' : 'text-[#B3B3B3]'
            }`}>
            <span className="text-xl">🎤</span>
            <span className="text-[10px] font-semibold">Artistas</span>
          </button>
          <button onClick={() => setActiveTab('perfil')}
            className={`flex flex-col items-center gap-0.5 py-1 px-5 rounded-lg transition-all ${
              activeTab === 'perfil' ? 'text-[#1DB954]' : 'text-[#B3B3B3]'
            }`}>
            <span className="text-xl">👤</span>
            <span className="text-[10px] font-semibold">Perfil</span>
          </button>
        </div>
      </div>

      <AnimatePresence>
        {selectedArtist && (
          <motion.div initial={{opacity:0}} animate={{opacity:1}} exit={{opacity:0}}
            className="fixed inset-0 bg-black/85 backdrop-blur-sm z-50 flex items-end md:items-center justify-center"
            onClick={() => setSelectedArtist(null)}>
            <motion.div initial={{y:'100%'}} animate={{y:0}} exit={{y:'100%'}}
              transition={{type:'spring',damping:25,stiffness:300}}
              className="bg-[#181818] rounded-t-2xl md:rounded-2xl max-w-3xl w-full max-h-[85vh] md:max-h-[90vh] overflow-y-auto border border-t-0 md:border border-[#282828]"
              onClick={e => e.stopPropagation()}>
              <ArtistDetailModal artist={selectedArtist} onClose={() => setSelectedArtist(null)} />
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}

function ModalContent({
  day, onRandomize, onListen, onReport, onClose, randomize, listen,
  fetchReporte, reporte, reporteCargando, discId
}: {
  day: DayEntry
  onRandomize: (f: string) => void
  onListen: (f: string) => void
  onReport: (d: DayEntry) => void
  onClose: () => void
  randomize: boolean
  listen: boolean
  fetchReporte: (id: number) => void
  reporte: string | null
  reporteCargando: boolean
  discId: number | undefined
}) {
  const d = day.disc!
  return (
    <>
      <div className="relative">
        <img src={d.cover_url} alt="" className="w-full h-40 md:h-56 object-cover"
          onError={(e) => {(e.target as HTMLImageElement).src='https://via.placeholder.com/400'}} />
        <div className="absolute inset-0 bg-gradient-to-t from-[#181818] via-[#181818]/40 to-transparent" />
        <button onClick={onClose}
          className="absolute top-2 right-2 bg-black/50 text-white w-7 h-7 rounded-full flex items-center justify-center text-sm">✕</button>
        <div className="absolute bottom-3 left-3 right-3">
          <div className="flex items-end gap-3">
            <img src={d.cover_url} alt="" className="w-16 h-16 md:w-24 md:h-24 rounded-lg shadow-2xl flex-shrink-0"
              onError={(e) => {(e.target as HTMLImageElement).src='https://via.placeholder.com/96'}} />
            <div className="min-w-0">
              <span className="text-[#1DB954] text-[10px] font-bold uppercase">{d.anio} • {d.genero}</span>
              <h2 className="text-lg md:text-2xl font-bold text-white leading-tight">{d.titulo}</h2>
              <p className="text-[#1DB954] text-sm">{d.artista}</p>
            </div>
          </div>
        </div>
      </div>
      <div className="px-3 py-2 border-y border-[#282828] flex flex-wrap gap-1.5">
        {!day.escuchado ? (
          <>
            <button onClick={() => onRandomize(day.fecha)} disabled={randomize}
              className="flex-1 min-w-[80px] bg-[#333] hover:bg-[#444] text-white text-xs font-semibold py-2 px-2 rounded-lg disabled:opacity-30">
              🎲 {2-day.randomize_count}x
            </button>
            <button onClick={() => onListen(day.fecha)} disabled={listen}
              className="flex-1 min-w-[80px] bg-[#1DB954] hover:bg-[#1ed760] text-white text-xs font-semibold py-2 px-2 rounded-lg disabled:opacity-50">
              ✅ Listo
            </button>
          </>
        ) : <span className="text-green-400 text-xs w-full text-center">✅ Escuchado</span>}
        <button onClick={() => onReport(day)}
          className="flex-1 min-w-[80px] bg-purple-600 hover:bg-purple-700 text-white text-xs font-semibold py-2 px-2 rounded-lg">📋 Informe</button>
        <button onClick={() => discId && fetchReporte(discId)} disabled={!!reporte || reporteCargando || !discId}
          className="flex-1 min-w-[80px] bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white text-xs font-semibold py-2 px-2 rounded-lg">
          {reporteCargando ? '⏳' : reporte ? '✅' : '🔍'} Ver
        </button>
      </div>
      {day.top5 && day.top5.length > 0 && (
        <div className="px-3 py-2 border-b border-[#282828]">
          <h3 className="text-[10px] font-semibold text-[#B3B3B3] uppercase mb-1.5">🎯 Alternativas</h3>
          <div className="flex gap-2 overflow-x-auto pb-1">
            {day.top5.map((t, idx) => (
              <div key={t.id} className="flex-shrink-0 text-center w-20 bg-[#1a1a1a] rounded-lg p-1.5">
                <span className="text-[#1DB954] text-[10px] font-bold">{idx+1}</span>
                <img src={t.cover_url} alt="" className="w-full aspect-square rounded object-cover my-0.5"
                  onError={(e) => {(e.target as HTMLImageElement).src='https://via.placeholder.com/80'}} />
                <div className="text-[9px] text-white font-semibold truncate">{t.titulo}</div>
                <div className="text-[8px] text-[#B3B3B3] truncate">{t.artista}</div>
              </div>
            ))}
          </div>
        </div>
      )}
      {d.contexto_historico && (
        <div className="px-3 py-2 border-b border-[#282828]">
          <h3 className="text-[10px] font-semibold text-[#B3B3B3] uppercase mb-1">📖 Contexto</h3>
          <p className="text-white text-xs leading-relaxed">{d.contexto_historico}</p>
        </div>
      )}
      {d.canciones.length > 0 && (
        <div className="px-3 py-2 border-b border-[#282828]">
          <h3 className="text-[10px] font-semibold text-[#B3B3B3] uppercase mb-1">🎶 {d.canciones.length} canciones</h3>
          <div className="space-y-0.5 max-h-32 overflow-y-auto">
            {d.canciones.map((c, i) => (
              <div key={i} className="flex items-center gap-1.5 py-0.5 px-1.5 hover:bg-[#282828] rounded text-xs">
                <span className="text-[#B3B3B3] w-4 text-right text-[10px]">{i+1}</span>
                <span className="text-white flex-1 truncate">{c.name}</span>
                <span className="text-[#B3B3B3] text-[10px]">{Math.floor(c.duration_ms/60000)}:{String(Math.floor((c.duration_ms%60000)/1000)).padStart(2,'0')}</span>
              </div>
            ))}
          </div>
        </div>
      )}
      {d.spotify_url && (
        <div className="p-3">
          <a href={d.spotify_url} target="_blank" rel="noopener noreferrer"
            className="w-full bg-[#1DB954] hover:bg-[#1ed760] text-white font-bold py-2.5 px-4 rounded-lg text-center text-sm">
            ▶ Escuchar en Spotify
          </a>
        </div>
      )}

      {reporte && (
        <div className="px-3 py-2 border-t border-[#282828] bg-[#0f0f0f]">
          <h3 className="text-[10px] font-semibold text-blue-400 uppercase mb-2">📝 Informe del disco</h3>
          <div className="text-white text-xs leading-relaxed whitespace-pre-wrap"
            style={{ maxHeight: '60vh', overflowY: 'auto' }}>
            {reporte}
          </div>
        </div>
      )}
    </>
  )
}

function ArtistDetailModal({ artist, onClose }: { artist: ArtistDetail; onClose: () => void }) {
  const largeCover = artist.cover_url?.replace('160x160', '640x640').replace('320x320', '640x640') || 'https://via.placeholder.com/640'
  return (
    <>
      <div className="relative">
        <img src={largeCover} alt=""
          className="w-full h-56 md:h-72 object-contain bg-[#000]"
          onError={(e) => {(e.target as HTMLImageElement).src='https://via.placeholder.com/640'}} />
        <button onClick={onClose}
          className="absolute top-2 right-2 bg-black/50 text-white w-7 h-7 rounded-full flex items-center justify-center text-sm">✕</button>
        <div className="absolute bottom-0 left-0 right-0 bg-gradient-to-t from-[#181818] via-[#181818]/60 to-transparent p-3 pt-8">
          <h2 className="text-lg md:text-2xl font-bold text-white">{artist.nombre}</h2>
          {artist.genres.length > 0 && (
            <div className="flex flex-wrap gap-1 mt-1">
              {artist.genres.slice(0, 5).map((g, i) => (
                <span key={i} className="text-[10px] bg-[#1DB954]/20 text-[#1DB954] px-1.5 py-0.5 rounded-full">{g}</span>
              ))}
            </div>
          )}
        </div>
      </div>
      <div className="px-3 py-2 border-y border-[#282828] flex gap-4 text-xs">
        <div>
          <div className="text-[#B3B3B3]">Días en calendario</div>
          <div className="text-white font-bold text-base">{artist.total_days}</div>
        </div>
        <div>
          <div className="text-[#B3B3B3]">Escuchados</div>
          <div className={`font-bold text-base ${artist.listened_count > 0 ? 'text-green-400' : 'text-white'}`}>
            {artist.listened_count}
          </div>
        </div>
        <div className="ml-auto">
          <a href={`https://open.spotify.com/artist/${artist.spotify_id}`} target="_blank" rel="noopener noreferrer"
            className="inline-block bg-[#1DB954] hover:bg-[#1ed760] text-white text-xs font-semibold py-1.5 px-3 rounded-lg">
            Ver en Spotify →
          </a>
        </div>
      </div>
      <div className="px-3 py-2">
        {artist.albums_in_calendar.length === 0 ? (
          <p className="text-[#B3B3B3] text-xs text-center py-4">Sin álbumes asignados al calendario</p>
        ) : (
          <div className="space-y-1">
            {artist.albums_in_calendar.map(album => (
              <div key={album.id}
                className={`flex items-center gap-2 p-2 rounded-lg ${
                  album.escuchado ? 'bg-green-900/10' : 'hover:bg-[#222]'
                }`}>
                {album.cover_url ? (
                  <img src={album.cover_url} alt="" className="w-10 h-10 rounded object-cover flex-shrink-0"
                    onError={(e) => {(e.target as HTMLImageElement).src='https://via.placeholder.com/40'}} />
                ) : (
                  <div className="w-10 h-10 rounded bg-[#282828] flex items-center justify-center flex-shrink-0">
                    <span className="text-xs">🎵</span>
                  </div>
                )}
                <div className="min-w-0 flex-1">
                  <div className="text-white text-xs font-medium truncate">{album.titulo}</div>
                  <div className="text-[10px] text-[#B3B3B3]">{album.anio} • {album.fecha}</div>
                </div>
                {album.escuchado && <span className="text-[#1DB954] text-xs flex-shrink-0">✅</span>}
                <a href={album.spotify_url} target="_blank" rel="noopener noreferrer"
                  className="text-[#1DB954] text-xs flex-shrink-0 hover:underline">▶</a>
              </div>
            ))}
          </div>
        )}
      </div>
    </>
  )
}
