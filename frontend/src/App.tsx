import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { useState, useEffect } from 'react'
import Landing from './pages/Landing'
import AuthCheck from './components/AuthCheck'

function AppContent() {
  const [isLoggedIn, setIsLoggedIn] = useState(false)

  useEffect(() => {
    const params = new URLSearchParams(window.location.search)
    if (params.get('logged_in') === 'true') {
      setIsLoggedIn(true)
      // Remove query params from URL
      window.history.replaceState({}, document.title, window.location.pathname)
    }
  }, [])

  return (
    <Routes>
      <Route path="/" element={isLoggedIn ? <Navigate to="/dashboard" replace /> : <Landing />} />
      <Route path="/dashboard" element={<AuthCheck />} />
    </Routes>
  )
}

function App() {
  return (
    <BrowserRouter>
      <AppContent />
    </BrowserRouter>
  )
}

export default App
