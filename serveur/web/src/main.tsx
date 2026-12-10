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
import { ChangePassword } from './pages/ChangePassword'

function AdminPending() {
  const { logout } = useAuth()
  return (
    <div className="wrap" style={{ paddingTop: 80, maxWidth: 640 }}>
      <h1 style={{ color: 'var(--white)', fontSize: 24 }}>Administration</h1>
      <p style={{ color: 'var(--mute2)' }}>Le compte administrateur gère les comptes, les holters et les associations patient–holter. Il n'a pas accès aux données médicales. Les écrans d'administration arrivent dans la prochaine version.</p>
      <button className="btn" onClick={logout}>Déconnexion</button>
    </div>
  )
}

function App() {
  const { me, loading } = useAuth()
  if (loading) return null
  if (!me) return <Login />
  if (me.must_change_password) return <ChangePassword />
  if (me.role === 'admin') return <AdminPending />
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
