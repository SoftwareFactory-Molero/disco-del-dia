import { useEffect, type ReactNode } from 'react'
import { motion } from 'framer-motion'

const PATHS = {
  home: 'M3 11l9-8 9 8v9a1 1 0 01-1 1h-5v-6H9v6H4a1 1 0 01-1-1z',
  artists: 'M12 12a4 4 0 100-8 4 4 0 000 8zm-8 9a8 8 0 0116 0z',
  user: 'M12 2a10 10 0 100 20 10 10 0 000-20zm0 4a3.5 3.5 0 110 7 3.5 3.5 0 010-7zm0 14a8 8 0 01-6-2.7c1.5-1.800 3.600-2.800 6-2.800s4.500 1 6 2.800A8 8 0 0112 20z',
  play: 'M8 5v14l11-7z',
  check: 'M9 16.2L4.8 12l-1.4 1.4L9 19 21 7l-1.4-1.4z',
  shuffle: 'M10.59 9.17L5.41 4 4 5.41l5.17 5.17 1.42-1.41zM14.5 4l2.04 2.04L4 18.59 5.41 20 17.96 7.46 20 9.5V4h-5.5zm.33 9.41l-1.41 1.41 3.13 3.13L14.5 20H20v-5.5l-2.04 2.04-3.13-3.13z',
  left: 'M15.4 7.4L14 6l-6 6 6 6 1.4-1.4L10.8 12z',
  right: 'M8.6 16.6L10 18l6-6-6-6-1.4 1.4L13.2 12z',
  close: 'M19 6.4L17.6 5 12 10.6 6.4 5 5 6.4l5.6 5.6L5 17.600 6.400 19l5.600-5.600 5.600 5.600 1.400-1.400-5.600-5.600z',
  plus: 'M19 13h-6v6h-2v-6H5v-2h6V5h2v6h6z',
}

export function Icon({ name, className = 'w-5 h-5' }: { name: keyof typeof PATHS; className?: string }) {
  return <svg viewBox="0 0 24 24" fill="currentColor" className={className} aria-hidden><path d={PATHS[name]} /></svg>
}

export function Cover({ src, className = '', round = false }: { src?: string; className?: string; round?: boolean }) {
  const shape = round ? 'rounded-full' : 'rounded-md'
  return src
    ? <img src={src} alt="" loading="lazy" className={`${shape} object-cover bg-spotify-hover ${className}`} />
    : <div className={`${shape} bg-spotify-hover flex items-center justify-center text-spotify-text ${className}`}>♪</div>
}

/** Hoja a pantalla completa en móvil, diálogo centrado en escritorio. */
export function Sheet({ onClose, children }: { onClose: () => void; children: ReactNode }) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    document.addEventListener('keydown', onKey)
    document.body.style.overflow = 'hidden'
    return () => { document.removeEventListener('keydown', onKey); document.body.style.overflow = '' }
  }, [onClose])

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 bg-black/80 flex items-end md:items-center justify-center md:p-6" onClick={onClose}>
      <motion.div role="dialog" aria-modal="true" initial={{ y: 60 }} animate={{ y: 0 }} exit={{ y: 60 }}
        transition={{ type: 'spring', damping: 30, stiffness: 320 }}
        className="relative w-full md:max-w-3xl h-[94dvh] md:h-auto md:max-h-[90vh] overflow-y-auto overscroll-contain bg-spotify-dark rounded-t-2xl md:rounded-xl"
        onClick={e => e.stopPropagation()}>
        <div className="sticky top-0 z-20 h-0 flex justify-end">
          <button onClick={onClose} aria-label="Cerrar"
            className="m-3 w-9 h-9 rounded-full bg-black/60 hover:bg-black flex items-center justify-center">
            <Icon name="close" />
          </button>
        </div>
        {children}
      </motion.div>
    </motion.div>
  )
}
