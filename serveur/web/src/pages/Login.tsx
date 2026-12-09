import { useEffect, useState, type FormEvent } from 'react'
import QRCode from 'qrcode'
import { api, type Me } from '../lib/api'
import { useAuth } from '../lib/auth'
import { Logo } from '../components/Logo'

export function Login() {
  const { setMe } = useAuth()
  const [step, setStep] = useState<'password' | 'enroll' | 'code'>('password')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [code, setCode] = useState('')
  const [qr, setQr] = useState<string | null>(null)
  const [secret, setSecret] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const submitPassword = async (e: FormEvent) => {
    e.preventDefault(); setBusy(true); setError(null)
    try {
      const r = await api<{ mfa_enrolled: boolean }>('/auth/login', { method: 'POST', json: { email, password } })
      setPassword('')
      if (r.mfa_enrolled) setStep('code')
      else {
        const { otpauth_uri } = await api<{ otpauth_uri: string }>('/auth/mfa/setup', { method: 'POST' })
        setQr(await QRCode.toDataURL(otpauth_uri, { margin: 1, width: 200, color: { dark: '#0A0B0D', light: '#E6E8EB' } }))
        setSecret(new URL(otpauth_uri).searchParams.get('secret'))
        setStep('enroll')
      }
    } catch (err) { setError((err as Error).message) } finally { setBusy(false) }
  }
  const submitCode = async (e: FormEvent) => {
    e.preventDefault(); setBusy(true); setError(null)
    try {
      await api('/auth/mfa/verify', { method: 'POST', json: { code } })
      setMe(await api<Me>('/auth/me'))
    } catch (err) { setError((err as Error).message); setCode('') } finally { setBusy(false) }
  }
  useEffect(() => { document.title = 'Connexion · Vigie' }, [])

  return (
    <div style={{ minHeight: '100vh', display: 'grid', placeItems: 'center', padding: 24 }}>
      <div style={{ width: 'min(380px, 100%)', display: 'flex', flexDirection: 'column', gap: 22 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          <Logo size={40} />
          <div><div style={{ fontWeight: 700, fontSize: 22, color: 'var(--white)' }}>Vigie</div><div style={{ fontSize: 13, color: 'var(--mute)' }}>télésurveillance cardiaque</div></div>
        </div>
        {step === 'password' && (
          <form onSubmit={submitPassword} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <label className="caps" style={{ color: 'var(--mute)', display: 'flex', flexDirection: 'column', gap: 6 }}>E-MAIL
              <input className="field" type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} />
            </label>
            <label className="caps" style={{ color: 'var(--mute)', display: 'flex', flexDirection: 'column', gap: 6 }}>MOT DE PASSE
              <input className="field" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
            </label>
            {error && <div className="err" role="alert">{error}</div>}
            <button className="btn primary" disabled={busy}>Continuer</button>
          </form>
        )}
        {step === 'enroll' && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <div style={{ color: 'var(--mute2)', fontSize: 14 }}>Première connexion : scannez ce code avec votre application d'authentification, puis saisissez le code à 6 chiffres.</div>
            {qr && <img src={qr} alt="QR code de configuration du second facteur" width={200} height={200} style={{ borderRadius: 6 }} />}
            {secret && <div className="mono" style={{ fontSize: 12, color: 'var(--dim)', wordBreak: 'break-all' }}>clé : {secret}</div>}
            <button className="btn" onClick={() => setStep('code')}>J'ai ajouté le compte</button>
          </div>
        )}
        {step === 'code' && (
          <form onSubmit={submitCode} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <label className="caps" style={{ color: 'var(--mute)', display: 'flex', flexDirection: 'column', gap: 6 }}>CODE DE L'APPLICATION D'AUTHENTIFICATION
              <input className="field mono" inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" maxLength={6} required autoFocus
                value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, ''))} style={{ fontSize: 26, letterSpacing: '.3em', textAlign: 'center' }} />
            </label>
            {error && <div className="err" role="alert">{error}</div>}
            <button className="btn primary" disabled={busy || code.length !== 6}>Se connecter</button>
          </form>
        )}
        <div style={{ fontSize: 12, color: 'var(--dim)' }}>Accès réservé aux professionnels de santé habilités. Toutes les connexions sont journalisées.</div>
      </div>
    </div>
  )
}
