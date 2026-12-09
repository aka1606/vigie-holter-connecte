import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type Alert, type Uplink } from '../lib/api'
import { usePolling, useAuth } from '../lib/auth'
import { hhmm, KIND_LABEL, minutesBetween, SEVERITY_LABEL, toDate } from '../lib/format'
import { Layout } from '../components/Layout'
import { Trend } from '../components/Trend'
import { BigRate } from '../components/Limits'

const COLOR = { critique: 'var(--red)', importante: 'var(--amber)', info: 'var(--cyan)' } as const

function AlertRow({ a, onDone }: { a: Alert; onDone: () => void }) {
  const { me } = useAuth()
  const [ups, setUps] = useState<Uplink[]>([])
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  const end = new Date(), start = new Date(end.getTime() - 6 * 3600e3)
  useEffect(() => {
    api<Uplink[]>(`/patients/${a.patient_id}/uplinks?start=${start.toISOString()}&end=${end.toISOString()}`).then(setUps).catch(() => setUps([]))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [a.id, a.last_uplink?.received_at])
  const color = COLOR[a.severity]
  const left = a.escalate_at ? minutesBetween(new Date(), toDate(a.escalate_at)) : null
  const ack = async () => {
    setBusy(true); setErr(null)
    try { await api(`/alerts/${a.id}/ack`, { method: 'POST', json: { note: note || null } }); onDone() }
    catch (e) { setErr((e as Error).message) } finally { setBusy(false) }
  }
  const signal = a.kind === 'perte_signal' || a.kind === 'reglage_non_applique'
  const lu = a.last_uplink
  return (
    <article className="row" style={{ padding: '26px 0', display: 'flex', flexWrap: 'wrap', gap: '20px 44px', alignItems: 'center' }}>
      <div style={{ flex: '0 1 220px' }}>
        <div className="caps" style={{ color, display: 'flex', alignItems: 'center', gap: 8 }}><span className="sq" style={{ background: color }} />{SEVERITY_LABEL[a.severity]}</div>
        <Link to={`/patients/${a.patient_id}`} style={{ display: 'block', marginTop: 8, fontSize: 18, fontWeight: 600, color: 'var(--white)', textDecoration: 'none' }}>Patient {a.patient_code}</Link>
        <div className="mono" style={{ marginTop: 6, fontSize: 12.5, color: 'var(--mute2)' }}>{KIND_LABEL[a.kind]} depuis {hhmm(a.started_at)}</div>
        {a.resolved_at && <div className="mono" style={{ fontSize: 12, color: 'var(--green)' }}>revenu dans les limites à {hhmm(a.resolved_at)}</div>}
      </div>
      {signal ? (
        <div className="mono" style={{ flex: '1 1 300px', fontSize: 13, color: 'var(--mute2)' }}>
          {a.kind === 'perte_signal' && lu ? <>dernier message {hhmm(lu.received_at)} ({minutesBetween(toDate(lu.received_at), new Date())} min) · dernière FC {lu.hr_mean ?? '—'}</> : 'le holter n’a pas confirmé le nouveau réglage'}
        </div>
      ) : (
        <>
          <div style={{ flex: '0 0 auto' }}><BigRate value={lu?.hr_mean ?? a.value} low={a.limits?.low ?? 50} high={a.limits?.high ?? 120} color={color} /></div>
          <div style={{ flex: '1 1 240px' }}>
            <Trend uplinks={ups} low={a.limits?.low ?? 50} high={a.limits?.high ?? 120} start={start} end={end} height={64} alertFrom={a.started_at} accent={color} label={`FC des 6 dernières heures du patient ${a.patient_code}`} />
            <div className="mono" style={{ display: 'flex', justifyContent: 'space-between', fontSize: 11.5, color: 'var(--dim)', marginTop: 4 }}><span>−6 h</span><span>limite {a.limit ?? '—'} · valeur {a.value ?? '—'}</span><span>{lu ? hhmm(lu.received_at) : ''}</span></div>
          </div>
        </>
      )}
      <div style={{ flex: '0 1 220px', display: 'flex', flexDirection: 'column', gap: 8 }}>
        {me?.role === 'medecin' && <>
          <input className="field" placeholder="Note (facultatif)" value={note} maxLength={500} onChange={(e) => setNote(e.target.value)} aria-label="Note d'acquittement" style={{ minHeight: 38, fontSize: 13.5 }} />
          <button className="btn primary" disabled={busy} onClick={ack}>Acquitter</button>
        </>}
        <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 13.5 }}>
          <span className="mono" style={{ fontSize: 12, color: 'var(--mute)' }}>
            {a.escalated_at ? <span style={{ color: 'var(--red)' }}>garde prévenue {hhmm(a.escalated_at)}</span> : left !== null ? <>garde à <span style={{ color: 'var(--white)' }}>{hhmm(a.escalate_at!)}</span> · {Math.max(0, left)} min</> : null}
          </span>
          <Link className="link" to={`/patients/${a.patient_id}`}>Dossier</Link>
        </div>
        {err && <div className="err">{err}</div>}
      </div>
    </article>
  )
}

export function Urgences() {
  const { data, error, reload } = usePolling(() => api<Alert[]>('/alerts'), 10000)
  const alerts = data ?? []
  const count = (s: string) => alerts.filter((a) => a.severity === s).length
  useEffect(() => { document.title = alerts.length ? `(${alerts.length}) Urgences · Vigie` : 'Urgences · Vigie' }, [alerts.length])
  return (
    <Layout urgent={alerts.length}>
      <div className="caps" style={{ display: 'flex', flexWrap: 'wrap', gap: '6px 22px', padding: '22px 0 10px', fontSize: 13 }}>
        <span style={{ color: count('critique') ? 'var(--red)' : 'var(--dim)' }}>{count('critique')} CRITIQUE{count('critique') > 1 ? 'S' : ''}</span>
        <span style={{ color: count('importante') ? 'var(--amber)' : 'var(--dim)' }}>{count('importante')} IMPORTANTE{count('importante') > 1 ? 'S' : ''}</span>
        <span style={{ color: 'var(--dim)' }}>{count('info')} INFO</span>
      </div>
      {error && <div className="err">{error}</div>}
      {data && alerts.length === 0 && (
        <div style={{ padding: '80px 0', textAlign: 'center' }}>
          <div style={{ fontSize: 22, color: 'var(--white)', fontWeight: 600 }}>Aucune urgence</div>
          <div style={{ color: 'var(--mute)', marginTop: 6 }}>Tous vos patients sont dans leurs limites. <Link className="link" to="/patients">Voir les patients →</Link></div>
        </div>
      )}
      {alerts.map((a) => <AlertRow key={a.id} a={a} onDone={reload} />)}
    </Layout>
  )
}
