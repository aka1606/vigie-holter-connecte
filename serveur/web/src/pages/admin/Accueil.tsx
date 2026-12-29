import { useEffect } from 'react'
import { Link } from 'react-router-dom'
import { api, type AuditEntry } from '../../lib/api'
import { usePolling } from '../../lib/auth'
import { plural, todosOf, useParc } from './data'
import { JournalTable } from './Journal'
import { State } from './ui'

export function Accueil() {
  const { parc } = useParc()
  const { data: last, error } = usePolling(() => api<AuditEntry[]>('/audit?limit=5'), 20000)
  useEffect(() => { document.title = "Vue d'ensemble · Vigie" }, [])
  if (!parc) return null
  const todos = todosOf(parc)
  const accounts = parc.users.filter((u) => u.active)
  const doctors = accounts.filter((u) => u.role === 'medecin').length
  const fleet = parc.holters.filter((h) => h.state !== 'retire')
  const free = fleet.filter((h) => h.state === 'libre').length
  const patients = parc.patients.filter((p) => p.active)
  const waiting = patients.filter((p) => !p.holter_id).length
  const total = (n: number) => <span style={{ color: 'var(--dim)' }}>/{n}</span>
  return <>
    <section className="block" style={{ borderTop: 0 }}>
      <div className="block-head"><h2 className="caps">À TRAITER</h2></div>
      {todos.map((t) => (
        <div className="todo" key={t.key}>
          <b><State color={t.color}>{t.title}</State></b><p>{t.text}</p>
          <Link className="btn sm" to={t.to}>{t.action}</Link>
        </div>
      ))}
      {!todos.length && <div className="empty" style={{ padding: '36px 0' }}><div className="empty-title">Rien à traiter</div><div className="empty-sub">Les comptes, les holters et les patients sont en ordre.</div></div>}
    </section>
    <section className="block" style={{ borderTop: 0 }}>
      <div className="block-head"><h2 className="caps">PARC</h2></div>
      <div className="park">
        <Link to="/comptes"><div>Comptes actifs</div><div className="park-n mono">{accounts.length}</div>
          <div className="park-s">{plural(doctors, 'médecin', 'médecins')}, {plural(accounts.length - doctors, 'administrateur', 'administrateurs')}</div></Link>
        <Link to="/holters"><div>Holters portés</div><div className="park-n mono">{fleet.length - free}{total(fleet.length)}</div>
          <div className="park-s">{plural(free, 'holter libre', 'holters libres')}</div></Link>
        <Link to="/patients"><div>Patients équipés</div><div className="park-n mono">{patients.length - waiting}{total(patients.length)}</div>
          <div className="park-s">{waiting ? `${plural(waiting, 'patient attend', 'patients attendent')} un holter` : 'tous les patients actifs ont un holter'}</div></Link>
      </div>
    </section>
    <section className="block" style={{ borderTop: 0 }}>
      <div className="block-head"><h2 className="caps">DERNIÈRES ACTIONS</h2><Link className="link" to="/journal" style={{ fontSize: 13 }}>Voir le journal</Link></div>
      {error && <div className="err" role="alert">{error}</div>}
      {last && <JournalTable entries={last} parc={parc} />}
    </section>
  </>
}
