import { useEffect, useId, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { useSearchParams } from 'react-router-dom'

export const State = ({ color, children }: { color: string; children: ReactNode }) => (
  <span className="state"><span className="sq" style={{ background: `var(--${color})` }} />{children}</span>
)

/** Filtres, recherche et bouton de création, communs aux trois listes. */
export function Bar<K extends string>({ tabs, value, onTab, query, onQuery, placeholder, action, onAction }: {
  tabs: [K, string, number][]; value: K; onTab: (k: K) => void; query: string; onQuery: (q: string) => void
  placeholder: string; action: string; onAction: () => void
}) {
  return (
    <div className="bar">
      <div className="tabs" role="group" aria-label="Filtrer">
        {tabs.map(([k, label, n]) => (
          <button key={k} className="tab" aria-pressed={value === k} onClick={() => onTab(k)}>{label}<span className="tab-n mono">{n}</span></button>
        ))}
      </div>
      <div className="bar-r">
        <input className="field" type="search" placeholder={placeholder} aria-label="Rechercher" value={query} onChange={(e) => onQuery(e.target.value)} />
        <button className="btn primary" onClick={onAction}>{action}</button>
      </div>
    </div>
  )
}

/** Tableau défilant sur petit écran. Une colonne vide est celle des boutons. */
export function Table({ cols, rows, empty }: { cols: string[]; rows: ReactNode[]; empty: string }) {
  if (!rows.length) return <div className="empty"><div className="empty-title">{empty}</div><div className="empty-sub">Changez le filtre ou la recherche.</div></div>
  return (
    <div className="scroll"><table>
      <thead><tr>{cols.map((c) => <th key={c}>{c || <span className="sr">Actions</span>}</th>)}</tr></thead>
      <tbody>{rows}</tbody>
    </table></div>
  )
}

export const matches = (q: string, ...fields: (string | null | undefined)[]) => fields.join(' ').toLowerCase().includes(q.trim().toLowerCase())

/** Fenêtre modale native : focus piégé et touche Échap gérés par le navigateur. */
export function Dialog({ title, lead, onClose, children }: { title: string; lead?: string; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null)
  const id = useId()
  useEffect(() => {
    const d = ref.current
    d?.showModal()
    return () => d?.close()
  }, [])
  return (
    <dialog ref={ref} className="dlg" aria-labelledby={id} onCancel={(e) => { e.preventDefault(); onClose() }}>
      <h2 id={id}>{title}</h2>
      {lead && <p className="lead">{lead}</p>}
      {children}
    </dialog>
  )
}

/** Formulaire de fenêtre : bouton bloqué pendant l'envoi, erreur du serveur affichée sur place. */
export function Form({ submit, label, onCancel, children }: { submit: (f: Record<string, string>) => Promise<void>; label: string; onCancel: () => void; children: ReactNode }) {
  const { busy, error, run } = useTask()
  const onSubmit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const values = Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>
    run(() => submit(values))
  }
  return (
    <form className="form" onSubmit={onSubmit}>
      {children}
      {error && <div className="err" role="alert">{error}</div>}
      <div className="form-end">
        <button type="button" className="btn" onClick={onCancel}>Annuler</button>
        <button className="btn primary" disabled={busy}>{label}</button>
      </div>
    </form>
  )
}

export function Confirm({ title, text, label, action, onClose }: { title: string; text: string; label: string; action: () => Promise<void>; onClose: () => void }) {
  const { busy, error, run } = useTask()
  return (
    <Dialog title={title} onClose={onClose}>
      <p style={{ color: 'var(--mute2)', margin: '12px 0 22px' }}>{text}</p>
      {error && <div className="err" role="alert">{error}</div>}
      <div className="form-end">
        <button className="btn" onClick={onClose}>Annuler</button>
        <button className="btn danger" disabled={busy} onClick={() => run(action)}>{label}</button>
      </div>
    </Dialog>
  )
}

export const Op = ({ title, text, label, onClick, danger }: { title: string; text: string; label: string; onClick: () => void; danger?: boolean }) => (
  <div className="op"><div><b>{title}</b><p>{text}</p></div><button type="button" className={`btn sm${danger ? ' danger' : ''}`} onClick={onClick}>{label}</button></div>
)

export function useTask() {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const run = async (task: () => Promise<void>) => {
    setBusy(true); setError(null)
    try { await task() } catch (e) {
      const m = (e as Error).message
      setError(m.charAt(0).toUpperCase() + m.slice(1))
    } finally { setBusy(false) }
  }
  return { busy, error, run }
}

/** Élément ouvert par l'adresse (`?id=3`), pour que le tableau de bord y mène directement. */
export function useOpenId() {
  const [params, setParams] = useSearchParams()
  const id = Number(params.get('id')) || null
  const open = (next: number | null) => setParams(next ? { id: String(next) } : {}, { replace: true })
  return [id, open] as const
}
