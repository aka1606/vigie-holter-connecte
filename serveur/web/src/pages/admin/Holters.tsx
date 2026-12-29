import { useEffect, useState } from 'react'
import { api, type AdminHolter } from '../../lib/api'
import { useToast } from '../../lib/toast'
import { seenAgo, useParc, wearerOf } from './data'
import { Bar, Confirm, Dialog, Form, matches, Op, State, Table, useOpenId, useTask } from './ui'

type Filter = 'tous' | 'porte' | 'silencieux' | 'libre' | 'retire'
const TEST: Record<Filter, (h: AdminHolter) => boolean> = {
  tous: (h) => h.state !== 'retire', porte: (h) => !['libre', 'retire'].includes(h.state),
  silencieux: (h) => h.state === 'silencieux', libre: (h) => h.state === 'libre', retire: (h) => h.state === 'retire',
}
const STATE: Record<AdminHolter['state'], [string, string]> = {
  libre: ['dim', 'Libre'], en_attente: ['cyan', 'En attente du premier envoi'], emet: ['green', 'Émet'],
  silencieux: ['amber', 'Silencieux'], retire: ['dim', 'Retiré du parc'],
}

function Manage({ h, onClose }: { h: AdminHolter; onClose: () => void }) {
  const { parc, reload } = useParc()
  const toast = useToast()
  const { error, run } = useTask()
  const [step, setStep] = useState<'menu' | 'edit' | 'free' | 'retire'>('menu')
  const wearer = wearerOf(parc!, h)
  const patch = async (path: string, json: object, message: string) => {
    await api(path, { method: 'PATCH', json })
    await reload(); onClose(); toast(message)
  }
  const url = `/admin/holters/${h.id}`

  if (step === 'edit') return (
    <Dialog key="edit" title="Renommer le holter" onClose={onClose}>
      <Form label="Enregistrer" onCancel={() => setStep('menu')} submit={(f) => patch(url, f, 'Nom enregistré')}>
        <label>Nom du holter<input className="field" name="label" required maxLength={64} defaultValue={h.label} /></label>
      </Form>
    </Dialog>
  )
  if (step === 'free' && wearer) return <Confirm key="free" title={`Dissocier ${h.label} ?`} label="Dissocier" onClose={() => setStep('menu')}
    text={`Les mesures de ${wearer.display_name} n'arriveront plus et aucune nouvelle alerte cardiaque ne pourra être levée.`}
    action={() => patch(`/admin/patients/${wearer.id}`, { unassign_holter: true }, `${h.label} est libre`)} />
  if (step === 'retire') return <Confirm key="retire" title={`Retirer ${h.label} du parc ?`} label="Retirer du parc" onClose={() => setStep('menu')}
    text="Il ne pourra plus être associé à un patient. Son historique est conservé et vous pourrez le remettre en service."
    action={() => patch(url, { retired: true }, `${h.label} retiré du parc`)} />

  return (
    <Dialog key="menu" title={h.label} lead={`${h.ttn_device_id} · dernier envoi : ${seenAgo(h.last_seen_at)}`} onClose={onClose}>
      <div className="ops">
        <Op title="Nom" text="Le nom affiché aux médecins sur la fiche du patient." label="Renommer" onClick={() => setStep('edit')} />
        {wearer ? <Op title={`Porté par ${wearer.display_name}`} text="Le holter redevient libre. Le patient n'est plus surveillé." label="Dissocier" danger onClick={() => setStep('free')} />
          : h.state === 'retire' ? <Op title="Remettre en service" text="Le holter pourra de nouveau être associé à un patient." label="Remettre en service" onClick={() => run(() => patch(url, { retired: false }, `${h.label} remis en service`))} />
          : <Op title="Retirer du parc" text="Pour un appareil perdu ou en panne." label="Retirer" danger onClick={() => setStep('retire')} />}
      </div>
      {error && <div className="err" role="alert">{error}</div>}
      <div className="form-end"><button className="btn" onClick={onClose}>Fermer</button></div>
    </Dialog>
  )
}

export function Holters() {
  const { parc, reload } = useParc()
  const toast = useToast()
  const [filter, setFilter] = useState<Filter>('tous')
  const [q, setQ] = useState('')
  const [openId, setOpenId] = useOpenId()
  const [creating, setCreating] = useState(false)
  useEffect(() => { document.title = 'Holters · Vigie' }, [])
  if (!parc) return null
  const opened = parc.holters.find((h) => h.id === openId)
  const n = (k: Filter) => parc.holters.filter(TEST[k]).length
  const create = async (f: Record<string, string>) => {
    await api('/admin/holters', { method: 'POST', json: f })
    await reload(); setCreating(false); toast('Holter enregistré')
  }
  return <>
    <Bar<Filter> tabs={[['tous', 'Tous', n('tous')], ['porte', 'Portés', n('porte')], ['silencieux', 'Silencieux', n('silencieux')], ['libre', 'Libres', n('libre')], ['retire', 'Retirés', n('retire')]]}
      value={filter} onTab={setFilter} query={q} onQuery={setQ} placeholder="Holter, DevEUI, patient…" action="Enregistrer un holter" onAction={() => setCreating(true)} />
    <Table cols={['HOLTER', 'DEVEUI', 'PORTÉ PAR', 'ÉTAT', 'DERNIER ENVOI', '']} empty="Aucun holter ne correspond"
      rows={parc.holters.filter(TEST[filter]).filter((h) => matches(q, h.label, h.dev_eui, h.ttn_device_id, wearerOf(parc, h)?.display_name)).map((h) => (
        <tr key={h.id}>
          <td><div className="name">{h.label}</div><div className="sub mono">{h.ttn_device_id}</div></td>
          <td className="mono" style={{ fontSize: 13, color: 'var(--mute2)' }}>{h.dev_eui}</td>
          <td>{wearerOf(parc, h)?.display_name ?? <span className="off">Aucun</span>}</td>
          <td><State color={STATE[h.state][0]}>{STATE[h.state][1]}</State></td>
          <td style={{ color: 'var(--mute2)' }}>{seenAgo(h.last_seen_at)}</td>
          <td className="right"><button className="btn sm" aria-label={`Gérer ${h.label}`} onClick={() => setOpenId(h.id)}>Gérer</button></td>
        </tr>))} />
    <p className="note">Un holter porté devient silencieux au même moment que l'alerte « holter injoignable » reçue par le médecin.</p>
    {creating && (
      <Dialog title="Enregistrer un holter" lead="Les identifiants se trouvent dans la console The Things Network." onClose={() => setCreating(false)}>
        <Form label="Enregistrer" onCancel={() => setCreating(false)} submit={create}>
          <label>Nom du holter<input className="field" name="label" required maxLength={64} placeholder="holter 209" /></label>
          <label>DevEUI<input className="field mono" name="dev_eui" required pattern="[0-9A-Fa-f]{16}" maxLength={16} title="16 caractères, de 0 à 9 et de A à F" />
            <span className="hint">16 caractères, de 0 à 9 et de A à F</span></label>
          <label>Identifiant TTN<input className="field mono" name="ttn_device_id" required pattern="[a-z0-9\-]{3,36}" title="3 à 36 caractères : minuscules, chiffres et tirets" />
            <span className="hint">Minuscules, chiffres et tirets</span></label>
        </Form>
      </Dialog>
    )}
    {opened && <Manage key={opened.id} h={opened} onClose={() => setOpenId(null)} />}
  </>
}
