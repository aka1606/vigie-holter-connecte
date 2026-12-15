"""Logique de surveillance : réception des trames, alertes, escalade, réglages."""
import base64
import logging
from datetime import datetime, timedelta
from typing import Optional

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import audit, mailer
from ..config import get_settings
from ..models import Alert, Downlink, Holter, Patient, Uplink, User
from ..payload import (PORT_LIMITS, PORT_RHYTHM, UplinkData, encode_limits, encode_rhythm)

log = logging.getLogger("vigie.monitoring")
FC_KINDS = ("fc_basse", "fc_haute")


DOWNLINK_QUOTA = 10  # TTN : 10 downlinks par appareil et par 24 h (fair use)


class QuotaError(Exception):
    """Plus de downlink possible pour ce holter avant la fin de la fenêtre de 24 h."""


def downlinks_24h(db: Session, patient: Patient, now: datetime) -> int:
    """Downlinks déjà poussés vers TTN pour ce patient sur 24 h glissantes (renvois compris)."""
    rows = db.execute(select(Downlink).where(Downlink.patient_id == patient.id,
                                             Downlink.requested_at >= now - timedelta(hours=24))).scalars()
    return sum(dl.attempts for dl in rows)


def _check_quota(db: Session, patient: Patient, now: datetime) -> None:
    if downlinks_24h(db, patient, now) >= DOWNLINK_QUOTA:
        raise QuotaError(f"quota TTN atteint : {DOWNLINK_QUOTA} réglages envoyés au holter sur les dernières 24 h")


def _resolve(db: Session, alert: Alert, now: datetime, event: str) -> None:
    """Fin de la cause d'une alerte : à acquitter si personne ne l'a prise en charge, sinon close."""
    if alert.status == "ouverte":
        alert.resolved_at = now
    else:
        alert.status, alert.closed_at = "close", now
    audit.record(db, event, patient_id=alert.patient_id, details={"alerte": alert.id})


def open_alert(db: Session, patient: Patient, kind: str) -> Optional[Alert]:
    return db.execute(select(Alert).where(Alert.patient_id == patient.id, Alert.kind == kind,
                                          Alert.status != "close")).scalars().first()


def _mail_garde(db: Session, alert: Alert, now: datetime, reminder: bool = False) -> None:
    ok = mailer.alert_mail(get_settings().garde_email, escalated=True, reminder=reminder)
    alert.mail_failed = not ok
    if ok:
        alert.last_notified_at = now
    else:
        audit.record(db, "mail_echec", patient_id=alert.patient_id, details={"alerte": alert.id, "destinataire": "garde"})


def escalate(db: Session, alert: Alert, now: datetime, motif: str) -> None:
    alert.escalated_at = now
    audit.record(db, "escalade", patient_id=alert.patient_id, details={"alerte": alert.id, "motif": motif})
    _mail_garde(db, alert, now)


def _notify_new_alert(db: Session, alert: Alert, now: datetime) -> None:
    patient = alert.patient
    referent: Optional[User] = patient.referent
    if not (referent and referent.active and referent.available):
        escalate(db, alert, now, "référent absent ou non désigné")
        return
    if mailer.alert_mail(referent.email, escalated=False):
        alert.last_notified_at = now
        audit.record(db, "mail_referent", patient_id=patient.id, details={"alerte": alert.id})
    else:
        # Le référent n'a pas pu être prévenu : on ne laisse pas l'alerte attendre 15 minutes.
        audit.record(db, "mail_echec", patient_id=patient.id, details={"alerte": alert.id, "destinataire": "référent"})
        escalate(db, alert, now, "mail au référent en échec")


def referent_unavailable(db: Session, user: User, now: datetime) -> int:
    """Le médecin se déclare absent : ses alertes ouvertes partent à la garde tout de suite."""
    alerts = db.execute(select(Alert).join(Patient).where(Patient.referent_id == user.id, Alert.status == "ouverte",
                                                          Alert.escalated_at.is_(None))).scalars().all()
    for alert in alerts:
        escalate(db, alert, now, "référent déclaré absent")
    return len(alerts)


def raise_alert(db: Session, patient: Patient, kind: str, severity: str, now: datetime,
                value: Optional[int] = None, limit: Optional[int] = None) -> Alert:
    s = get_settings()
    alert = Alert(patient=patient, patient_id=patient.id, kind=kind, severity=severity, started_at=now,
                  value=value, limit=limit, escalate_at=now + timedelta(minutes=s.escalation_minutes))
    db.add(alert)
    db.flush()
    audit.record(db, "alerte", patient_id=patient.id,
                 details={"alerte": alert.id, "type": kind, "niveau": severity, "valeur": value, "limite": limit})
    _notify_new_alert(db, alert, now)
    return alert


