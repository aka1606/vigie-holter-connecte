import { useEffect, useState } from 'react'
import { api, type Patient } from '../lib/api'
import { hhmm } from '../lib/format'
import { useToast } from '../lib/toast'

function Stepper({ id, label, value, min, max, onChange }: { id: string; label: string; value: number; min: number; max: number; onChange: (v: number) => void }) {
  const set = (v: number) => onChange(Math.max(min, Math.min(max, v)))
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
      <label htmlFor={id} className="caps" style={{ color: 'var(--mute)' }}>{label}</label>
      <div style={{ display: 'flex', alignItems: 'stretch' }}>
        <button type="button" className="btn" aria-label={`${label} : moins 5`} onClick={() => set(value - 5)} style={{ borderRadius: '6px 0 0 6px', minWidth: 44, padding: 0, fontSize: 20 }}>−</button>
        <input id={id} className="field mono" type="number" inputMode="numeric" min={min} max={max} value={value}
          onChange={(e) => onChange(Number(e.target.value))} style={{ width: 84, textAlign: 'center', fontSize: 22, borderRadius: 0, borderLeft: 0, borderRight: 0 }} />
        <button type="button" className="btn" aria-label={`${label} : plus 5`} onClick={() => set(value + 5)} style={{ borderRadius: '0 6px 6px 0', minWidth: 44, padding: 0, fontSize: 20 }}>+</button>
      </div>
      <span className="mono" style={{ fontSize: 11.5, color: 'var(--dim)' }}>{min}–{max} bpm</span>
    </div>
  )
}

