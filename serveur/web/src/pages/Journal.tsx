import { useEffect, useState } from 'react'
import { api, type AuditEntry, type Patient } from '../lib/api'
import { usePolling } from '../lib/auth'
import { ddmm_hhmm, EVENT_COLOR, EVENT_LABEL, hhmm } from '../lib/format'
import { Layout } from '../components/Layout'

function detailText(e: AuditEntry) {
  const d = e.details as Record<string, unknown>
  const parts: string[] = []
  if (d.conduite) parts.push(String(d.conduite))
  if (d.type) parts.push(String(d.type).replace('_', ' '))
  if (d.valeur != null) parts.push(`${d.valeur} bpm (limite ${d.limite})`)
  if (d.avant) parts.push(`${(d.avant as number[]).join('/')} → ${(d.apres as number[]).join('/')}`)
  if (d.motif) parts.push(String(d.motif))
  if (d.intervalle_min) parts.push(`${d.intervalle_min} min`)
  if (d.vers) parts.push(`vers ${d.vers}`)
  return parts.join(' · ')
}

export function Journal() {
  const [patient, setPatient] = useState('')
  const [event, setEvent] = useState('')
  const { data, error } = usePolling(() => api<AuditEntry[]>(`/audit?limit=300${patient ? `&patient_id=${patient}` : ''}${event ? `&event=${event}` : ''}`), 15000, [patient, event])
  const { data: check } = usePolling(() => api<{ intact: boolean; entries: number; first_broken_id: number | null }>('/audit/verify'), 30000)
  const [patients, setPatients] = useState<Patient[]>([])
  useEffect(() => { api<Patient[]>('/patients').then(setPatients).catch(() => {}); document.title = 'Journal · Vigie' }, [])
  const code = (id: number | null) => patients.find((p) => p.id === id)?.display_name ?? (id ? `#${id}` : '—')
  return (
    <Layout>
      <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '12px 24px', padding: '18px 0' }}>
        <label className="caps" style={{ color: 'var(--mute)', display: 'inline-flex', alignItems: 'center', gap: 8 }}>PATIENT
          <select className="field" value={patient} onChange={(e) => setPatient(e.target.value)} style={{ minHeight: 40, fontWeight: 500, letterSpacing: 0 }}>
            <option value="">Tous</option>{patients.map((p) => <option key={p.id} value={p.id}>{p.display_name}</option>)}
          </select></label>
        <label className="caps" style={{ color: 'var(--mute)', display: 'inline-flex', alignItems: 'center', gap: 8 }}>TYPE
          <select className="field" value={event} onChange={(e) => setEvent(e.target.value)} style={{ minHeight: 40, fontWeight: 500, letterSpacing: 0 }}>
            <option value="">Tout</option>{['alerte', 'acquittement', 'escalade', 'limites_modifiees', 'limites_confirmees', 'rythme_modifie', 'connexion', 'connexion_echec'].map((k) => <option key={k} value={k}>{EVENT_LABEL[k]}</option>)}
          </select></label>
      </div>
      <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: '8px 24px', padding: '12px 0', borderTop: '1px solid var(--line)', fontSize: 13 }}>
        <span style={{ color: 'var(--mute2)' }}>Ajout seul · aucune entrée modifiable ni supprimable, administrateur compris</span>
        {check && <span className="mono" style={{ fontSize: 12, color: check.intact ? 'var(--green)' : 'var(--red)' }}>
          {check.intact ? `✓ chaîne d'empreintes intègre · ${check.entries} entrées · ${hhmm(new Date().toISOString())}` : `✗ chaîne rompue à l'entrée ${check.first_broken_id}`}</span>}
      </div>
      {error && <div className="err">{error}</div>}
      <div style={{ overflowX: 'auto' }}>
        <table style={{ minWidth: 900, fontSize: 14 }}>
          <thead><tr><th>HORODATAGE</th><th>PATIENT</th><th>ÉVÉNEMENT</th><th>PAR</th><th>DÉTAIL / NOTE</th><th>EMPREINTE</th></tr></thead>
          <tbody>{(data ?? []).map((e) => (
            <tr key={e.id}>
              <td className="mono" style={{ fontSize: 13, color: 'var(--mute2)', whiteSpace: 'nowrap' }}>{ddmm_hhmm(e.at)}</td>
              <td style={{ color: 'var(--white)', fontWeight: 600, whiteSpace: 'nowrap' }}>{code(e.patient_id)}</td>
              <td><span style={{ display: 'inline-flex', alignItems: 'center', gap: 10 }}><span className="sq" style={{ width: 7, height: 7, background: EVENT_COLOR(e.event) }} />{EVENT_LABEL[e.event] ?? e.event}</span></td>
              <td style={{ color: e.actor === 'Système' ? 'var(--mute)' : 'var(--txt)', whiteSpace: 'nowrap' }}>{e.actor}</td>
              <td style={{ color: 'var(--mute2)' }}>{[detailText(e), (e.details as { note?: string }).note].filter(Boolean).join(' · ') || '—'}</td>
              <td className="mono" style={{ fontSize: 12, color: 'var(--dim)' }}>{e.hash.slice(0, 8)}</td>
            </tr>))}</tbody>
        </table>
      </div>
      <p className="mono" style={{ fontSize: 12.5, color: 'var(--dim)', marginTop: 18 }}>chaque entrée inclut l'empreinte de la précédente : toute modification casse la chaîne et est détectée</p>
    </Layout>
  )
}
