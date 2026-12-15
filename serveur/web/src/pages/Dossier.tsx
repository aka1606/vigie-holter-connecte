import { useEffect, useMemo, useState } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
import { api, type Patient, type Uplink } from '../lib/api'
import { usePolling, useAuth } from '../lib/auth'
import { ago, ddmm_hhmm, freshness, hhmm, KIND_LABEL } from '../lib/format'
import { Layout } from '../components/Layout'
import { Trend } from '../components/Trend'
import { BigRate } from '../components/Limits'
import { Heart3D } from '../components/Heart3D'
import { AckForm, OUTCOME_LABEL } from '../components/AckPanel'
import { Settings } from '../components/Settings'
import { EscalationStatus } from './Urgences'
import { SignalBars, SIGNAL_LABEL, signalLevel } from '../components/SignalBars'

const PERIODS = [{ k: '8 h', h: 8 }, { k: '24 h', h: 24 }, { k: '7 j', h: 168 }]
const localInput = (d: Date) => new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16)

function Fact({ label, value, sub }: { label: string; value: React.ReactNode; sub?: React.ReactNode }) {
  return (
    <div className="fact">
      <dt className="caps">{label}</dt>
      <dd><span className="mono fact-v">{value}</span>{sub && <span className="fact-sub">{sub}</span>}</dd>
    </div>
  )
}

