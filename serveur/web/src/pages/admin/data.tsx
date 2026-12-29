import { createContext, useContext, type ReactNode } from 'react'
import { api, type AdminHolter, type AdminPatient, type AdminUser } from '../../lib/api'
import { usePolling } from '../../lib/auth'
import { ago, minutesBetween, toDate } from '../../lib/format'

export type Parc = { users: AdminUser[]; holters: AdminHolter[]; patients: AdminPatient[] }
type Ctx = { parc: Parc | null; error: string | null; reload: () => Promise<void> }
const ParcCtx = createContext<Ctx>(null!)

/** Comptes, holters et patients : chaque écran croise les trois, on les charge donc ensemble. */
export function ParcProvider({ children }: { children: ReactNode }) {
  const { data, error, reload } = usePolling<Parc>(async () => {
    const [users, holters, patients] = await Promise.all([
      api<AdminUser[]>('/admin/users'), api<AdminHolter[]>('/admin/holters'), api<AdminPatient[]>('/admin/patients')])
    return { users, holters, patients }
  }, 20000)
  return <ParcCtx.Provider value={{ parc: data, error, reload }}>{children}</ParcCtx.Provider>
}
export const useParc = () => useContext(ParcCtx)

export const wearerOf = (parc: Parc, h: AdminHolter) => parc.patients.find((p) => p.holter_id === h.id)
export const followedBy = (parc: Parc, u: AdminUser) => parc.patients.filter((p) => p.active && p.referent_id === u.id)
export const seenAgo = (iso: string | null) => (iso ? ago(minutesBetween(toDate(iso), new Date())) : 'jamais')
export const roleName = (r: AdminUser['role']) => (r === 'admin' ? 'Administrateur' : 'Médecin')
export const plural = (n: number, one: string, many: string) => `${n} ${n > 1 ? many : one}`

export type Todo = { key: string; color: string; title: string; text: string; action: string; to: string }

/** Ce qui demande une action de l'administrateur. Sert au tableau de bord et au compteur du menu. */
export function todosOf(parc: Parc): Todo[] {
  const todos: Todo[] = []
  for (const u of parc.users.filter((u) => u.active && u.locked))
    todos.push({ key: `u${u.id}`, color: 'red', title: 'Compte verrouillé', text: `Trop d'échecs de connexion sur le compte de ${u.full_name}.`, action: 'Voir le compte', to: `/comptes?id=${u.id}` })
  for (const h of parc.holters.filter((h) => h.state === 'silencieux')) {
    const who = `${h.label}, porté par ${wearerOf(parc, h)?.display_name},`
    todos.push({ key: `h${h.id}`, color: 'amber', title: 'Holter silencieux', text: h.last_seen_at ? `${who} n'a rien envoyé depuis ${seenAgo(h.last_seen_at).replace('il y a ', '')}.` : `${who} n'a encore rien envoyé.`, action: 'Voir le holter', to: `/holters?id=${h.id}` })
  }
  for (const p of parc.patients.filter((p) => p.active)) {
    if (!p.referent_id) todos.push({ key: `r${p.id}`, color: 'amber', title: 'Patient sans médecin', text: `${p.display_name} n'a pas de médecin référent : ses alertes partent directement à la garde.`, action: 'Désigner', to: `/patients?id=${p.id}` })
    if (!p.holter_id) todos.push({ key: `p${p.id}`, color: 'amber', title: 'Patient sans holter', text: `${p.display_name} n'est pas équipé.`, action: 'Associer', to: `/patients?id=${p.id}` })
  }
  return todos
}
