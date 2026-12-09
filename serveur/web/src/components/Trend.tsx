import type { Uplink } from '../lib/api'
import { toDate } from '../lib/format'

type Props = {
  uplinks: Uplink[]; low: number; high: number; start: Date; end: Date
  height?: number; accent?: string; alertFrom?: string | null; label: string
}

/** Tendance de la FC : un trait par envoi (du min au max) et la moyenne qui les relie. */
export function Trend({ uplinks, low, high, start, end, height = 72, accent = 'var(--red)', alertFrom, label }: Props) {
  const W = 1000, H = 200, lo = 20, hi = 200
  const x = (iso: string) => ((toDate(iso).getTime() - start.getTime()) / (end.getTime() - start.getTime())) * W
  const y = (v: number) => H - ((Math.max(lo, Math.min(hi, v)) - lo) / (hi - lo)) * H
  const points = uplinks.filter((u) => u.hr_mean !== null)
  const cut = alertFrom ? toDate(alertFrom).getTime() : Infinity
  const isAlert = (u: Uplink) => toDate(u.received_at).getTime() >= cut
  const seg = (u: Uplink) => `M${x(u.received_at).toFixed(1)} ${y(u.hr_max!).toFixed(1)}V${y(u.hr_min!).toFixed(1)}`
  const before = points.filter((u) => !isAlert(u))
  const after = points.filter(isAlert)
  const line = (arr: Uplink[]) => arr.map((u) => `${x(u.received_at).toFixed(1)},${y(u.hr_mean!).toFixed(1)}`).join(' ')
  const bridge = before.length && after.length ? [before[before.length - 1], ...after] : after
  const bar = Math.max(2, Math.min(8, W / Math.max(points.length, 1) * 0.35))
  return (
    <svg role="img" aria-label={label} viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" style={{ width: '100%', height, display: 'block' }}>
      <rect x="0" y={y(high)} width={W} height={y(low) - y(high)} fill="#131518" />
      <path d={before.map(seg).join('')} stroke="#2F343A" strokeWidth={bar} fill="none" />
      <path d={after.map(seg).join('')} stroke={accent} strokeOpacity=".4" strokeWidth={bar} fill="none" />
      <polyline points={line(before)} fill="none" stroke="#8E959E" strokeWidth="1.4" vectorEffect="non-scaling-stroke" strokeLinejoin="round" />
      <polyline points={line(bridge)} fill="none" stroke={accent} strokeWidth="2.2" vectorEffect="non-scaling-stroke" strokeLinejoin="round" />
    </svg>
  )
}
