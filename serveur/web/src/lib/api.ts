export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message) }
}

let onUnauthorized: (() => void) | null = null
export function setUnauthorizedHandler(fn: () => void) { onUnauthorized = fn }

export async function api<T>(path: string, init: RequestInit & { json?: unknown } = {}): Promise<T> {
  const { json, ...rest } = init
  const res = await fetch(`/api/v1${path}`, {
    credentials: 'same-origin',
    ...rest,
    headers: { 'X-Vigie': '1', ...(json !== undefined ? { 'Content-Type': 'application/json' } : {}), ...(rest.headers || {}) },
    body: json !== undefined ? JSON.stringify(json) : rest.body,
  })
  if (res.status === 401 && !path.startsWith('/auth/')) onUnauthorized?.()
  if (!res.ok) {
    let msg = res.statusText
    try {
      const body = await res.json()
      msg = typeof body.detail === 'string' ? body.detail : body.detail?.[0]?.msg ?? msg
    } catch { /* corps vide */ }
    throw new ApiError(res.status, msg)
  }
  return res.json() as Promise<T>
}

export type Uplink = {
  received_at: string; type: string; hr_mean: number | null; hr_min: number | null; hr_max: number | null
  state: string; irregular: boolean; pause: boolean; thr_version: number | null; quality: number | null
  rssi: number | null; snr: number | null; gateway: string | null
}
export type Alert = {
  id: number; patient_id: number; patient_code: string; kind: string; severity: 'critique' | 'importante' | 'info'
  status: string; started_at: string; value: number | null; limit: number | null; escalate_at: string | null
  escalated_at: string | null; resolved_at: string | null; ack_at: string | null; ack_note: string | null; ack_outcome?: string | null
  last_uplink?: Uplink | null; limits?: { low: number; high: number }; mine?: boolean
}
export type Patient = {
  id: number; code: string; display_name: string; phone: string | null; photo: string | null; holter: string | null
  referent: string | null; limits: { low: number; high: number; version: number; state: string }
  interval_min: number; reinforced_until: string | null; rhythm_state?: string; status: 'critique' | 'importante' | 'info' | 'stable'
  last_uplink: Uplink | null; alerts_7d: number; open_alerts: Alert[]; downlinks_24h?: number; downlink_quota?: number
}
export type Me = { id: number; full_name: string; email: string; role: 'medecin' | 'admin'; available: boolean; must_change_password?: boolean }
export type AuditEntry = { id: number; at: string; actor: string; patient_id: number | null; event: string; details: Record<string, unknown>; hash: string }
