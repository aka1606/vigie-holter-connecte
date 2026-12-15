/** Qualité de la liaison LoRa en barres, comme le réseau d'un téléphone.
 *  Niveau = le plus faible des deux : RSSI (puissance reçue) et SNR (marge sur le bruit). */
export function signalLevel(rssi: number | null | undefined, snr: number | null | undefined) {
  if (rssi == null) return 0
  const r = rssi >= -100 ? 4 : rssi >= -110 ? 3 : rssi >= -120 ? 2 : 1
  const s = snr == null ? 4 : snr >= 5 ? 4 : snr >= 0 ? 3 : snr >= -10 ? 2 : 1
  return Math.min(r, s)
}
export const SIGNAL_LABEL = ['Aucune', 'Faible', 'Moyenne', 'Bonne', 'Excellente']

export function SignalBars({ rssi, snr, stale = false, size = 16 }: { rssi?: number | null; snr?: number | null; stale?: boolean; size?: number }) {
  const lvl = signalLevel(rssi, snr)
  const on = stale ? 'var(--mute)' : lvl >= 3 ? 'var(--green)' : lvl === 2 ? 'var(--amber)' : 'var(--red)'
  const w = Math.round(size / 5)
  return (
    <span role="img" aria-label={`Liaison ${SIGNAL_LABEL[lvl].toLowerCase()}${stale ? ' (dernière réception)' : ''}`}
      style={{ display: 'inline-flex', alignItems: 'flex-end', gap: Math.max(2, w / 2), height: size }}>
      {[1, 2, 3, 4].map((i) => (
        <span key={i} style={{ width: w, height: (size * i) / 4, borderRadius: 1, background: i <= lvl ? on : 'var(--line2)' }} />
      ))}
    </span>
  )
}
