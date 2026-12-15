import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type Alert, type Uplink } from '../lib/api'
import { usePolling } from '../lib/auth'
import { ago, freshness, hhmm, KIND_LABEL, minutesBetween, SEVERITY_LABEL, toDate } from '../lib/format'
import { Layout } from '../components/Layout'
import { Trend } from '../components/Trend'
import { BigRate } from '../components/Limits'
import { AckForm } from '../components/AckPanel'

const COLOR = { critique: 'var(--red)', importante: 'var(--amber)', info: 'var(--cyan)' } as const
const INTERVAL = 10 // rythme normal attendu (min), la liste ne connaît pas le rythme de chaque patient

/** État de l'escalade, en texte : la couleur ne porte jamais seule l'information. */
export function EscalationStatus({ a }: { a: Alert }) {
  const left = a.escalate_at ? minutesBetween(new Date(), toDate(a.escalate_at)) : null
  return (
    <div className="status">
      {a.escalated_at
        ? <span style={{ color: 'var(--red)' }}><i className="glyph">▲</i>Garde prévenue à {hhmm(a.escalated_at)}</span>
        : left !== null
          ? left <= 0
            ? <span style={{ color: 'var(--red)' }}><i className="glyph">▲</i>Garde prévenue imminente</span>
            : <span><i className="glyph" style={{ color: 'var(--mute)' }}>○</i>Garde prévenue dans <b className="mono">{left} min</b></span>
          : null}
      {a.resolved_at && <span style={{ color: 'var(--green)' }}><i className="glyph">✓</i>Revenu dans les limites à {hhmm(a.resolved_at)}</span>}
      <span className="status-sub">Non prise en charge</span>
    </div>
  )
}