def _confirm_limits(db: Session, patient: Patient, version: Optional[int], now: datetime) -> None:
    if patient.thr_state != "pending" or version is None:
        return
    if version == patient.thr_version % 16:
        patient.thr_state = "applied"
        for dl in db.execute(select(Downlink).where(Downlink.patient_id == patient.id, Downlink.kind == "limites",
                                                    Downlink.status.in_(("a_pousser", "poussee")))).scalars():
            dl.status, dl.confirmed_at = "confirmee", now
        pending = open_alert(db, patient, "reglage_non_applique")
        if pending:
            pending.status, pending.closed_at = "close", now
        audit.record(db, "limites_confirmees", patient_id=patient.id,
                     details={"basse": patient.thr_low, "haute": patient.thr_high, "version": patient.thr_version})


def _confirm_rhythm(db: Session, patient: Patient, reinforced: Optional[bool], now: datetime) -> None:
    if patient.rhythm_state != "pending" or reinforced is None:
        return
    if reinforced == (patient.interval_min == 5):
        patient.rhythm_state = "applied"
        for dl in db.execute(select(Downlink).where(Downlink.patient_id == patient.id, Downlink.kind == "rythme",
                                                    Downlink.status.in_(("a_pousser", "poussee")))).scalars():
            dl.status, dl.confirmed_at = "confirmee", now
        pending = open_alert(db, patient, "reglage_non_applique")
        if pending:
            pending.status, pending.closed_at = "close", now
        audit.record(db, "rythme_confirme", patient_id=patient.id, details={"intervalle_min": patient.interval_min})


def process_uplink(db: Session, holter: Holter, data: UplinkData, now: datetime, *, f_cnt=None,
                   rssi=None, snr=None, gateway_id=None, raw_hex: str = "") -> Uplink:
    patient = db.execute(select(Patient).where(Patient.holter_id == holter.id, Patient.active)).scalar_one_or_none()
    up = Uplink(patient_id=patient.id if patient else None, holter_id=holter.id, received_at=now, f_cnt=f_cnt,
                msg_type=data.msg_type, hr_mean=data.hr_mean, hr_min=data.hr_min, hr_max=data.hr_max,
                state=data.state, irregular=data.irregular, pause=data.pause, thr_version=data.thr_version,
                quality=data.quality, rssi=rssi, snr=snr, gateway_id=gateway_id, raw=raw_hex)
    db.add(up)
    holter.last_seen_at = now
    if patient is None:
        return up

    _confirm_limits(db, patient, data.thr_version, now)
    _confirm_rhythm(db, patient, data.reinforced, now)

    lost = open_alert(db, patient, "perte_signal")
    if lost:
        _resolve(db, lost, now, "signal_retabli")

    # Le holter émet mais ne détecte plus de battement : patch retiré ou électrode décollée.
    leads = open_alert(db, patient, "electrodes")
    if data.state == "pas_de_signal":
        if not leads:
            raise_alert(db, patient, "electrodes", "importante", now)
    elif leads and leads.resolved_at is None:
        _resolve(db, leads, now, "electrodes_ok")

    if data.state in FC_KINDS:
        if not open_alert(db, patient, data.state):
            low = data.state == "fc_basse"
            value = (data.hr_min if low else data.hr_max) or data.hr_mean
            raise_alert(db, patient, data.state, "critique", now, value=value,
                        limit=patient.thr_low if low else patient.thr_high)
    elif data.state == "normal":
        for kind in FC_KINDS:
            a = open_alert(db, patient, kind)
            if a is None:
                continue
            if a.status == "acquittee":
                a.status, a.closed_at = "close", now
                audit.record(db, "alerte_close", patient_id=patient.id, details={"alerte": a.id})
            elif a.resolved_at is None:
                a.resolved_at = now  # reste à acquitter, mais affichée comme revenue dans les limites
    return up


OUTCOMES = {"appel_ras": "Patient appelé, RAS", "consultation": "Consultation programmée",
            "urgences": "Orienté vers les urgences / 15", "fausse_alerte": "Fausse alerte (électrode, artefact)",
            "autre": "Autre"}


def acknowledge(db: Session, alert: Alert, user: User, note: Optional[str], now: datetime,
                outcome: Optional[str] = None) -> None:
    alert.ack_by_id, alert.ack_at, alert.ack_note, alert.ack_outcome = user.id, now, (note or None), outcome
    alert.status = "close" if alert.resolved_at else "acquittee"
    if alert.status == "close":
        alert.closed_at = now
    audit.record(db, "acquittement", actor=user, patient_id=alert.patient_id,
                 details={"alerte": alert.id, "conduite": OUTCOMES.get(outcome or "", ""), "note": note or ""})


# ---------- réglages envoyés au holter ----------

def push_downlink(db: Session, dl: Downlink, device_id: str, now: datetime) -> bool:
    s = get_settings()
    body = {"device_id": device_id, "f_port": dl.port,
            "frm_payload": base64.b64encode(bytes.fromhex(dl.payload_hex)).decode(), "priority": "HIGH"}
    dl.attempts += 1
    try:
        r = httpx.post(s.nodered_downlink_url, json=body, timeout=5,
                       headers={"Authorization": f"Bearer {s.nodered_token}"})
        r.raise_for_status()
    except httpx.HTTPError as exc:
        log.warning("downlink %s non poussé : %s", dl.id, exc)
        return False
    dl.status, dl.pushed_at = "poussee", now
    return True


