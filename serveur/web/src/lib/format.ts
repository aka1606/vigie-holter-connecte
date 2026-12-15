// Le serveur stocke en UTC sans fuseau : on l'indique avant d'afficher en heure locale.
export const toDate = (iso: string) => new Date(iso.endsWith('Z') ? iso : iso + 'Z')
export const hhmm = (iso: string) => toDate(iso).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })
export const ddmm_hhmm = (iso: string) => {
  const d = toDate(iso)
  return `${d.toLocaleDateString('fr-FR', { day: '2-digit', month: '2-digit' })} ${hhmm(iso)}`
}
export const minutesBetween = (a: Date, b: Date) => Math.round((b.getTime() - a.getTime()) / 60000)

export const KIND_LABEL: Record<string, string> = {
  fc_basse: 'FC basse', fc_haute: 'FC haute', perte_signal: 'Holter injoignable', electrodes: 'Électrodes décollées',
  reglage_non_applique: 'Réglage non appliqué', pas_de_signal: 'Pas de battement',
}
export const SEVERITY_LABEL: Record<string, string> = { critique: 'CRITIQUE', importante: 'IMPORTANTE', info: 'INFO', stable: 'STABLE' }
export const EVENT_LABEL: Record<string, string> = {
  alerte: 'Alerte', mail_referent: 'Mail au référent', escalade: 'Escalade à la garde', acquittement: 'Prise en charge',
  alerte_close: 'Alerte close', signal_retabli: 'Signal rétabli', electrodes_ok: 'Battements détectés à nouveau', limites_modifiees: 'Limites modifiées',
  limites_confirmees: 'Limites confirmées par le holter', rythme_modifie: 'Rythme modifié', renforce_termine: 'Fin du rythme renforcé',
  connexion: 'Connexion', connexion_echec: 'Échec de connexion', connexion_refusee: 'Connexion refusée', mfa_echec: 'Code MFA incorrect',
  compte_verrouille: 'Compte verrouillé', deconnexion: 'Déconnexion', disponible: 'Disponible', absent: 'Absent',
  prise_en_charge: 'Prise en charge', transfert_demande: 'Transfert demandé', transfert_acceptee: 'Transfert accepté',
  transfert_refusee: 'Transfert refusé', compte_cree: 'Compte créé', compte_modifie: 'Compte modifié',
  holter_enregistre: 'Holter enregistré', rythme_confirme: 'Rythme confirmé par le holter', mail_echec: 'Mail non distribué',
  rappel_garde: 'Rappel à la garde', mot_de_passe_change: 'Mot de passe changé', mot_de_passe_echec: 'Mot de passe actuel incorrect', patient_cree: 'Patient créé', patient_modifie: 'Patient modifié',
}
export const EVENT_COLOR = (e: string) =>
  ['alerte', 'escalade', 'compte_verrouille', 'mfa_echec', 'connexion_echec', 'connexion_refusee'].includes(e) ? 'var(--red)'
    : ['acquittement', 'alerte_close', 'limites_confirmees', 'signal_retabli', 'electrodes_ok'].includes(e) ? 'var(--green)'
    : ['limites_modifiees', 'rythme_modifie', 'renforce_termine'].includes(e) ? 'var(--cyan)'
    : 'var(--dim)'

/** Âge d'une mesure en minutes, et si elle est en retard sur le rythme d'envoi attendu. */
export function freshness(iso: string, intervalMin: number, now = new Date()) {
  const age = minutesBetween(toDate(iso), now)
  return { age, late: age > intervalMin * 1.5 + 1 }
}
export const ago = (min: number) => (min < 1 ? "à l'instant" : min < 60 ? `il y a ${min} min` : `il y a ${Math.floor(min / 60)} h ${String(min % 60).padStart(2, '0')}`)
