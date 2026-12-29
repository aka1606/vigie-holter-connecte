import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, type AdminUser } from '../../lib/api'
import { useAuth } from '../../lib/auth'
import { useToast } from '../../lib/toast'
import { followedBy, plural, roleName, useParc } from './data'
import { Bar, Confirm, Dialog, Form, matches, Op, State, Table, useOpenId, useTask } from './ui'

type Filter = 'tous' | 'medecin' | 'admin' | 'verrouille' | 'desactive'
const TEST: Record<Filter, (u: AdminUser) => boolean> = {
  tous: () => true, medecin: (u) => u.role === 'medecin', admin: (u) => u.role === 'admin',
  verrouille: (u) => u.active && u.locked, desactive: (u) => !u.active,
}

const UserState = ({ u }: { u: AdminUser }) =>
  !u.active ? <State color="dim">Désactivé</State> : u.locked ? <State color="red">Verrouillé</State>
    : !u.mfa_enabled ? <State color="amber">Code à configurer</State> : <State color="green">Actif</State>

function Identity({ u }: { u?: AdminUser }) {
  return <>
    <label>Nom affiché<input className="field" name="full_name" required maxLength={120} placeholder="Dr Moreau" defaultValue={u?.full_name} /></label>
    <label>E-mail<input className="field" name="email" type="email" required maxLength={254} defaultValue={u?.email} />
      <span className="hint">Il sert à se connecter et, pour un médecin, à recevoir les alertes.</span></label>
  </>
}

/** Le mot de passe n'existe en clair qu'ici : le serveur n'en garde que l'empreinte. */
function TemporaryPassword({ name, password, onClose }: { name: string; password: string; onClose: () => void }) {
  const [copied, setCopied] = useState('Copier')
  const copy = () => navigator.clipboard.writeText(password).then(() => setCopied('Copié'), () => setCopied('À copier à la main'))
  return (
    <Dialog title="Mot de passe provisoire" lead={`À transmettre à ${name}. Il ne sera plus affiché après la fermeture de cette fenêtre.`} onClose={onClose}>
      <div className="form">
        <div className="once"><span className="mono">{password}</span><button className="btn sm" onClick={copy}>{copied}</button></div>
        <p className="lead">{name} devra le remplacer dès sa prochaine connexion.</p>
        <div className="form-end"><button className="btn primary" onClick={onClose}>J'ai transmis le mot de passe</button></div>
      </div>
    </Dialog>
  )
}

function Manage({ u, onClose, onPassword }: { u: AdminUser; onClose: () => void; onPassword: (p: string) => void }) {
  const { me } = useAuth()
  const { parc, reload } = useParc()
  const toast = useToast()
  const navigate = useNavigate()
  const { error, run } = useTask()
  const [step, setStep] = useState<'menu' | 'edit' | 'password' | 'mfa' | 'disable'>('menu')
  const patch = async (json: object, message: string) => {
    await api(`/admin/users/${u.id}`, { method: 'PATCH', json })
    await reload(); onClose(); toast(message)
  }
  const followed = followedBy(parc!, u).length

  if (step === 'edit') return (
    <Dialog key="edit" title="Modifier le compte" onClose={onClose}>
      <Form label="Enregistrer" onCancel={() => setStep('menu')} submit={(f) => patch(f, 'Compte modifié')}><Identity u={u} /></Form>
    </Dialog>
  )
  if (step === 'password') return <Confirm key="password" title="Réinitialiser le mot de passe ?" label="Réinitialiser" onClose={() => setStep('menu')}
    text={`L'ancien mot de passe de ${u.full_name} ne fonctionnera plus et ses sessions seront fermées. Vérifiez son identité avant de continuer.`}
    action={async () => {
      const r = await api<{ temporary_password: string }>(`/admin/users/${u.id}`, { method: 'PATCH', json: { reset_password: true } })
      onPassword(r.temporary_password); reload()
    }} />
  if (step === 'mfa') return <Confirm key="mfa" title="Réinitialiser le code ?" label="Réinitialiser le code" onClose={() => setStep('menu')}
    text={`Les sessions de ${u.full_name} seront fermées et il faudra configurer une nouvelle application d'authentification à la prochaine connexion. Vérifiez son identité avant de continuer.`}
    action={() => patch({ reset_mfa: true }, `Code de ${u.full_name} réinitialisé`)} />
  if (step === 'disable' && followed) return (
    <Dialog key="blocked" title="Réattribuer les patients d'abord" onClose={() => setStep('menu')}>
      <p style={{ color: 'var(--mute2)', margin: '12px 0 22px' }}>{u.full_name} est référent de {plural(followed, 'patient', 'patients')}. Désignez un autre médecin avant de désactiver le compte, sinon toutes leurs alertes partiraient à la garde.</p>
      <div className="form-end"><button className="btn" onClick={() => setStep('menu')}>Annuler</button><button className="btn primary" onClick={() => navigate(`/patients?q=${encodeURIComponent(u.full_name)}`)}>Voir ses patients</button></div>
    </Dialog>
  )
  if (step === 'disable') return <Confirm key="disable" title={`Désactiver le compte de ${u.full_name} ?`} label="Désactiver le compte" onClose={() => setStep('menu')}
    text="Ses sessions seront fermées tout de suite. Le compte et son historique sont conservés, et vous pourrez le réactiver."
    action={() => patch({ active: false }, `Compte de ${u.full_name} désactivé`)} />

  return (
    <Dialog key="menu" title={u.full_name} lead={`${u.email} · ${roleName(u.role)}`} onClose={onClose}>
      {u.id === me?.id ? <p className="lead" style={{ margin: '20px 0' }}>C'est votre propre compte : un autre administrateur doit intervenir pour le modifier.</p> : (
        <div className="ops">
          {u.active && u.locked && <Op title="Déverrouiller" text="Sans action, le compte se déverrouille seul au bout de quelques minutes." label="Déverrouiller" onClick={() => run(() => patch({ unlock: true }, `Compte de ${u.full_name} déverrouillé`))} />}
          <Op title="Identité" text="Corriger le nom ou l'adresse e-mail." label="Modifier" onClick={() => setStep('edit')} />
          {u.active && <>
            <Op title="Mot de passe" text="Génère un mot de passe provisoire et ferme les sessions ouvertes." label="Réinitialiser" onClick={() => setStep('password')} />
            {u.mfa_enabled && <Op title="Code à six chiffres" text="À utiliser si le téléphone est perdu ou remplacé." label="Réinitialiser" onClick={() => setStep('mfa')} />}
            <Op title="Accès" text="La personne est déconnectée et ne peut plus entrer." label="Désactiver" danger onClick={() => setStep('disable')} />
          </>}
          {!u.active && <Op title="Accès" text="La personne retrouve son compte." label="Réactiver" onClick={() => run(() => patch({ active: true }, `Compte de ${u.full_name} réactivé`))} />}
        </div>
      )}
      {error && <div className="err" role="alert">{error}</div>}
      <div className="form-end"><button className="btn" onClick={onClose}>Fermer</button></div>
    </Dialog>
  )
}

