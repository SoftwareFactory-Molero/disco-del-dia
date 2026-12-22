import { useEffect, useState } from 'react'
import { AnimatePresence } from 'framer-motion'
import { api, type Artist } from '../lib'
import { Cover, Icon, Sheet } from './ui'

const SORTS = [['nombre', 'asc', 'Nombre'], ['total_days', 'desc', 'Más en calendario'], ['listened_count', 'desc', 'Más escuchados']] as const

export default function ArtistsView({ version, onError }: { version: number; onError: (m: string) => void }) {
  const [list, setList] = useState<Artist[]>([])
  const [pages, setPages] = useState(1)
  const [total, setTotal] = useState<number | null>(null)
  const [page, setPage] = useState(1)
  const [sort, setSort] = useState(0)
  const [search, setSearch] = useState('')
  const [selected, setSelected] = useState<Artist | null>(null)

  useEffect(() => {
    let alive = true
    const [field, order] = SORTS[sort]
    const q = new URLSearchParams({ sort: field, order, page: String(page), per_page: '50' })
    if (search.trim()) q.set('search', search.trim())
    api(`/artists?${q}`).then(r => {
      if (!alive) return
      setList(r.data); setTotal(r.pagination.total); setPages(r.pagination.total_pages)
    }).catch(e => alive && onError(e.message))
    return () => { alive = false }
  }, [page, sort, search, version, onError])

  const open = (id: number) => api<Artist>(`/artists/${id}/detail`).then(setSelected).catch(e => onError(e.message))

  return (
    <div>
      <h2 className="text-2xl font-bold mb-4">Artistas {total !== null && <span className="text-spotify-text font-normal text-base">{total}</span>}</h2>
      <div className="flex flex-col sm:flex-row gap-3 mb-4">
        <input value={search} onChange={e => { setSearch(e.target.value); setPage(1) }} placeholder="Buscar artista" aria-label="Buscar artista"
          className="flex-1 bg-[#242424] rounded-full px-5 py-2.5 text-base md:text-sm outline-none focus:ring-2 focus:ring-white" />
        <div className="flex gap-2 overflow-x-auto">
          {SORTS.map(([, , label], i) => (
            <button key={label} onClick={() => { setSort(i); setPage(1) }}
              className={`whitespace-nowrap rounded-full px-4 py-2 text-sm font-semibold ${sort === i ? 'bg-white text-black' : 'bg-[#242424] hover:bg-[#333]'}`}>{label}</button>
          ))}
        </div>
      </div>

      {total === 0 && (
        <p className="text-center text-sm text-spotify-text py-16">
          {search ? `Nada para «${search}»` : 'Aún no hay artistas. Impórtalos desde Perfil.'}
        </p>
      )}
      <ul className="lg:grid lg:grid-cols-2 lg:gap-x-4">
        {list.map(a => (
          <li key={a.id}>
            <button onClick={() => open(a.id)} className="w-full flex items-center gap-3 p-2 rounded-md hover:bg-spotify-hover text-left">
              <Cover src={a.cover_url} round className="w-12 h-12 shrink-0" />
              <span className="flex-1 min-w-0">
                <span className="block font-semibold truncate">{a.nombre}</span>
                <span className="block text-xs text-spotify-text">{a.total_days} días · {a.listened_count} escuchados</span>
              </span>
              <Icon name="right" className="w-5 h-5 text-spotify-text" />
            </button>
          </li>
        ))}
      </ul>

      {pages > 1 && (
        <div className="flex items-center justify-center gap-4 py-6 text-sm text-spotify-text">
          <button className="icon-btn disabled:opacity-30" disabled={page === 1} onClick={() => setPage(page - 1)} aria-label="Anterior"><Icon name="left" /></button>
          {page} / {pages}
          <button className="icon-btn disabled:opacity-30" disabled={page === pages} onClick={() => setPage(page + 1)} aria-label="Siguiente"><Icon name="right" /></button>
        </div>
      )}

      <AnimatePresence>
        {selected && (
          <Sheet onClose={() => setSelected(null)}>
            <div className="flex flex-col items-center text-center px-5 pt-12 pb-6 bg-gradient-to-b from-[#333] to-spotify-dark">
              <Cover src={selected.cover_url?.replace(/160x160|320x320/, '640x640')} round className="w-40 h-40 shadow-2xl" />
              <h2 className="text-3xl font-black mt-4">{selected.nombre}</h2>
              <p className="text-xs text-spotify-text mt-1">{(selected.genres ?? []).slice(0, 4).join(' · ')}</p>
              <a href={`https://open.spotify.com/artist/${selected.spotify_id}`} target="_blank" rel="noopener noreferrer" className="btn-ghost mt-4">Abrir en Spotify</a>
            </div>
            <ul className="px-3 pb-8">
              {selected.albums_in_calendar.map((al, i) => (
                <li key={`${al.id}-${i}`}>
                  <a href={al.spotify_url} target="_blank" rel="noopener noreferrer" className="flex items-center gap-3 p-2 rounded-md hover:bg-spotify-hover">
                    <Cover src={al.cover_url} className="w-12 h-12 shrink-0" />
                    <span className="flex-1 min-w-0">
                      <span className="block text-sm font-semibold truncate">{al.titulo}</span>
                      <span className="block text-xs text-spotify-text">{al.anio} · {al.fecha}</span>
                    </span>
                    {al.escuchado && <Icon name="check" className="w-4 h-4 text-spotify-green" />}
                  </a>
                </li>
              ))}
              {!selected.albums_in_calendar.length && <p className="text-center text-sm text-spotify-text py-6">Todavía no ha salido en tu calendario.</p>}
            </ul>
          </Sheet>
        )}
      </AnimatePresence>
    </div>
  )
}
