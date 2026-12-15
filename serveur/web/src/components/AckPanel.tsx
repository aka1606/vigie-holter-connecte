import { useEffect, useRef, useState } from 'react'
import { api } from '../lib/api'
import { useToast } from '../lib/toast'

export const OUTCOMES: [string, string][] = [
  ['appel_ras', 'Patient appelé, RAS'],
  ['consultation', 'Consultation programmée'],
  ['urgences', 'Orienté urgences / 15'],
  ['fausse_alerte', 'Fausse alerte (électrode, artefact)'],
  ['autre', 'Autre'],
]
export const OUTCOME_LABEL = Object.fromEntries(OUTCOMES)

/** Prise en charge d'une alerte : le médecin indique ce qu'il a fait. */
export function AckForm({ alertId, patient, onCancel, onDone }: {
  alertId: number; patient: string; onCancel: () => void; onDone: (outcome: string) => void
}) {
  const toast = useToast()
  const [outcome, setOutcome] = useState<string | null>(null)
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  const [confirmDiscard, setConfirmDiscard] = useState(false)
  const first = useRef<HTMLInputElement>(null)
  useEffect(() => { first.current?.focus() }, [])
  const dirty = outcome !== null || note.trim() !== ''

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!outcome) { setErr('Choisissez la conduite tenue.'); return }
    setBusy(true); setErr(null)
    try {
      await api(`/alerts/${alertId}/ack`, { method: 'POST', json: { outcome, note: note.trim() || null } })
      toast(`Alerte de ${patient} prise en charge. L'escalade vers la garde est annulée.`)
      onDone(outcome)
    } catch (e) { setErr((e as Error).message) } finally { setBusy(false) }
  }
  const cancel = () => {
    if (dirty && !confirmDiscard) { setConfirmDiscard(true); return }
    onCancel()
  }

  return (
    <form className="ack" onSubmit={submit} onKeyDown={(e) => { if (e.key === 'Escape') cancel() }}>
      <fieldset>
        <legend className="caps">Conduite tenue</legend>
        <div className="ack-options">
          {OUTCOMES.map(([k, label], i) => (
            <label key={k} className={`choice${outcome === k ? ' on' : ''}`}>
              <input ref={i === 0 ? first : undefined} type="radio" name={`outcome-${alertId}`} value={k}
                checked={outcome === k} onChange={() => { setOutcome(k); setErr(null); setConfirmDiscard(false) }} />
              {label}
            </label>
          ))}
        </div>
      </fieldset>
      <label className="ack-note">
        <span className="caps">Note <span style={{ fontWeight: 500, letterSpacing: 0, textTransform: 'none' }}>(facultatif)</span></span>
        <textarea className="field" rows={2} maxLength={500} value={note} placeholder="Ajoutée au journal du patient"
          onChange={(e) => { setNote(e.target.value); setConfirmDiscard(false) }} />
      </label>
      <div className="ack-actions">
        <button type="submit" className="btn primary" disabled={busy}>{busy ? 'Enregistrement…' : 'Confirmer la prise en charge'}</button>
        <button type="button" className="btn" onClick={cancel}>{confirmDiscard ? 'Abandonner la saisie' : 'Annuler'}</button>
        <span className="ack-hint" role={err ? 'alert' : undefined} style={{ color: err ? 'var(--red)' : undefined }}>
          {err ?? (confirmDiscard ? 'La saisie sera perdue. Cliquez à nouveau pour confirmer.' : 'Arrête l’escalade vers la garde et trace votre décision.')}
        </span>
      </div>
    </form>
  )
}