export function Dossier() {
  const { id } = useParams()
  const { me } = useAuth()
  const { data: p, error, reload } = usePolling(() => api<Patient>(`/patients/${id}`), 15000, [id])
  const [hours, setHours] = useState<number | null>(8)
  const [range, setRange] = useState(() => ({ start: new Date(Date.now() - 8 * 3600e3), end: new Date() }))
  const [ups, setUps] = useState<Uplink[]>([])
  const [ackOpen, setAckOpen] = useState(false)
  const [acked, setAcked] = useState<{ at: Date; outcome: string } | null>(null)
  const location = useLocation()
  const [cfgOpen, setCfgOpen] = useState(location.hash === '#reglages')

  useEffect(() => { if (hours) setRange({ start: new Date(Date.now() - hours * 3600e3), end: new Date() }) }, [hours, p?.last_uplink?.received_at])
  useEffect(() => {
    api<Uplink[]>(`/patients/${id}/uplinks?start=${range.start.toISOString()}&end=${range.end.toISOString()}`).then(setUps).catch(() => setUps([]))
  }, [id, range])
  useEffect(() => { if (p) document.title = `${p.display_name} · Vigie` }, [p])
  useEffect(() => {
    if (p && location.hash === '#reglages') { setCfgOpen(true); setTimeout(() => document.getElementById('reglages')?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 50) }
  }, [p?.id, location.hash])
  useEffect(() => { setAckOpen(false); setAcked(null) }, [id])

  const fcAlert = p?.open_alerts.find((a) => a.kind.startsWith('fc_'))
  const anyAlert = fcAlert ?? p?.open_alerts[0]
  const stats = useMemo(() => {
    const v = ups.filter((u) => u.hr_mean !== null)
    if (!v.length) return null
    return { mean: Math.round(v.reduce((s, u) => s + u.hr_mean!, 0) / v.length), min: Math.min(...v.map((u) => u.hr_min!)), max: Math.max(...v.map((u) => u.hr_max!)) }
  }, [ups])
  if (error) return <Layout><div className="err" role="alert" style={{ padding: '24px 0' }}>{error}</div></Layout>
  if (!p) return <Layout><div style={{ padding: '24px 0', color: 'var(--mute)' }}>Chargement du dossier…</div></Layout>

  const lu = p.last_uplink
  const lost = p.open_alerts.some((a) => a.kind === 'perte_signal')
  const leadsOff = lu?.state === 'pas_de_signal'
  const outOfRange = lu ? lu.state === 'fc_basse' || lu.state === 'fc_haute' : false
  const fresh = lu ? freshness(lu.received_at, p.interval_min) : null
  const stale = lost || leadsOff || !!fresh?.late
  const color = stale ? 'var(--dim)' : outOfRange ? 'var(--red)' : lu?.hr_mean == null ? 'var(--dim)' : 'var(--green)'
  const sevColor = anyAlert?.severity === 'critique' ? 'var(--red)' : 'var(--amber)'
  const isDoc = me?.role === 'medecin'
  const periodLabel = hours ? PERIODS.find((x) => x.h === hours)!.k : 'période'
  const limitsPending = p.limits.state !== 'applied'
  const rhythmLabel = p.rhythm_state === 'pending' ? 'en attente du holter' : p.reinforced_until ? `renforcé jusqu'à ${hhmm(p.reinforced_until)}` : `normal · ${p.interval_min} min`

  return (
    <Layout>
      <Link to="/patients" className="back">← Patients</Link>

      {/* Zone A : vue clinique */}
      <section aria-label="Vue clinique" className="clinic">
        <header className="clinic-head">
          <div aria-hidden="true" className="avatar">{p.code}</div>
          <div style={{ minWidth: 0 }}>
            <h1>{p.display_name}</h1>
            <div className="clinic-sub">{p.holter ?? 'sans holter'} · référent {p.referent ?? '—'}{p.phone ? ` · ${p.phone}` : ''}</div>
          </div>
          {anyAlert
            ? <div className="caps clinic-sev" style={{ color: sevColor }}><span className="sq" style={{ background: sevColor }} />{anyAlert.severity.toUpperCase()} · {KIND_LABEL[anyAlert.kind]} depuis {hhmm(anyAlert.started_at)}</div>
            : <div className="caps clinic-sev" style={{ color: 'var(--green)' }}><span className="sq" style={{ background: 'var(--green)' }} />Aucune alerte ouverte</div>}
        </header>

        <div className="clinic-grid">
          <div className="vital">
            <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
              {lu?.hr_mean ? <Heart3D bpm={lu.hr_mean} size={84} still={stale} color={stale ? '#5c6168' : outOfRange ? '#e0262f' : '#b8323a'} /> : null}
              <BigRate value={lu?.hr_mean ?? null} low={p.limits.low} high={p.limits.high} color={color} size={96} />
            </div>
            {lu ? (
              <div className="vital-meta mono" style={{ color: fresh!.late ? 'var(--amber)' : undefined }}>
                {leadsOff
                  ? <>Le holter émet (dernier message à {hhmm(lu.received_at)}, {ago(fresh!.age)}) mais ne détecte plus de battement : patch retiré ou électrode décollée.</>
                  : fresh!.late
                  ? <>Mesure ancienne : aucun envoi depuis {hhmm(lu.received_at)} ({ago(fresh!.age)}), attendu toutes les {p.interval_min} min</>
                  : <>Moyenne du dernier envoi, reçu à {hhmm(lu.received_at)} ({ago(fresh!.age)}). Pas une mesure en temps réel.</>}
              </div>
            ) : <div className="vital-meta mono">Aucun envoi reçu de ce holter.</div>}
          </div>

          <dl className="facts">
            <Fact label="Dernier envoi" value={lu ? `${lu.hr_min ?? '—'}–${lu.hr_max ?? '—'}` : '—'} sub={lu ? `min–max de l'envoi de ${hhmm(lu.received_at)}` : undefined} />
            <Fact label={`Moyenne ${periodLabel}`} value={stats?.mean ?? '—'} sub={stats ? `${ups.length} envois` : 'aucun envoi'} />
            <Fact label={`Min–max ${periodLabel}`} value={stats ? `${stats.min}–${stats.max}` : '—'} sub="extrêmes sur la période affichée" />
            <Fact label="Liaison LoRa"
              value={<span style={{ display: 'inline-flex', alignItems: 'center', gap: 10 }}><SignalBars rssi={lu?.rssi} snr={lu?.snr} stale={lost || !!fresh?.late} size={18} />{SIGNAL_LABEL[signalLevel(lu?.rssi, lu?.snr)]}</span>}
              sub={lu?.rssi != null ? `RSSI ${lu.rssi} dBm · SNR ${lu.snr ?? '—'} dB${lost || fresh?.late ? ` · reçu à ${hhmm(lu.received_at)}` : ''}` : 'aucune réception'} />
          </dl>

          <div className="act">
            {anyAlert ? (
              <>
                {isDoc && !ackOpen && <button className="btn primary" onClick={() => setAckOpen(true)}>Prendre en charge</button>}
                {p.phone && <a className="btn" href={`tel:${p.phone}`}>Appeler · {p.phone}</a>}
                <EscalationStatus a={anyAlert} />
              </>
            ) : acked ? (
              <div className="done"><i className="glyph">✓</i>Pris en charge à {acked.at.toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })}<span>{OUTCOME_LABEL[acked.outcome]}</span></div>
            ) : (
              <span className="mono" style={{ fontSize: 12.5, color: 'var(--mute)' }}>Rien à prendre en charge.</span>
            )}
          </div>
        </div>

        {anyAlert && ackOpen && isDoc && (
          <div className="clinic-ack">
            <AckForm alertId={anyAlert.id} patient={p.display_name} onCancel={() => setAckOpen(false)}
              onDone={(outcome) => { setAckOpen(false); setAcked({ at: new Date(), outcome }); reload() }} />
          </div>
        )}
      </section>

      {/* Zone B : analyse des constantes */}
      <section aria-labelledby="h-tendance" className="block">
        <div className="block-head">
          <h2 id="h-tendance" className="caps">Tendance de la FC</h2>
          <div className="period mono">
            <div role="group" aria-label="Période" className="seg">
              {PERIODS.map((x) => <button key={x.k} aria-pressed={hours === x.h} onClick={() => setHours(x.h)}>{x.k}</button>)}
            </div>
            <label className="sr" htmlFor="debut">Début</label>
            <input id="debut" className="field mono" type="datetime-local" value={localInput(range.start)} onChange={(e) => { if (!e.target.value) return; setHours(null); setRange((r) => ({ ...r, start: new Date(e.target.value) })) }} />
            <span aria-hidden="true" style={{ color: 'var(--dim)' }}>→</span>
            <label className="sr" htmlFor="fin">Fin</label>
            <input id="fin" className="field mono" type="datetime-local" value={localInput(range.end)} onChange={(e) => { if (!e.target.value) return; setHours(null); setRange((r) => ({ ...r, end: new Date(e.target.value) })) }} />
          </div>
        </div>
        <Trend axes uplinks={ups} low={p.limits.low} high={p.limits.high} start={range.start} end={range.end} height={240} alertFrom={fcAlert?.started_at}
          label={`Tendance de la FC du ${ddmm_hhmm(range.start.toISOString())} au ${ddmm_hhmm(range.end.toISOString())}`} />
        <p className="legend mono">
          <span><i className="lg-bar" />min–max d'un envoi</span>
          <span><i className="lg-line" />moyenne</span>
          <span><i className="lg-dot" />dernier envoi</span>
          <span><i className="lg-band" />entre les limites</span>
          <span style={{ marginLeft: 'auto' }}>{ups.length} envois du {ddmm_hhmm(range.start.toISOString())} au {ddmm_hhmm(range.end.toISOString())}</span>
        </p>
      </section>

      {/* Zone C : configuration du holter */}
      {isDoc && (
        <details id="reglages" className="block cfg" open={cfgOpen} onToggle={(e) => setCfgOpen((e.target as HTMLDetailsElement).open)}>
          <summary>
            <span className="cfg-title">Configuration du Holter</span>
            <span className="cfg-state mono">
              <span style={{ color: limitsPending ? 'var(--amber)' : 'var(--mute2)' }}>
                limites {p.limits.low}–{p.limits.high} · {limitsPending ? `en attente du holter (v${p.limits.version})` : `appliquées (v${p.limits.version})`}
              </span>
              <span style={{ color: p.rhythm_state === 'pending' ? 'var(--amber)' : p.reinforced_until ? 'var(--cyan)' : 'var(--mute2)' }}>rythme {rhythmLabel}</span>
            </span>
            <span className="chev" aria-hidden="true">{cfgOpen ? '−' : '+'}</span>
          </summary>
          <Settings p={p} onSaved={reload} />
        </details>
      )}

      <details className="block cfg">
        <summary>
          <span className="cfg-title">Historique des envois</span>
          <span className="cfg-state mono"><span>{ups.length} sur la période · 1 envoi / {p.interval_min} min</span></span>
          <span className="chev" aria-hidden="true">+</span>
        </summary>
        <div style={{ overflowX: 'auto', maxHeight: 360, overflowY: 'auto', paddingBottom: 18 }}>
          <table style={{ minWidth: 640, fontSize: 13.5 }}>
            <thead><tr><th>REÇU</th><th>FC MOY.</th><th>MIN–MAX</th><th>ÉTAT</th><th>LIMITES</th><th>RSSI</th><th>SNR</th></tr></thead>
            <tbody>{[...ups].reverse().slice(0, 200).map((u) => {
              const bad = u.state !== 'normal'
              return (
                <tr key={u.received_at}>
                  <td className="mono" style={{ color: 'var(--mute2)' }}>{ddmm_hhmm(u.received_at)}</td>
                  <td className="mono" style={{ color: bad ? 'var(--red)' : 'var(--white)' }}>{u.hr_mean ?? '—'}</td>
                  <td className="mono" style={{ color: 'var(--mute)' }}>{u.hr_min ?? '—'}–{u.hr_max ?? '—'}</td>
                  <td style={{ color: bad ? 'var(--red)' : 'var(--mute2)' }}>{KIND_LABEL[u.state] ?? u.state}</td>
                  <td className="mono" style={{ color: 'var(--mute)' }}>v{u.thr_version ?? '—'}</td>
                  <td className="mono" style={{ color: 'var(--mute)' }}>{u.rssi ?? '—'} dBm</td>
                  <td className="mono" style={{ color: 'var(--mute)' }}>{u.snr ?? '—'} dB</td>
                </tr>)
            })}</tbody>
          </table>
        </div>
      </details>
    </Layout>
  )
}
