import { Fragment, type ReactNode } from 'react'
import type { Disco } from '../lib'
import { duration } from '../lib'

// Render propio y seguro (sin innerHTML) del Markdown que escribe el agente.
function inline(text: string): ReactNode {
  const parts = text.split(/(\*\*[^*]+\*\*|\*[^*\n]+\*|\[[^\]]+\]\(https?:\/\/[^)\s]+\))/g)
  return parts.map((p, i) => {
    const link = p.match(/^\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)$/)
    if (link) return <a key={i} href={link[2]} target="_blank" rel="noopener noreferrer" className="underline">{link[1]}</a>
    if (p.startsWith('**') && p.endsWith('**') && p.length > 4) return <strong key={i} className="text-white font-semibold">{p.slice(2, -2)}</strong>
    if (p.startsWith('*') && p.endsWith('*') && p.length > 2) return <em key={i}>{p.slice(1, -1)}</em>
    return <Fragment key={i}>{p}</Fragment>
  })
}

function blocks(lines: string[]) {
  const out: ReactNode[] = []
  let list: string[] = []
  const flush = () => {
    if (!list.length) return
    out.push(
      <ul key={out.length} className="space-y-3">
        {list.map((l, i) => (
          <li key={i} className="flex gap-3"><span className="mt-[0.6em] w-1.5 h-1.5 rounded-full bg-spotify-green shrink-0" /><span>{inline(l)}</span></li>
        ))}
      </ul>)
    list = []
  }
  for (const raw of lines) {
    const line = raw.trim()
    const item = line.match(/^(?:[-*•]|\d+\.)\s+(.*)$/)
    if (item) { list.push(item[1]); continue }
    flush()
    if (line.startsWith('###')) out.push(<h4 key={out.length} className="text-white font-bold">{inline(line.replace(/^#+\s*/, ''))}</h4>)
    else if (line) out.push(<p key={out.length}>{inline(line)}</p>)
  }
  flush()
  return out
}

function parse(text: string) {
  let ficha = ''
  let sources: string[] = []
  const sections: { title: string; lines: string[] }[] = [{ title: '', lines: [] }]
  for (const line of text.split('\n')) {
    if (/^#\s/.test(line)) continue // el título ya está en la cabecera
    if (/^\**Ficha/i.test(line)) ficha = line.replace(/^\**Ficha[^:]*:\**\s*/i, '')
    else if (/^\**Fuentes/i.test(line) || (sources.length && /https?:\/\//.test(line))) sources = [...sources, ...(line.match(/https?:\/\/[^\s·|<>\]]+/g) ?? [])]
    else if (/^##\s/.test(line)) sections.push({ title: line.replace(/^##\s*/, ''), lines: [] })
    else sections[sections.length - 1].lines.push(line)
  }
  return { ficha, sources, sections: sections.filter(s => s.lines.some(l => l.trim())) }
}

const host = (u: string) => { try { return new URL(u).hostname.replace(/^www\./, '') } catch { return u } }

export default function Report({ text, disc }: { text: string; disc: Disco }) {
  const { ficha, sources, sections } = parse(text)
  const minutes = Math.round(text.split(/\s+/).length / 220)
  const total = disc.canciones.reduce((a, c) => a + (c.duration_ms || 0), 0)

  return (
    <article className="max-w-[40rem] text-[15px] leading-7 text-[#cfcfcf]">
      <p className="text-xs text-spotify-text mb-4">
        {minutes} min de lectura · {disc.canciones.length} temas{total > 0 && ` · ${duration(total)}`}
      </p>
      {ficha && <div className="rounded-lg bg-spotify-surface p-4 mb-8 text-sm leading-6">{inline(ficha)}</div>}
      <div className="space-y-9">
        {sections.map((s, i) => {
          const highlight = /para ti|cómo escucharlo/i.test(s.title)
          return (
            <section key={i} className={highlight ? 'rounded-lg border-l-4 border-spotify-green bg-spotify-surface p-5' : ''}>
              {s.title && <h3 className="text-xl font-bold text-white tracking-tight mb-3">{s.title}</h3>}
              <div className="space-y-4">{blocks(s.lines)}</div>
            </section>
          )
        })}
      </div>
      {sources.length > 0 && (
        <footer className="mt-10 pt-5 border-t border-spotify-hover">
          <h3 className="text-xs font-bold uppercase tracking-widest text-spotify-text mb-3">Fuentes</h3>
          <div className="flex flex-wrap gap-2">
            {sources.map((u, i) => (
              <a key={i} href={u.replace(/[.,;)]+$/, '')} target="_blank" rel="noopener noreferrer"
                className="text-xs px-3 py-1.5 rounded-full bg-spotify-hover hover:bg-[#3a3a3a] text-white">{host(u)}</a>
            ))}
          </div>
        </footer>
      )}
    </article>
  )
}
