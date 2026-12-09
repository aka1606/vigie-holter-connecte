/** Valeur de FC avec ses limites d'alarme à droite, comme sur un moniteur. */
export function BigRate({ value, low, high, color, size = 76 }: { value: number | null; low: number; high: number; color: string; size?: number }) {
  return (
    <div style={{ display: 'flex', alignItems: 'flex-start', gap: 10 }}>
      <div className="caps" style={{ color: 'var(--mute)', writingMode: 'vertical-rl', transform: 'rotate(180deg)' }}>FC</div>
      <span className="mono" style={{ fontSize: size, lineHeight: .9, fontWeight: 500, letterSpacing: '-.05em', color, fontVariantNumeric: 'tabular-nums' }}>
        {value ?? '—'}
      </span>
      <div className="mono" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between', height: size * .88, fontSize: 12, color: 'var(--mute)', lineHeight: 1 }}>
        <span>{high}</span><span>bpm</span><span>{low}</span>
      </div>
    </div>
  )
}
