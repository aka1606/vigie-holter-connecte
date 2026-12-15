import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type Patient, type Uplink } from '../lib/api'
import { usePolling } from '../lib/auth'
import { hhmm, SEVERITY_LABEL } from '../lib/format'
import { Layout } from '../components/Layout'
import { Trend } from '../components/Trend'
import { SignalBars } from '../components/SignalBars'

const COLOR: Record<string, string> = { critique: 'var(--red)', importante: 'var(--amber)', info: 'var(--cyan)', stable: 'var(--green)' }

function Tile({ p }: { p: Patient }) {
  const [ups, setUps] = useState<Uplink[]>([])
  const end = new Date(), start = new Date(end.getTime() - 24 * 3600e3)
  useEffect(() => {
    api<Uplink[]>(`/patients/${p.id}/uplinks?start=${start.toISOString()}&end=${end.toISOString()}`).then(setUps).catch(() => setUps([]))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [p.id, p.last_uplink?.received_at])
  const c = COLOR[p.status]
  const lost = p.open_alerts.some((a) => a.kind === 'perte_signal')
  const leads = p.open_alerts.some((a) => a.kind === 'electrodes')
  const fc = p.open_alerts.find((a) => a.kind.startsWith('fc_'))
  return (
    <Link to={`/patients/${p.id}`} style={{ background: 'var(--bg)', padding: '22px 24px', display: 'flex', flexDirection: 'column', gap: 16, textDecoration: 'none', color: 'var(--txt)' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
        <div aria-hidden="true" style={{ width: 44, height: 44, borderRadius: '50%', background: '#1A1D21', display: 'grid', placeItems: 'center', color: 'var(--mute2)', fontWeight: 600, fontSize: 13, flex: 'none' }}>{p.code}</div>
        <div style={{ flex: 1, minWidth: 0 }}><div style={{ fontWeight: 600, color: 'var(--white)' }}>{p.display_name}</div><div style={{ fontSize: 12.5, color: 'var(--mute)' }}>{p.holter ?? 'sans holter'} · {p.interval_min} min</div></div>
        <span className="caps" style={{ color: c, display: 'inline-flex', alignItems: 'center', gap: 6, alignSelf: 'flex-start', whiteSpace: 'nowrap' }}><span className="sq" style={{ width: 7, height: 7, background: c }} />{lost ? 'INJOIGNABLE' : leads ? 'ÉLECTRODES' : SEVERITY_LABEL[p.status]}</span>
      </div>
      <div style={{ display: 'flex', alignItems: 'flex-end', gap: 18 }}>
        <div style={{ display: 'flex', alignItems: 'flex-start', gap: 8, flex: 'none' }}>
          <span className="mono" style={{ fontSize: 54, lineHeight: .9, fontWeight: 500, letterSpacing: '-.05em', color: lost ? 'var(--dim)' : c }}>{p.last_uplink?.hr_mean ?? '—'}</span>
          <div className="mono" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between', height: 48, fontSize: 11, color: 'var(--mute)', lineHeight: 1 }}><span>{p.limits.high}</span><span>{p.limits.low}</span></div>
        </div>
        <div style={{ flex: 1, minWidth: 80 }}><Trend uplinks={ups} low={p.limits.low} high={p.limits.high} start={start} end={end} height={48} alertFrom={fc?.started_at} accent={c} label={`FC sur 24 h de ${p.display_name}`} /></div>
      </div>
      <div className="mono" style={{ display: 'flex', justifyContent: 'space-between', fontSize: 12, color: 'var(--dim)', borderTop: '1px solid var(--line)', paddingTop: 12 }}>
        <span>dernier envoi <span style={{ color: 'var(--mute2)' }}>{p.last_uplink ? hhmm(p.last_uplink.received_at) : '—'}</span></span>
        <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>LoRa <SignalBars rssi={p.last_uplink?.rssi} snr={p.last_uplink?.snr} stale={lost} size={12} /></span>
        <span>alertes 7 j <span style={{ color: 'var(--mute2)' }}>{p.alerts_7d}</span></span>
      </div>
    </Link>
  )
}

export function Patients() {
  const { data, error } = usePolling(() => api<Patient[]>('/patients'), 20000)
  const [filter, setFilter] = useState<'tous' | 'critique' | 'importante' | 'stable'>('tous')
  const [q, setQ] = useState('')
  useEffect(() => { document.title = 'Patients · Vigie' }, [])
  const list = (data ?? []).filter((p) => (filter === 'tous' || p.status === filter) && (`${p.code} ${p.display_name} ${p.holter}`.toLowerCase().includes(q.toLowerCase())))
  const n = (s: string) => (data ?? []).filter((p) => p.status === s).length
  const tab = (key: typeof filter, label: string, color: string) => (
    <button aria-pressed={filter === key} onClick={() => setFilter(key)} className="caps" style={{ fontSize: 12, minHeight: 40, background: 'none', border: 0, color, opacity: filter === key ? 1 : .7, boxShadow: filter === key ? 'inset 0 -2px 0 var(--white)' : 'none' }}>{label}</button>
  )
  return (
    <Layout>
      <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: '12px 24px', padding: '14px 0 22px' }}>
        <div role="group" aria-label="Filtrer" style={{ display: 'flex', flexWrap: 'wrap', gap: '4px 22px' }}>
          {tab('tous', `TOUS ${data?.length ?? 0}`, 'var(--white)')}{tab('critique', `CRITIQUES ${n('critique')}`, 'var(--red)')}
          {tab('importante', `IMPORTANTES ${n('importante')}`, 'var(--amber)')}{tab('stable', `STABLES ${n('stable')}`, 'var(--green)')}
        </div>
        <input className="field" type="search" placeholder="Patient, holter…" aria-label="Rechercher" value={q} onChange={(e) => setQ(e.target.value)} style={{ width: 240, minHeight: 40 }} />
      </div>
      {error && <div className="err">{error}</div>}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(330px, 1fr))', gap: 1, background: 'var(--line)', border: '1px solid var(--line)' }}>
        {list.map((p) => <Tile key={p.id} p={p} />)}
      </div>
      <p className="mono" style={{ fontSize: 12.5, color: 'var(--dim)', marginTop: 18 }}>tri par urgence · tendance 24 h, un trait par envoi (min–max) · à droite du chiffre : limites d'alarme</p>
    </Layout>
  )
}