export function Comptes() {
  const { parc, reload } = useParc()
  const [filter, setFilter] = useState<Filter>('tous')
  const [q, setQ] = useState('')
  const [openId, setOpenId] = useOpenId()
  const [creating, setCreating] = useState(false)
  const [secret, setSecret] = useState<{ name: string; password: string } | null>(null)
  useEffect(() => { document.title = 'Comptes · Vigie' }, [])
  if (!parc) return null
  const opened = parc.users.find((u) => u.id === openId)
  const n = (k: Filter) => parc.users.filter(TEST[k]).length
  const create = async (f: Record<string, string>) => {
    const r = await api<{ user: AdminUser; temporary_password: string }>('/admin/users', { method: 'POST', json: f })
    setCreating(false); setSecret({ name: r.user.full_name, password: r.temporary_password }); reload()
  }
  return <>
    <Bar<Filter> tabs={[['tous', 'Tous', n('tous')], ['medecin', 'Médecins', n('medecin')], ['admin', 'Administrateurs', n('admin')], ['verrouille', 'Verrouillés', n('verrouille')], ['desactive', 'Désactivés', n('desactive')]]}
      value={filter} onTab={setFilter} query={q} onQuery={setQ} placeholder="Nom, e-mail…" action="Créer un compte" onAction={() => setCreating(true)} />
    <Table cols={['COMPTE', 'RÔLE', 'ÉTAT', 'PATIENTS SUIVIS', '']} empty="Aucun compte ne correspond"
      rows={parc.users.filter(TEST[filter]).filter((u) => matches(q, u.full_name, u.email)).map((u) => (
        <tr key={u.id}>
          <td><div className="name">{u.full_name}</div><div className="sub">{u.email}</div></td>
          <td>{roleName(u.role)}</td>
          <td><UserState u={u} /></td>
          <td>{u.role === 'admin' ? <span className="off">—</span> : followedBy(parc, u).length}</td>
          <td className="right"><button className="btn sm" aria-label={`Gérer ${u.full_name}`} onClick={() => setOpenId(u.id)}>Gérer</button></td>
        </tr>))} />
    {creating && (
      <Dialog title="Créer un compte" lead="Un mot de passe provisoire sera généré." onClose={() => setCreating(false)}>
        <Form label="Créer le compte" onCancel={() => setCreating(false)} submit={create}>
          <Identity />
          <label>Rôle<select className="field" name="role"><option value="medecin">Médecin</option><option value="admin">Administrateur</option></select>
            <span className="hint">Un administrateur n'a jamais accès aux données médicales.</span></label>
        </Form>
      </Dialog>
    )}
    {opened && <Manage key={opened.id} u={opened} onClose={() => setOpenId(null)} onPassword={(password) => { setSecret({ name: opened.full_name, password }); setOpenId(null) }} />}
    {secret && <TemporaryPassword {...secret} onClose={() => setSecret(null)} />}
  </>
}
