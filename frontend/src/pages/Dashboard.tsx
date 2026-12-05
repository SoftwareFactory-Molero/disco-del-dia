export default function Dashboard() {
  return (
    <div className="min-h-screen bg-[#121212] px-4 py-8">
      <div className="max-w-4xl mx-auto">
        <header className="flex items-center justify-between mb-8">
          <h1 className="text-2xl font-bold text-white">🎵 Disco del Día</h1>
          <div className="text-sm text-[#B3B3B3]">Dashboard</div>
        </header>

        <div className="bg-[#181818] rounded-2xl p-8 text-center">
          <div className="text-4xl mb-4">📅</div>
          <h2 className="text-xl font-semibold mb-2">Calendario Semanal</h2>
          <p className="text-[#B3B3B3]">
            Aquí aparecerán los 7 discos de la semana.
          </p>
        </div>
      </div>
    </div>
  )
}
