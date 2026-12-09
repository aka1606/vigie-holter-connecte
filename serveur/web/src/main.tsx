import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import '@fontsource/ibm-plex-sans/400.css'
import '@fontsource/ibm-plex-sans/500.css'
import '@fontsource/ibm-plex-sans/600.css'
import '@fontsource/ibm-plex-sans/700.css'
import '@fontsource/ibm-plex-mono/500.css'
import '@fontsource/ibm-plex-mono/600.css'
import './styles.css'
import { AuthProvider, useAuth } from './lib/auth'
import { ToastProvider } from './lib/toast'
import { Login } from './pages/Login'
import { Urgences } from './pages/Urgences'
import { Patients } from './pages/Patients'
import { Dossier } from './pages/Dossier'
import { Journal } from './pages/Journal'

function App() {
  const { me, loading } = useAuth()
  if (loading) return null
  if (!me) return <Login />
  return (
    <Routes>
      <Route path="/" element={<Urgences />} />
      <Route path="/patients" element={<Patients />} />
      <Route path="/patients/:id" element={<Dossier />} />
      <Route path="/journal" element={<Journal />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

createRoot(document.getElementById('root')!).render(
  <StrictMode><BrowserRouter><AuthProvider><ToastProvider><App /></ToastProvider></AuthProvider></BrowserRouter></StrictMode>,
)
