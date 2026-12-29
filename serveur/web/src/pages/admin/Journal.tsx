import { useEffect, useState } from 'react'
import { api, type AuditEntry } from '../../lib/api'
import { usePolling } from '../../lib/auth'
import { ddmm_hhmm, EVENT_COLOR, EVENT_LABEL } from '../../lib/format'
import { useParc, type Parc } from './data'
import { Table } from './ui'

const LIMIT = 500
// Mêmes événements que ADMIN_EVENTS côté API.
const EVENTS = ['connexion', 'connexion_echec', 'connexion_refusee', 'mfa_echec', 'compte_verrouille', 'deconnexion',
  'mot_de_passe_change', 'mot_de_passe_echec', 'compte_cree', 'compte_modifie', 'holter_enregistre', 'holter_modifie',
  'patient_cree', 'patient_modifie', 'disponible', 'absent']

function detail(e: AuditEntry, parc: Parc) {
  const d = e.details
  const parts: string[] = []
  if (e.patient_id) parts.push(parc.patients.find((p) => p.id === e.patient_id)?.display_name ?? `patient n° ${e.patient_id}`)
  if (d.compte) parts.push(String(d.compte))
  if (d.role) parts.push(d.role === 'admin' ? 'administrateur' : 'médecin')
  if ('holter' in d) {
    // Les anciennes entrées contiennent le numéro du holter, les nouvelles son identifiant TTN.
    const name = typeof d.holter === 'number' ? parc.holters.find((h) => h.id === d.holter)?.ttn_device_id ?? `n° ${d.holter}` : d.holter
    parts.push(name === null ? 'holter dissocié' : e.event.startsWith('holter_') ? String(name) : `holter ${name}`)
  }
  if ('referent' in d) parts.push(d.referent === null ? 'référent retiré' : `référent ${d.referent}`)
  if (d.nom) parts.push(`renommé « ${d.nom} »`)
  if (d.email) parts.push(`nouvel e-mail ${d.email}`)
  if (d.telephone) parts.push('téléphone modifié')
  if ('retire' in d) parts.push(d.retire ? 'retiré du parc' : 'remis en service')
  if ('actif' in d) parts.push(e.event === 'patient_modifie' ? (d.actif ? 'réactivé' : 'archivé') : (d.actif ? 'réactivé' : 'désactivé'))
  if (d.deverrouille) parts.push('déverrouillé')
  if (d.mfa_reinitialise) parts.push('code réinitialisé')
  if (d.mot_de_passe_reinitialise) parts.push('mot de passe réinitialisé')
  if (d.mfa_active) parts.push('second facteur activé')
  if (d.motif) parts.push(String(d.motif))
  return parts.join(' · ') || '—'
}

export function JournalTable({ entries, parc }: { entries: AuditEntry[]; parc: Parc }) {
  return (
    <Table cols={['HORODATAGE', 'ÉVÉNEMENT', 'PAR', 'DÉTAIL', 'EMPREINTE']} empty="Aucune entrée ne correspond"
      rows={entries.map((e) => (
        <tr key={e.id}>
          <td className="mono" style={{ fontSize: 13, color: 'var(--mute2)' }}>{ddmm_hhmm(e.at)}</td>
          <td><span className="state"><span className="sq" style={{ background: EVENT_COLOR(e.event) }} />{EVENT_LABEL[e.event] ?? e.event}</span></td>
          <td>{e.actor}</td>
          <td className="wide" style={{ color: 'var(--mute2)' }}>{detail(e, parc)}</td>
          <td className="mono" style={{ fontSize: 12, color: 'var(--dim)' }}>{e.hash.slice(0, 8)}</td>
        </tr>))} />
  )
}

export function Journal() {
  const { parc } = useParc()
  const [event, setEvent] = useState('')
  const [who, setWho] = useState('')
  const { data, error } = usePolling(() => api<AuditEntry[]>(`/audit?limit=${LIMIT}${event ? `&event=${event}` : ''}`), 15000, [event])
  const { data: check } = usePolling(() => api<{ intact: boolean; entries: number; first_broken_id: number | null }>('/audit/verify'), 30000)
  useEffect(() => { document.title = 'Journal · Vigie' }, [])
  if (!parc) return null
  const actors = [...new Set([...(data ?? []).map((e) => e.actor), ...(who ? [who] : [])])].sort((a, b) => a.localeCompare(b, 'fr'))
  const select = (label: string, value: string, set: (v: string) => void, all: string, options: [string, string][]) => (
    <label className="caps" style={{ color: 'var(--mute)', display: 'inline-flex', alignItems: 'center', gap: 8, maxWidth: '100%' }}>{label}
      <select className="field" value={value} onChange={(e) => set(e.target.value)} style={{ minHeight: 40, minWidth: 0, fontWeight: 500, letterSpacing: 0 }}>
        <option value="">{all}</option>{options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
      </select></label>
  )
  return <>
    <div className="bar" style={{ justifyContent: 'flex-start' }}>
      {select('TYPE', event, setEvent, 'Tout', EVENTS.map((k) => [k, EVENT_LABEL[k]]))}
      {select('PAR', who, setWho, 'Tous', actors.map((a) => [a, a]))}
    </div>
    <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', gap: '8px 24px', padding: '12px 0', borderTop: '1px solid var(--line)', fontSize: 13 }}>
      <span style={{ color: 'var(--mute2)' }}>Ajout seul · aucune entrée modifiable ni supprimable, administrateur compris</span>
      {check && <span className="mono" style={{ fontSize: 12, color: check.intact ? 'var(--green)' : 'var(--red)' }}>
        {check.intact ? `✓ chaîne d'empreintes intègre · ${check.entries} entrées` : `✗ chaîne rompue à l'entrée ${check.first_broken_id}`}</span>}
    </div>
    {error && <div className="err" role="alert">{error}</div>}
    {data && <JournalTable parc={parc} entries={data.filter((e) => !who || e.actor === who)} />}
    <p className="note">Seuls les événements de comptes et de matériel apparaissent ici{data?.length === LIMIT ? `, limités aux ${LIMIT} plus récents` : ''}. La vérification porte sur le journal entier.</p>
  </>
}
