import { Navigate, Route, Routes } from 'react-router-dom'
import { Layout, type NavItem } from '../../components/Layout'
import { ParcProvider, useParc } from './data'
import { Comptes } from './Comptes'
import { Holters } from './Holters'

const NAV: NavItem[] = [{ to: '/comptes', label: 'Comptes' }, { to: '/holters', label: 'Holters' }]

function Screens() {
  const { error } = useParc()
  return (
    <Layout nav={NAV}>
      {error && <div className="err" role="alert" style={{ paddingTop: 16 }}>{error}</div>}
      <Routes>
        <Route path="/comptes" element={<Comptes />} />
        <Route path="/holters" element={<Holters />} />
        <Route path="*" element={<Navigate to="/comptes" replace />} />
      </Routes>
    </Layout>
  )
}

/** Espace administrateur : comptes, holters et patients, sans aucune donnée médicale. */
export const AdminApp = () => <ParcProvider><Screens /></ParcProvider>
