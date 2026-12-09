import { useEffect, useMemo, useState } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
import { api, type Patient, type Uplink } from '../lib/api'
import { usePolling, useAuth } from '../lib/auth'
import { ddmm_hhmm, hhmm, KIND_LABEL, minutesBetween, toDate } from '../lib/format'
import { Layout } from '../components/Layout'
import { Trend } from '../components/Trend'
import { BigRate } from '../components/Limits'
import { Heart3D } from '../components/Heart3D'
import { AckPanel } from '../components/AckPanel'
import { Settings } from '../components/Settings'

const PERIODS = [{ k: '8 h', h: 8 }, { k: '24 h', h: 24 }, { k: '7 j', h: 168 }]
const localInput = (d: Date) => new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16)

export function Dossier() {
  const { id } = useParams()
  const { me } = useAuth()
  const { data: p, error, reload } = usePolling(() => api<Patient>(`/patients/${id}`), 15000, [id])
  const [hours, setHours] = useState<number | null>(8)
  const [range, setRange] = useState(() => ({ start: new Date(Date.now() - 8 * 3600e3), end: new Date() }))
  const [ups, setUps] = useState<Uplink[]>([])
  const location = useLocation()

  useEffect(() => { if (hours) setRange({ start: new Date(Date.now() - hours * 3600e3), end: new Date() }) }, [hours, p?.last_uplink?.received_at])
  useEffect(() => {
    api<Uplink[]>(`/patients/${id}/uplinks?start=${range.start.toISOString()}&end=${range.end.toISOString()}`).then(setUps).catch(() => setUps([]))
  }, [id, range])
  useEffect(() => { if (p) document.title = `${p.display_name} · Vigie` }, [p])
  useEffect(() => {
    if (p && location.hash === '#reglages') document.getElementById('reglages')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }, [p?.id, location.hash])

  const fcAlert = p?.open_alerts.find((a) => a.kind.startsWith('fc_'))
  const anyAlert = fcAlert ?? p?.open_alerts[0]
  const stats = useMemo(() => {
    const v = ups.filter((u) => u.hr_mean !== null)
    if (!v.length) return null
    return { mean: Math.round(v.reduce((s, u) => s + u.hr_mean!, 0) / v.length), min: Math.min(...v.map((u) => u.hr_min!)), max: Math.max(...v.map((u) => u.hr_max!)) }
  }, [ups])
  if (error) return <Layout><div className="err" style={{ padding: '24px 0' }}>{error}</div></Layout>
  if (!p) return <Layout><div style={{ padding: '24px 0', color: 'var(--mute)' }}>Chargement…</div></Layout>

  const lu = p.last_uplink
  const outOfRange = lu ? lu.state === 'fc_basse' || lu.state === 'fc_haute' : false
  const color = outOfRange ? 'var(--red)' : lu?.hr_mean == null ? 'var(--dim)' : 'var(--green)'
  const isDoc = me?.role === 'medecin'
  const summary = (title: string, meta: string) => (
    <summary style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'baseline', gap: '4px 18px', padding: '18px 0' }}>
      <span style={{ fontWeight: 600, color: 'var(--white)' }}>{title}</span><span className="mono" style={{ fontSize: 12.5, color: 'var(--mute)' }}>{meta}</span>
    </summary>
  )

  return (
    <Layout>
      <Link to="/patients" style={{ display: 'inline-block', padding: '18px 0 6px', fontSize: 13.5, fontWeight: 600, color: 'var(--mute)', textDecoration: 'none' }}>← Patients</Link>
      <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '12px 18px', paddingBottom: 22 }}>
        <div aria-hidden="true" style={{ width: 56, height: 56, borderRadius: '50%', background: '#1A1D21', display: 'grid', placeItems: 'center', color: 'var(--mute2)', fontWeight: 600 }}>{p.code}</div>
        <div>
          <h1 style={{ margin: 0, fontSize: 26, fontWeight: 600, color: 'var(--white)' }}>{p.display_name}</h1>
          <div style={{ fontSize: 13.5, color: 'var(--mute)' }}>{p.holter ?? 'sans holter'} · référent {p.referent ?? '—'}{p.phone ? ` · ${p.phone}` : ''}</div>
        </div>
        {anyAlert && <span className="caps" style={{ marginLeft: 'auto', color: anyAlert.severity === 'critique' ? 'var(--red)' : 'var(--amber)', display: 'inline-flex', alignItems: 'center', gap: 8 }}>
          <span className="sq" style={{ background: anyAlert.severity === 'critique' ? 'var(--red)' : 'var(--amber)' }} />{anyAlert.severity.toUpperCase()} · {KIND_LABEL[anyAlert.kind].toUpperCase()} DEPUIS {hhmm(anyAlert.started_at)}{anyAlert.resolved_at ? ` · REVENU DANS LES LIMITES À ${hhmm(anyAlert.resolved_at)}` : ''}</span>}
      </div>

      <section aria-label="Fréquence cardiaque" style={{ borderTop: '1px solid var(--line)', padding: '24px 0', display: 'flex', flexWrap: 'wrap', gap: '24px 44px', alignItems: 'center' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 14, flex: 'none' }}>
          {lu?.hr_mean ? <Heart3D bpm={lu.hr_mean} size={110} color={outOfRange ? '#e0262f' : '#b8323a'} /> : null}
          <BigRate value={lu?.hr_mean ?? null} low={p.limits.low} high={p.limits.high} color={color} size={100} />
        </div>
        <div style={{ flex: '1 1 260px', display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))', gap: '14px 24px', fontSize: 12, color: 'var(--mute)' }}>
          <div>MOY. PÉRIODE<div className="mono" style={{ fontSize: 20, color: 'var(--white)' }}>{stats?.mean ?? '—'}</div></div>
          <div>MIN – MAX<div className="mono" style={{ fontSize: 20, color: 'var(--white)' }}>{stats ? `${stats.min}–${stats.max}` : '—'}</div></div>
          <div>DERNIER ENVOI<div className="mono" style={{ fontSize: 20, color: 'var(--white)' }}>{lu ? hhmm(lu.received_at) : '—'} <span style={{ fontSize: 13, color: 'var(--mute)' }}>{lu ? `${minutesBetween(toDate(lu.received_at), new Date())} min` : ''}</span></div></div>
          <div>LIAISON LORA<div className="mono" style={{ fontSize: 20, color: 'var(--white)', whiteSpace: 'nowrap' }}>{lu?.rssi ?? '—'} <span style={{ fontSize: 13, color: 'var(--mute)' }}>dBm · SNR {lu?.snr ?? '—'} dB</span></div></div>
        </div>
        {anyAlert && (
          <div style={{ flex: '0 1 280px', display: 'flex', flexDirection: 'column', gap: 10 }}>
            {isDoc && <AckPanel alertId={anyAlert.id} patient={p.display_name} onDone={reload} />}
            {p.phone && <a className="btn" href={`tel:${p.phone}`}>Appeler le patient · {p.phone}</a>}
            <div className="mono" style={{ fontSize: 12, color: anyAlert.escalated_at ? 'var(--red)' : 'var(--mute)' }}>{anyAlert.escalated_at ? `garde prévenue à ${hhmm(anyAlert.escalated_at)}` : anyAlert.escalate_at ? `sans prise en charge, garde prévenue à ${hhmm(anyAlert.escalate_at)}` : ''}</div>
          </div>
        )}
      </section>
      {lu?.hr_mean ? <p className="mono" style={{ margin: '-10px 0 18px', fontSize: 11.5, color: 'var(--dim)' }}>le cœur bat au rythme de la FC moyenne du dernier envoi ({hhmm(lu.received_at)}), pas en temps réel</p> : null}
      {isDoc && <Settings p={p} onSaved={reload} />}

      <section aria-label="Tendance" style={{ borderTop: '1px solid var(--line)', padding: '22px 0 26px' }}>
        <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center', gap: 12, marginBottom: 14 }}>
          <span className="caps" style={{ color: 'var(--mute)' }}>TENDANCE FC</span>
          <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 16, fontSize: 13 }} className="mono">
            {PERIODS.map((x) => <button key={x.k} aria-pressed={hours === x.h} onClick={() => setHours(x.h)} style={{ background: 'none', border: 0, minHeight: 36, color: hours === x.h ? 'var(--white)' : 'var(--mute)', boxShadow: hours === x.h ? 'inset 0 -2px 0 var(--white)' : 'none' }}>{x.k}</button>)}
            <label className="sr" htmlFor="debut">Début</label>
            <input id="debut" className="field mono" type="datetime-local" value={localInput(range.start)} onChange={(e) => { setHours(null); setRange((r) => ({ ...r, start: new Date(e.target.value) })) }} style={{ minHeight: 36, fontSize: 12.5 }} />
            <span style={{ color: 'var(--dim)' }}>→</span>
            <label className="sr" htmlFor="fin">Fin</label>
            <input id="fin" className="field mono" type="datetime-local" value={localInput(range.end)} onChange={(e) => { setHours(null); setRange((r) => ({ ...r, end: new Date(e.target.value) })) }} style={{ minHeight: 36, fontSize: 12.5 }} />
          </div>
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: '30px minmax(0, 1fr)', gap: 8 }}>
          <div className="mono" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between', height: 220, fontSize: 11, color: 'var(--dim)', textAlign: 'right' }}><span>200</span><span>155</span><span>110</span><span>65</span><span>20</span></div>
          <Trend uplinks={ups} low={p.limits.low} high={p.limits.high} start={range.start} end={range.end} height={220} alertFrom={fcAlert?.started_at} label={`Tendance de la FC du ${ddmm_hhmm(range.start.toISOString())} au ${ddmm_hhmm(range.end.toISOString())}`} />
        </div>
        <div className="mono" style={{ display: 'flex', justifyContent: 'space-between', fontSize: 11, color: 'var(--dim)', marginTop: 6, paddingLeft: 38 }}><span>{ddmm_hhmm(range.start.toISOString())}</span><span>{ups.length} envois</span><span>{ddmm_hhmm(range.end.toISOString())}</span></div>
      </section>

      <details open style={{ borderTop: '1px solid var(--line)' }}>
        {summary('Historique des envois', `${ups.length} sur la période · 1 envoi / ${p.interval_min} min`)}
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
