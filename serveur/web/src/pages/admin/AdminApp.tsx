import { Navigate, Route, Routes } from 'react-router-dom'
import { Layout, type NavItem } from '../../components/Layout'
import { ParcProvider, useParc } from './data'
import { Comptes } from './Comptes'
import { Journal } from './Journal'
import { Patients } from './Patients'
import { Holters } from './Holters'

const NAV: NavItem[] = [{ to: '/comptes', label: 'Comptes' }, { to: '/holters', label: 'Holters' }, { to: '/patients', label: 'Patients' }, { to: '/journal', label: 'Journal' }]

function Screens() {
  const { error } = useParc()
  return (
    <Layout nav={NAV}>
      {error && <div className="err" role="alert" style={{ paddingTop: 16 }}>{error}</div>}
      <Routes>
        <Route path="/comptes" element={<Comptes />} />
        <Route path="/holters" element={<Holters />} />
        <Route path="/patients" element={<Patients />} />
        <Route path="/journal" element={<Journal />} />
        <Route path="*" element={<Navigate to="/comptes" replace />} />
      </Routes>
    </Layout>
  )
}

/** Espace administrateur : comptes, holters et patients, sans aucune donnée médicale. */
export const AdminApp = () => <ParcProvider><Screens /></ParcProvider>
