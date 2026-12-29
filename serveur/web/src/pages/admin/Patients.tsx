import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api, type AdminPatient } from '../../lib/api'
import { useToast } from '../../lib/toast'
import { useParc, wearerOf, type Parc } from './data'
import { Bar, Confirm, Dialog, Form, matches, Op, Table, useOpenId, useTask } from './ui'

type Filter = 'actifs' | 'incomplets' | 'archives'
const TEST: Record<Filter, (p: AdminPatient) => boolean> = {
  actifs: (p) => p.active, incomplets: (p) => p.active && (!p.holter_id || !p.referent_id), archives: (p) => !p.active,
}

function Fields({ parc, p }: { parc: Parc; p?: AdminPatient }) {
  const doctors = parc.users.filter((u) => u.role === 'medecin' && u.active)
  const free = parc.holters.filter((h) => h.state !== 'retire' && (!wearerOf(parc, h) || h.id === p?.holter_id))
  return <>
    <label>Nom affiché<input className="field" name="display_name" required maxLength={120} placeholder="Patient 209" defaultValue={p?.display_name} /></label>
    <label>Téléphone (facultatif)<input className="field" name="phone" type="tel" maxLength={32} defaultValue={p?.phone ?? ''} />
      <span className="hint">Affiché au médecin référent.</span></label>
    <label>Médecin référent<select className="field" name="referent_id" defaultValue={p?.referent_id ?? ''}>
      <option value="">Aucun pour l'instant</option>{doctors.map((u) => <option key={u.id} value={u.id}>{u.full_name}</option>)}
    </select><span className="hint">Il reçoit les alertes. Sans référent, elles partent directement à la garde.</span></label>
    <label>Holter<select className="field" name="holter_id" defaultValue={p?.holter_id ?? ''}>
      <option value="">Aucun pour l'instant</option>{free.map((h) => <option key={h.id} value={h.id}>{h.label}</option>)}
    </select><span className="hint">Seuls les holters libres sont proposés.</span></label>
  </>
}

function Manage({ p, onClose }: { p: AdminPatient; onClose: () => void }) {
  const { parc, reload } = useParc()
  const toast = useToast()
  const { error, run } = useTask()
  const [archiving, setArchiving] = useState(false)
  // Copie prise à l'ouverture : l'actualisation automatique ne doit pas changer les choix en cours de saisie.
  const [frozen] = useState(parc!)
  const patch = async (json: object, message: string) => {
    await api(`/admin/patients/${p.id}`, { method: 'PATCH', json })
    await reload(); onClose(); toast(message)
  }
  if (!p.active) return (
    <Dialog key="archived" title={p.display_name} lead={`Code ${p.code} · archivé`} onClose={onClose}>
      <div className="ops"><Op title="Reprendre le suivi" text="Il faudra lui associer un holter et vérifier son médecin référent." label="Réactiver" onClick={() => run(() => patch({ active: true }, `${p.display_name} réactivé`))} /></div>
      {error && <div className="err" role="alert">{error}</div>}
      <div className="form-end"><button className="btn" onClick={onClose}>Fermer</button></div>
    </Dialog>
  )
  if (archiving) return <Confirm key="archive" title={`Archiver ${p.display_name} ?`} label="Archiver" onClose={() => setArchiving(false)}
    text="La surveillance s'arrête, le holter redevient libre et le patient disparaît de la liste du médecin. Ses données sont conservées et vous pourrez le réactiver."
    action={() => patch({ active: false }, `${p.display_name} archivé`)} />
  const save = (f: Record<string, string>) => patch({
    display_name: f.display_name, phone: f.phone,
    ...(f.referent_id ? { referent_id: Number(f.referent_id) } : { unassign_referent: true }),
    ...(f.holter_id ? { holter_id: Number(f.holter_id) } : { unassign_holter: true }),
  }, 'Modifications enregistrées')
  return (
    <Dialog key="edit" title={p.display_name} lead={`Code ${p.code}`} onClose={onClose}>
      <Form label="Enregistrer" onCancel={onClose} submit={save}><Fields parc={frozen} p={p} /></Form>
      <div className="ops" style={{ borderBottom: 0, marginBottom: 0 }}><Op title="Fin du suivi" text="Arrête la surveillance et libère le holter." label="Archiver" danger onClick={() => setArchiving(true)} /></div>
    </Dialog>
  )
}

export function Patients() {
  const { parc, reload } = useParc()
  const toast = useToast()
  const [params] = useSearchParams()
  const [filter, setFilter] = useState<Filter>('actifs')
  const [q, setQ] = useState(params.get('q') ?? '')
  const [openId, setOpenId] = useOpenId()
  const [creating, setCreating] = useState(false)
  useEffect(() => { document.title = 'Patients · Vigie' }, [])
  if (!parc) return null
  const opened = parc.patients.find((p) => p.id === openId)
  const n = (k: Filter) => parc.patients.filter(TEST[k]).length
  const doctor = (p: AdminPatient) => parc.users.find((u) => u.id === p.referent_id)?.full_name
  const holter = (p: AdminPatient) => parc.holters.find((h) => h.id === p.holter_id)?.label
  const none = (p: AdminPatient) => <span className={p.active ? 'missing' : 'off'}>Aucun</span>
  const create = async (f: Record<string, string>) => {
    await api('/admin/patients', { method: 'POST', json: { ...f, referent_id: Number(f.referent_id) || null, holter_id: Number(f.holter_id) || null } })
    await reload(); setCreating(false); toast('Patient créé')
  }
  return <>
    <Bar<Filter> tabs={[['actifs', 'Actifs', n('actifs')], ['incomplets', 'À compléter', n('incomplets')], ['archives', 'Archivés', n('archives')]]}
      value={filter} onTab={setFilter} query={q} onQuery={setQ} placeholder="Code, nom, médecin…" action="Créer un patient" onAction={() => setCreating(true)} />
    <Table cols={['CODE', 'PATIENT', 'HOLTER', 'MÉDECIN RÉFÉRENT', '']} empty="Aucun patient ne correspond"
      rows={parc.patients.filter(TEST[filter]).filter((p) => matches(q, p.code, p.display_name, doctor(p), holter(p))).map((p) => (
        <tr key={p.id}>
          <td className="mono" style={{ color: 'var(--mute2)' }}>{p.code}</td>
          <td><span className="name">{p.display_name}</span></td>
          <td>{holter(p) ?? none(p)}</td>
          <td>{doctor(p) ?? none(p)}</td>
          <td className="right"><button className="btn sm" aria-label={`Gérer ${p.display_name}`} onClick={() => setOpenId(p.id)}>Gérer</button></td>
        </tr>))} />
    <p className="note">Les mesures, les courbes et les alertes sont réservées aux médecins.</p>
    {creating && (
      <Dialog title="Créer un patient" lead="Utilisez un pseudonyme et n'écrivez aucune information médicale ici." onClose={() => setCreating(false)}>
        <Form label="Créer le patient" onCancel={() => setCreating(false)} submit={create}>
          <label>Code patient<input className="field mono" name="code" required pattern="[A-Za-z0-9\-]{1,32}" title="1 à 32 lettres sans accent, chiffres et tirets" />
            <span className="hint">Il ne pourra plus être modifié.</span></label>
          <Fields parc={parc} />
        </Form>
      </Dialog>
    )}
    {opened && <Manage key={opened.id} p={opened} onClose={() => setOpenId(null)} />}
  </>
}