/** Réglages du holter (limites d'alarme et rythme des envois), dans la section « Configuration du Holter » du dossier. */
export function Settings({ p, onSaved }: { p: Patient; onSaved: () => void }) {
  const toast = useToast()
  const [low, setLow] = useState(p.limits.low)
  const [high, setHigh] = useState(p.limits.high)
  const [mode, setMode] = useState<'normal' | 'renforce'>(p.interval_min === 5 ? 'renforce' : 'normal')
  const [duration, setDuration] = useState(120)
  useEffect(() => { setLow(p.limits.low); setHigh(p.limits.high) }, [p.limits.low, p.limits.high])
  useEffect(() => { setMode(p.interval_min === 5 ? 'renforce' : 'normal') }, [p.interval_min])
  const changed = low !== p.limits.low || high !== p.limits.high
  const gapOk = high - low >= 20
  const pending = p.limits.state !== 'applied'
  const quota = p.downlink_quota ?? 10
  const used = p.downlinks_24h ?? 0
  const full = used >= quota

  const sendLimits = async () => {
    try {
      await api(`/patients/${p.id}/limits`, { method: 'PUT', json: { low, high } })
      toast(`Nouvelles limites ${low}–${high} bpm envoyées. Le holter les appliquera après son prochain envoi.`)
      onSaved()
    } catch (e) { toast((e as Error).message, 'err') }
  }
  const sendRhythm = async (m: 'normal' | 'renforce') => {
    try {
      await api(`/patients/${p.id}/rhythm`, { method: 'PUT', json: { mode: m, duration_min: duration } })
      toast(m === 'renforce' ? `Rythme renforcé envoyé (5 min pendant ${duration / 60} h). Le holter le confirmera dans sa prochaine trame.` : 'Retour au rythme normal envoyé au holter.')
      onSaved()
    } catch (e) { toast((e as Error).message, 'err') }
  }

  return (
    <div className="settings">
      <p className="mono" style={{ margin: '0 0 18px', fontSize: 12, color: full ? 'var(--red)' : used >= quota - 2 ? 'var(--amber)' : 'var(--mute)' }}>
        {full
          ? `Quota TTN atteint : ${used} réglages envoyés au holter sur 24 h. Nouvel envoi possible quand les plus anciens sortiront de la fenêtre.`
          : `Réglages envoyés au holter sur 24 h : ${used} / ${quota} (limite du réseau TTN). Les renvois automatiques comptent aussi.`}
      </p>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: '28px 56px' }}>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div style={{ display: 'flex', alignItems: 'baseline', justifyContent: 'space-between', gap: 10, flexWrap: 'wrap' }}>
            <span style={{ fontWeight: 600, color: 'var(--white)' }}>Limites d'alarme</span>
            <span className="mono" style={{ fontSize: 12, color: pending ? 'var(--amber)' : 'var(--green)' }}>
              {pending ? `● en attente du holter (v${p.limits.version})` : `● appliquées par le holter (v${p.limits.version})`}
            </span>
          </div>
          <div style={{ display: 'flex', gap: 18, flexWrap: 'wrap' }}>
            <Stepper id="lim-basse" label="LIMITE BASSE" value={low} min={30} max={100} onChange={setLow} />
            <Stepper id="lim-haute" label="LIMITE HAUTE" value={high} min={80} max={220} onChange={setHigh} />
          </div>
          <div style={{ fontSize: 13.5, color: gapOk ? 'var(--mute2)' : 'var(--red)' }}>
            {gapOk ? <>Alerte si la FC passe sous <b className="mono" style={{ color: 'var(--white)' }}>{low}</b> ou au-dessus de <b className="mono" style={{ color: 'var(--white)' }}>{high}</b> bpm pendant plus de 10 s.</>
              : 'Il faut au moins 20 bpm d’écart entre les deux limites.'}
          </div>
          <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
            <button className="btn primary" disabled={!changed || !gapOk || full} onClick={sendLimits}>Envoyer au holter</button>
            {changed && <button className="btn" onClick={() => { setLow(p.limits.low); setHigh(p.limits.high) }}>Annuler</button>}
          </div>
          <span style={{ fontSize: 12, color: 'var(--dim)' }}>Le holter reçoit le réglage juste après son prochain envoi (≤ {p.interval_min} min) et le confirme à l'envoi suivant.</span>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div style={{ display: 'flex', alignItems: 'baseline', justifyContent: 'space-between', gap: 10, flexWrap: 'wrap' }}>
            <span style={{ fontWeight: 600, color: 'var(--white)' }}>Rythme des envois</span>
            <span className="mono" style={{ fontSize: 12, color: p.rhythm_state === 'pending' ? 'var(--amber)' : p.reinforced_until ? 'var(--cyan)' : 'var(--mute)' }}>
              {p.rhythm_state === 'pending' ? '● en attente du holter'
                : p.reinforced_until ? `● renforcé jusqu'à ${hhmm(p.reinforced_until)}` : '● normal · toutes les 10 min'}
            </span>
          </div>
          <div role="radiogroup" aria-label="Rythme des envois" style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            {(['normal', 'renforce'] as const).map((m) => (
              <label key={m} style={{ flex: '1 1 140px', display: 'flex', alignItems: 'center', gap: 10, minHeight: 48, padding: '0 14px', borderRadius: 6, border: `1px solid ${mode === m ? 'var(--white)' : 'var(--line2)'}`, color: mode === m ? 'var(--white)' : 'var(--mute2)', cursor: 'pointer' }}>
                <input type="radio" name="rythme" checked={mode === m} onChange={() => setMode(m)} />
                <span><b>{m === 'normal' ? 'Normal' : 'Renforcé'}</b><br /><span className="mono" style={{ fontSize: 12 }}>{m === 'normal' ? '1 envoi / 10 min' : '1 envoi / 5 min'}</span></span>
              </label>
            ))}
          </div>
          {mode === 'renforce' && (
            <label style={{ display: 'flex', alignItems: 'center', gap: 10, fontSize: 13.5, color: 'var(--mute2)' }}>Pendant
              <select className="field" value={duration} onChange={(e) => setDuration(Number(e.target.value))} style={{ minHeight: 40 }}>
                <option value={60}>1 heure</option><option value={120}>2 heures</option><option value={360}>6 heures</option>
              </select>puis retour automatique à 10 min</label>
          )}
          <div><button className="btn primary" disabled={full || mode === (p.interval_min === 5 ? 'renforce' : 'normal')} onClick={() => sendRhythm(mode)}>Appliquer</button></div>
          <span style={{ fontSize: 12, color: 'var(--dim)' }}>Le rythme renforcé double la consommation radio : il est limité dans le temps.</span>
        </div>
      </div>
    </div>
  )
}
