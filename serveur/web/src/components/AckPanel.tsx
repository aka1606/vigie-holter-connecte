import { useState } from 'react'
import { api } from '../lib/api'
import { useToast } from '../lib/toast'

export const OUTCOMES: [string, string][] = [
  ['appel_ras', 'Patient appelé, RAS'],
  ['consultation', 'Consultation programmée'],
  ['urgences', 'Orienté urgences / 15'],
  ['fausse_alerte', 'Fausse alerte (électrode, artefact)'],
  ['autre', 'Autre'],
]

/** Prise en charge d'une alerte : le médecin indique ce qu'il a fait, en un clic. */
export function AckPanel({ alertId, patient, onDone }: { alertId: number; patient: string; onDone: () => void }) {
  const toast = useToast()
  const [open, setOpen] = useState(false)
  const [outcome, setOutcome] = useState<string | null>(null)
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const submit = async () => {
    if (!outcome) return
    setBusy(true)
    try {
      await api(`/alerts/${alertId}/ack`, { method: 'POST', json: { outcome, note: note || null } })
      toast(`Alerte de ${patient} prise en charge. L'escalade vers la garde est annulée.`)
      onDone()
    } catch (e) { toast((e as Error).message, 'err') } finally { setBusy(false) }
  }
  if (!open) return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
      <button className="btn primary" onClick={() => setOpen(true)} aria-describedby={`ack-help-${alertId}`}>Prendre en charge</button>
      <span id={`ack-help-${alertId}`} style={{ fontSize: 12, color: 'var(--mute)' }}>Arrête l'escalade vers la garde et trace votre décision.</span>
    </div>
  )
  return (
    <fieldset style={{ border: '1px solid var(--line2)', borderRadius: 8, padding: 12, margin: 0, display: 'flex', flexDirection: 'column', gap: 8 }}>
      <legend className="caps" style={{ color: 'var(--mute)', padding: '0 6px' }}>CONDUITE TENUE</legend>
      {OUTCOMES.map(([k, label]) => (
        <label key={k} style={{ display: 'flex', alignItems: 'center', gap: 10, minHeight: 36, padding: '0 10px', borderRadius: 6, border: `1px solid ${outcome === k ? 'var(--white)' : 'var(--line2)'}`, color: outcome === k ? 'var(--white)' : 'var(--mute2)', cursor: 'pointer', fontSize: 13.5 }}>
          <input type="radio" name={`outcome-${alertId}`} value={k} checked={outcome === k} onChange={() => setOutcome(k)} />{label}
        </label>
      ))}
      <input className="field" placeholder="Note (facultatif)" aria-label="Note pour le dossier" value={note} maxLength={500} onChange={(e) => setNote(e.target.value)} style={{ minHeight: 38, fontSize: 13.5 }} />
      <div style={{ display: 'flex', gap: 8 }}>
        <button className="btn primary" style={{ flex: 1 }} disabled={!outcome || busy} onClick={submit}>Confirmer</button>
        <button className="btn" onClick={() => { setOpen(false); setOutcome(null) }}>Annuler</button>
      </div>
      {!outcome && <span style={{ fontSize: 12, color: 'var(--mute)' }}>Choisissez ce que vous avez fait pour confirmer.</span>}
    </fieldset>
  )
}
