import { useState, type FormEvent } from 'react'
import { api, type Me } from '../lib/api'
import { useAuth } from '../lib/auth'
import { Logo } from '../components/Logo'

/** Première connexion d'un compte créé par l'administrateur : le mot de passe provisoire doit être remplacé. */
export function ChangePassword() {
  const { setMe, logout } = useAuth()
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [confirm, setConfirm] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const rules = [
    [next.length >= 12, '12 caractères minimum'],
    [[/[a-z]/, /[A-Z]/, /[0-9]/, /[^A-Za-z0-9]/].filter((r) => r.test(next)).length >= 3, '3 types de caractères parmi minuscule, majuscule, chiffre, symbole'],
    [next !== '' && next === confirm, 'les deux saisies sont identiques'],
  ] as const
  const submit = async (e: FormEvent) => {
    e.preventDefault(); setBusy(true); setError(null)
    try {
      await api('/auth/password', { method: 'POST', json: { current_password: current, new_password: next } })
      setMe(await api<Me>('/auth/me'))
    } catch (err) { setError((err as Error).message) } finally { setBusy(false) }
  }
  return (
    <div style={{ minHeight: '100vh', display: 'grid', placeItems: 'center', padding: 24 }}>
      <form onSubmit={submit} style={{ width: 'min(400px, 100%)', display: 'flex', flexDirection: 'column', gap: 14 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}><Logo size={36} /><b style={{ fontSize: 20, color: 'var(--white)' }}>Vigie</b></div>
        <h1 style={{ margin: 0, fontSize: 20, color: 'var(--white)' }}>Choisissez votre mot de passe</h1>
        <p style={{ margin: 0, color: 'var(--mute2)', fontSize: 14 }}>Votre compte a été créé avec un mot de passe provisoire. Remplacez-le avant d'accéder aux patients.</p>
        {[['MOT DE PASSE PROVISOIRE', current, setCurrent, 'current-password'], ['NOUVEAU MOT DE PASSE', next, setNext, 'new-password'], ['CONFIRMATION', confirm, setConfirm, 'new-password']].map(([label, value, set, ac]) => (
          <label key={label as string} className="caps" style={{ color: 'var(--mute)', display: 'flex', flexDirection: 'column', gap: 6 }}>{label as string}
            <input className="field" type="password" required autoComplete={ac as string} value={value as string} onChange={(e) => (set as (v: string) => void)(e.target.value)} />
          </label>
        ))}
        <ul style={{ margin: 0, paddingLeft: 18, fontSize: 13 }}>
          {rules.map(([ok, text]) => <li key={text} style={{ color: ok ? 'var(--green)' : 'var(--mute)' }}>{text}</li>)}
        </ul>
        {error && <div className="err" role="alert">{error}</div>}
        <button className="btn primary" disabled={busy || !rules.every(([ok]) => ok)}>Enregistrer</button>
        <button type="button" className="link" onClick={logout} style={{ alignSelf: 'flex-start', color: 'var(--mute)' }}>Se déconnecter</button>
      </form>
    </div>
  )
}
