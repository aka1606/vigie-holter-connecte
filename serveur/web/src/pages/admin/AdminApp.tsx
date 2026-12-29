import { Navigate, Route, Routes } from 'react-router-dom'
import { Layout, type NavItem } from '../../components/Layout'
import { ParcProvider, todosOf, useParc } from './data'
import { Accueil } from './Accueil'
import { Comptes } from './Comptes'
import { Holters } from './Holters'
import { Journal } from './Journal'
import { Patients } from './Patients'

function Screens() {
  const { parc, error } = useParc()
  const nav: NavItem[] = [
    { to: '/', label: "Vue d'ensemble", badge: parc ? todosOf(parc).length : 0 }, { to: '/comptes', label: 'Comptes' },
    { to: '/holters', label: 'Holters' }, { to: '/patients', label: 'Patients' }, { to: '/journal', label: 'Journal' }]
  return (
    <Layout nav={nav}>
      {error && <div className="err" role="alert" style={{ paddingTop: 16 }}>{error}</div>}
      <Routes>
        <Route path="/" element={<Accueil />} />
        <Route path="/comptes" element={<Comptes />} />
        <Route path="/holters" element={<Holters />} />
        <Route path="/patients" element={<Patients />} />
        <Route path="/journal" element={<Journal />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Layout>
  )
}

/** Espace administrateur : comptes, holters et patients, sans aucune donnée médicale. */
export const AdminApp = () => <ParcProvider><Screens /></ParcProvider>