def request_limits(db: Session, patient: Patient, low: int, high: int, user: User, now: datetime) -> Downlink:
    _check_quota(db, patient, now)
    old = (patient.thr_low, patient.thr_high)
    patient.thr_low, patient.thr_high = low, high
    patient.thr_version += 1
    patient.thr_state = "pending"
    for prev in db.execute(select(Downlink).where(Downlink.patient_id == patient.id, Downlink.kind == "limites",
                                                  Downlink.status.in_(("a_pousser", "poussee")))).scalars():
        prev.status = "abandonnee"  # remplacé par le nouveau réglage
    dl = Downlink(patient_id=patient.id, kind="limites", port=PORT_LIMITS,
                  payload_hex=encode_limits(low, high).hex(), version=patient.thr_version,
                  requested_by_id=user.id, requested_at=now)
    db.add(dl)
    db.flush()
    audit.record(db, "limites_modifiees", actor=user, patient_id=patient.id,
                 details={"avant": list(old), "apres": [low, high], "version": patient.thr_version})
    if patient.holter:
        push_downlink(db, dl, patient.holter.ttn_device_id, now)
    return dl


def request_rhythm(db: Session, patient: Patient, reinforced: bool, duration_min: int, user: User,
                   now: datetime) -> Downlink:
    _check_quota(db, patient, now)
    for prev in db.execute(select(Downlink).where(Downlink.patient_id == patient.id, Downlink.kind == "rythme",
                                                  Downlink.status.in_(("a_pousser", "poussee")))).scalars():
        prev.status = "abandonnee"
    patient.rhythm_state = "pending"
    if reinforced:
        patient.interval_min, patient.reinforced_until = 5, now + timedelta(minutes=duration_min)
        payload = encode_rhythm(5, duration_min)
    else:
        patient.interval_min, patient.reinforced_until = 10, None
        payload = encode_rhythm(10, 0)
    dl = Downlink(patient_id=patient.id, kind="rythme", port=PORT_RHYTHM, payload_hex=payload.hex(),
                  requested_by_id=user.id, requested_at=now)
    db.add(dl)
    db.flush()
    audit.record(db, "rythme_modifie", actor=user, patient_id=patient.id,
                 details={"intervalle_min": patient.interval_min, "duree_min": duration_min if reinforced else 0})
    if patient.holter:
        push_downlink(db, dl, patient.holter.ttn_device_id, now)
    return dl


# ---------- tâches périodiques ----------

def tick(db: Session, now: datetime) -> None:
    s = get_settings()
    step = timedelta(minutes=s.escalation_minutes)

    # 1. Escalade des alertes non prises en charge.
    for alert in db.execute(select(Alert).where(Alert.status == "ouverte", Alert.escalated_at.is_(None),
                                                Alert.escalate_at <= now)).scalars():
        escalate(db, alert, now, f"{s.escalation_minutes} min sans prise en charge")

    # 2. Alertes déjà escaladées et toujours ouvertes : nouvel essai si le mail a échoué,
    #    sinon rappel à la garde à chaque nouveau délai d'escalade.
    for alert in db.execute(select(Alert).where(Alert.status == "ouverte", Alert.escalated_at.is_not(None))).scalars():
        if alert.mail_failed:
            _mail_garde(db, alert, now)
        elif alert.last_notified_at and now - alert.last_notified_at >= step:
            _mail_garde(db, alert, now, reminder=True)
            if not alert.mail_failed:
                audit.record(db, "rappel_garde", patient_id=alert.patient_id, details={"alerte": alert.id})

    # 3. Perte de signal, y compris pour un holter qui n'a encore jamais émis.
    limit = now - timedelta(minutes=s.signal_loss_minutes)
    for patient in db.execute(select(Patient).where(Patient.active, Patient.holter_id.is_not(None))).scalars():
        seen = patient.holter.last_seen_at or patient.created_at
        if seen <= limit and not open_alert(db, patient, "perte_signal"):
            raise_alert(db, patient, "perte_signal", "importante", now)
        if patient.reinforced_until and patient.reinforced_until <= now:
            # Le holter revient seul à 10 min à la fin de la durée : pas de message radio à attendre.
            patient.interval_min, patient.reinforced_until, patient.rhythm_state = 10, None, "applied"
            audit.record(db, "renforce_termine", patient_id=patient.id)

    # 4. Réglages non confirmés : nouvel envoi, puis alerte après trois essais.
    retry_before = now - timedelta(minutes=s.downlink_retry_minutes)
    for dl in db.execute(select(Downlink).where(Downlink.status.in_(("a_pousser", "poussee")),
                                                Downlink.requested_at <= retry_before)).scalars():
        patient = db.get(Patient, dl.patient_id)
        if dl.attempts >= 3:
            dl.status = "abandonnee"
            if not open_alert(db, patient, "reglage_non_applique"):
                raise_alert(db, patient, "reglage_non_applique", "importante", now)
            continue
        if patient.holter and (dl.pushed_at is None or dl.pushed_at <= retry_before) \
                and downlinks_24h(db, patient, now) < DOWNLINK_QUOTA:
            push_downlink(db, dl, patient.holter.ttn_device_id, now)
