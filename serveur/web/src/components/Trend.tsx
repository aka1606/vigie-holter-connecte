import type { Uplink } from '../lib/api'
import { hhmm, toDate } from '../lib/format'

type Props = {
  uplinks: Uplink[]; low: number; high: number; start: Date; end: Date
  height?: number; accent?: string; alertFrom?: string | null; label: string
  /** Axes, limites chiffrées et repère du dernier envoi (vue détaillée). */
  axes?: boolean
}

const LO = 20, HI = 200
const pct = (v: number) => ((Math.max(LO, Math.min(HI, v)) - LO) / (HI - LO)) * 100

/** Graduations horaires lisibles selon la durée affichée. */
function ticks(start: Date, end: Date): Date[] {
  const span = end.getTime() - start.getTime()
  const h = 3600e3
  const step = span <= 9 * h ? h : span <= 26 * h ? 3 * h : span <= 8 * 24 * h ? 24 * h : 7 * 24 * h
  const first = new Date(start)
  if (step >= 24 * h) first.setHours(0, 0, 0, 0)
  else first.setMinutes(0, 0, 0)
  const out: Date[] = []
  for (let t = first.getTime(); t <= end.getTime(); t += step) if (t >= start.getTime()) out.push(new Date(t))
  return out
}

/** Tendance de la FC : un trait par envoi (du min au max) et la moyenne qui les relie. */
export function Trend({ uplinks, low, high, start, end, height = 72, accent = 'var(--red)', alertFrom, label, axes = false }: Props) {
  const W = 1000, H = 200
  const span = end.getTime() - start.getTime()
  const xr = (iso: string) => (toDate(iso).getTime() - start.getTime()) / span
  const x = (iso: string) => xr(iso) * W
  const y = (v: number) => H - (pct(v) / 100) * H
  const points = uplinks.filter((u) => u.hr_mean !== null)
  const cut = alertFrom ? toDate(alertFrom).getTime() : Infinity
  const isAlert = (u: Uplink) => toDate(u.received_at).getTime() >= cut
  const seg = (u: Uplink) => `M${x(u.received_at).toFixed(1)} ${y(u.hr_max!).toFixed(1)}V${y(u.hr_min!).toFixed(1)}`
  const before = points.filter((u) => !isAlert(u))
  const after = points.filter(isAlert)
  const line = (arr: Uplink[]) => arr.map((u) => `${x(u.received_at).toFixed(1)},${y(u.hr_mean!).toFixed(1)}`).join(' ')
  const bridge = before.length && after.length ? [before[before.length - 1], ...after] : after
  const bar = Math.max(2, Math.min(8, W / Math.max(points.length, 1) * 0.35))
  const last = points[points.length - 1]
  const lastOut = last && (last.hr_mean! < low || last.hr_mean! > high)

  const svg = (
    <svg role="img" aria-label={label} viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" style={{ width: '100%', height, display: 'block' }}>
      <rect x="0" y={y(high)} width={W} height={y(low) - y(high)} fill="#121417" />
      {axes && [40, 80, 120, 160].map((v) => <line key={v} x1="0" x2={W} y1={y(v)} y2={y(v)} stroke="#16181C" strokeWidth="1" vectorEffect="non-scaling-stroke" />)}
      {axes && [low, high].map((v) => <line key={`l${v}`} x1="0" x2={W} y1={y(v)} y2={y(v)} stroke="#4A4F57" strokeWidth="1" strokeDasharray="4 4" vectorEffect="non-scaling-stroke" />)}
      <path d={before.map(seg).join('')} stroke="#2F343A" strokeWidth={bar} fill="none" />
      <path d={after.map(seg).join('')} stroke={accent} strokeOpacity=".4" strokeWidth={bar} fill="none" />
      <polyline points={line(before)} fill="none" stroke="#8E959E" strokeWidth="1.4" vectorEffect="non-scaling-stroke" strokeLinejoin="round" />
      <polyline points={line(bridge)} fill="none" stroke={accent} strokeWidth="2.2" vectorEffect="non-scaling-stroke" strokeLinejoin="round" />
    </svg>
  )
  if (!axes) return svg

  return (
    <div className="trend">
      <div className="trend-y mono" aria-hidden="true" style={{ height }}>
        {[200, 160, 120, 80, 40].map((v) => <span key={v} style={{ top: `${100 - pct(v)}%` }}>{v}</span>)}
      </div>
      <div className="trend-plot" style={{ height }}>
        {svg}
        <span className="trend-lim mono" aria-hidden="true" style={{ top: `${100 - pct(high)}%` }}>limite haute {high}</span>
        <span className="trend-lim mono" aria-hidden="true" style={{ top: `${100 - pct(low)}%` }}>limite basse {low}</span>
        {last && (
          <span className="trend-last" aria-hidden="true" style={{ left: `${xr(last.received_at) * 100}%`, top: `${100 - pct(last.hr_mean!)}%`, background: lastOut ? accent : 'var(--txt)' }} />
        )}
        {!points.length && <div className="trend-empty">Aucun envoi sur cette période</div>}
      </div>
      <div />
      <div className="trend-x mono" aria-hidden="true">
        {ticks(start, end).map((t) => (
          <span key={t.getTime()} style={{ left: `${((t.getTime() - start.getTime()) / span) * 100}%` }}>
            {span > 26 * 3600e3 ? t.toLocaleDateString('fr-FR', { day: '2-digit', month: '2-digit' }) : hhmm(t.toISOString())}
          </span>
        ))}
      </div>
    </div>
  )
}
