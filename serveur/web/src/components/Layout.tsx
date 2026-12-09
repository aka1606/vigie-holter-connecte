import { useEffect, useState, type ReactNode } from 'react'
import { NavLink } from 'react-router-dom'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { Logo } from './Logo'

export function Layout({ children, urgent }: { children: ReactNode; urgent?: number }) {
  const { me, logout, setMe } = useAuth()
  const [clock, setClock] = useState(() => new Date())
  useEffect(() => { const t = setInterval(() => setClock(new Date()), 1000); return () => clearInterval(t) }, [])
  const toggle = async () => {
    if (!me) return
    const r = await api<{ available: boolean }>('/me/availability', { method: 'PUT', json: { available: !me.available } })
    setMe({ ...me, available: r.available })
  }
  const nav = (to: string, label: string, badge?: number) => (
    <NavLink to={to} end style={({ isActive }) => ({ textDecoration: 'none', color: isActive ? 'var(--white)' : 'var(--mute)', fontWeight: isActive ? 600 : 500, padding: '6px 0', boxShadow: isActive ? 'inset 0 -2px 0 var(--white)' : 'none' })}>
      {label}{badge ? <span className="mono" style={{ fontSize: 12, color: 'var(--red)', marginLeft: 6 }}>{badge}</span> : null}
    </NavLink>
  )
  return (
    <div style={{ minHeight: '100vh' }}>
      <header className="wrap" style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: '12px 24px', paddingTop: 20, paddingBottom: 16, borderBottom: '1px solid var(--line)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 36, flexWrap: 'wrap' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, fontWeight: 700, fontSize: 17, color: 'var(--white)' }}><Logo />Vigie</div>
          <nav aria-label="Navigation" style={{ display: 'flex', gap: 26, fontSize: 14.5 }}>
            {nav('/', 'Urgences', urgent)}{nav('/patients', 'Patients')}{nav('/journal', 'Journal')}
          </nav>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 18, fontSize: 13, color: 'var(--mute)' }}>
          <span className="mono">{clock.toLocaleTimeString('fr-FR')}</span>
          {me?.role === 'medecin' && (
            <button className="link" onClick={toggle} title="Absent : vos nouvelles alertes vont directement à la garde" style={{ display: 'inline-flex', alignItems: 'center', gap: 7, fontWeight: 500, color: 'var(--mute2)' }}>
              <span style={{ width: 6, height: 6, borderRadius: '50%', background: me.available ? 'var(--green)' : 'var(--amber)' }} />
              {me.full_name} · {me.available ? 'disponible' : 'absent'}
            </button>
          )}
          {me?.role === 'admin' && <span>{me.full_name}</span>}
          <button className="link" onClick={logout} style={{ fontWeight: 500, color: 'var(--mute)' }}>Déconnexion</button>
        </div>
      </header>
      <main className="wrap" style={{ paddingTop: 8, paddingBottom: 56 }}>{children}</main>
    </div>
  )
}