function AlertRow({ a, onDone }: { a: Alert; onDone: () => void }) {
  const [ups, setUps] = useState<Uplink[]>([])
  const [ack, setAck] = useState(false)
  const end = new Date(), start = new Date(end.getTime() - 6 * 3600e3)
  useEffect(() => {
    api<Uplink[]>(`/patients/${a.patient_id}/uplinks?start=${start.toISOString()}&end=${end.toISOString()}`).then(setUps).catch(() => setUps([]))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [a.id, a.last_uplink?.received_at])
  const color = COLOR[a.severity]
  const lu = a.last_uplink
  const fcColor = lu && lu.state === 'normal' ? 'var(--green)' : color
  const signal = a.kind === 'perte_signal' || a.kind === 'electrodes' || a.kind === 'reglage_non_applique'
  const mine = a.mine !== false
  const fresh = lu ? freshness(lu.received_at, INTERVAL) : null
  const low = a.limits?.low ?? 50, high = a.limits?.high ?? 120

  return (
    <article className={`alert-row${mine ? ' clickable' : ''}`} style={{ '--sev': color } as React.CSSProperties}>
      <div className="ar-id">
        <div className="caps sev" style={{ color }}><span className="sq" style={{ background: color }} />{SEVERITY_LABEL[a.severity]}</div>
        {mine
          ? <Link to={`/patients/${a.patient_id}`} className="ar-name stretch">Patient {a.patient_code}</Link>
          : <span className="ar-name">Patient {a.patient_code}</span>}
        <div className="ar-kind mono">{KIND_LABEL[a.kind]} depuis {hhmm(a.started_at)}</div>
      </div>

      {signal ? (
        <div className="ar-signal mono">
          {a.kind === 'perte_signal'
            ? <>Plus aucun message du holter{lu ? <> depuis {hhmm(lu.received_at)}, {ago(minutesBetween(toDate(lu.received_at), new Date()))}</> : null}.<br />Holter éteint, batterie vide ou hors de portée de la passerelle.</>
            : a.kind === 'electrodes'
              ? <>Le holter émet toujours{lu ? <> (dernier message {ago(minutesBetween(toDate(lu.received_at), new Date()))})</> : null} mais ne détecte plus de battement.<br />Patch retiré ou électrode décollée.</>
              : 'Le holter n’a pas confirmé le dernier réglage envoyé.'}
        </div>
      ) : (
        <>
          <div className="ar-fc">
            <BigRate value={lu?.hr_mean ?? a.value} low={low} high={high} color={fcColor} size={52} />
            <div className="ar-meta mono" style={{ color: fresh?.late ? 'var(--amber)' : undefined }}>
              {lu ? <>moy. du dernier envoi<br />{fresh!.late ? 'en retard · ' : ''}{ago(fresh!.age)}</> : 'aucun envoi'}
            </div>
          </div>
          <div className="ar-trend">
            <Trend uplinks={ups} low={low} high={high} start={start} end={end} height={64} alertFrom={a.started_at} accent={color} label={`FC des 6 dernières heures du patient ${a.patient_code}`} />
            <div className="ar-axis mono">
              <span>−6 h</span>
              <span title="Valeur extrême de l'envoi qui a déclenché l'alerte">déclenchée : <b>{a.value ?? '—'}</b> {a.kind === 'fc_basse' ? '<' : '>'} limite {a.limit ?? '—'}</span>
              <span>{lu ? hhmm(lu.received_at) : ''}</span>
            </div>
          </div>
        </>
      )}

      <div className="ar-status">
        <EscalationStatus a={a} />
        {mine
          ? <Link to={`/patients/${a.patient_id}#reglages`} className="ar-sub link">Réglages</Link>
          : <div className="ar-sub">
              <span className="mono" style={{ fontSize: 12, color: 'var(--mute)' }}>patient d'un autre médecin</span>
              {!ack && <button className="btn sm" onClick={() => setAck(true)}>Prendre en charge</button>}
            </div>}
      </div>

      {ack && (
        <div className="ar-ack">
          <AckForm alertId={a.id} patient={`Patient ${a.patient_code}`} onCancel={() => setAck(false)} onDone={() => { setAck(false); onDone() }} />
        </div>
      )}
    </article>
  )
}

type Filter = 'tous' | 'critique' | 'importante' | 'info'

export function Urgences() {
  const { data, error, reload } = usePolling(() => api<Alert[]>('/alerts'), 10000)
  const [filter, setFilter] = useState<Filter>('tous')
  const alerts = data ?? []
  const count = (s: string) => alerts.filter((a) => a.severity === s).length
  const shown = alerts.filter((a) => filter === 'tous' || a.severity === filter)
  useEffect(() => { document.title = alerts.length ? `(${alerts.length}) Urgences · Vigie` : 'Urgences · Vigie' }, [alerts.length])
  const tab = (k: Filter, label: string, color: string) => {
    const n = k === 'tous' ? alerts.length : count(k)
    return (
      <button key={k} className="tab" aria-pressed={filter === k} onClick={() => setFilter(k)} disabled={k !== 'tous' && n === 0 && filter !== k}>
        {k !== 'tous' && <span className="sq" style={{ background: n ? color : 'var(--line2)' }} />}
        {label}<span className="mono tab-n">{n}</span>
      </button>
    )
  }
  return (
    <Layout urgent={alerts.length}>
      <div className="toolbar">
        <div role="group" aria-label="Filtrer par gravité" className="tabs">
          {tab('tous', 'Toutes', 'var(--white)')}{tab('critique', 'Critiques', 'var(--red)')}
          {tab('importante', 'Importantes', 'var(--amber)')}{tab('info', 'Info', 'var(--cyan)')}
        </div>
        <span className="mono toolbar-hint">triées par gravité puis échéance d'escalade</span>
      </div>
      {error && <div className="err" role="alert">{error}</div>}
      {!data && !error && <div className="empty"><div className="empty-sub">Chargement des urgences…</div></div>}
      {data && alerts.length === 0 && (
        <div className="empty">
          <div className="empty-title">Aucune urgence</div>
          <div className="empty-sub">Tous vos patients sont dans leurs limites. <Link className="link" to="/patients">Voir les patients →</Link></div>
        </div>
      )}
      {data && alerts.length > 0 && shown.length === 0 && <div className="empty"><div className="empty-sub">Aucune alerte dans cette catégorie.</div></div>}
      <div className="alert-list">{shown.map((a) => <AlertRow key={a.id} a={a} onDone={reload} />)}</div>
    </Layout>
  )
}
