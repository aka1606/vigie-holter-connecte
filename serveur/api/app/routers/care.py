"""Routes du médecin : urgences, patients, réglages, transferts, disponibilité."""
from datetime import datetime, timedelta
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import audit
from ..db import get_db, utcnow
from ..deps import current_user, require_medecin
from ..models import Alert, Patient, Transfer, Uplink, User
from ..services import monitoring

router = APIRouter(tags=["soins"])
SEVERITY_ORDER = {"critique": 0, "importante": 1, "info": 2}


def _patient_for(db: Session, patient_id: int, user: User) -> Patient:
    p = db.get(Patient, patient_id)
    if p is None or not p.active:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "patient introuvable")
    if user.role != "admin" and p.referent_id != user.id:
        # 404 plutôt que 403 : on ne confirme pas l'existence d'un dossier qui n'est pas le sien.
        raise HTTPException(status.HTTP_404_NOT_FOUND, "patient introuvable")
    return p


def _last_uplink(db: Session, patient_id: int) -> Optional[Uplink]:
    return db.execute(select(Uplink).where(Uplink.patient_id == patient_id)
                      .order_by(Uplink.received_at.desc()).limit(1)).scalar_one_or_none()


def _uplink_json(u: Uplink) -> dict:
    return {"received_at": u.received_at, "type": u.msg_type, "hr_mean": u.hr_mean, "hr_min": u.hr_min,
            "hr_max": u.hr_max, "state": u.state, "irregular": u.irregular, "pause": u.pause,
            "thr_version": u.thr_version, "quality": u.quality, "rssi": u.rssi, "snr": u.snr,
            "gateway": u.gateway_id}


def _alert_json(a: Alert) -> dict:
    return {"id": a.id, "patient_id": a.patient_id, "patient_code": a.patient.code, "kind": a.kind,
            "severity": a.severity, "status": a.status, "started_at": a.started_at, "value": a.value,
            "limit": a.limit, "escalate_at": a.escalate_at, "escalated_at": a.escalated_at,
            "resolved_at": a.resolved_at, "ack_at": a.ack_at, "ack_note": a.ack_note,
            "ack_outcome": a.ack_outcome}


def _patient_json(db: Session, p: Patient) -> dict:
    last = _last_uplink(db, p.id)
    open_alerts = db.execute(select(Alert).where(Alert.patient_id == p.id, Alert.status == "ouverte")).scalars().all()
    week = db.execute(select(func.count(Alert.id)).where(Alert.patient_id == p.id,
                                                          Alert.started_at >= utcnow() - timedelta(days=7))).scalar()
    level = min((SEVERITY_ORDER[a.severity] for a in open_alerts), default=3)
    return {"id": p.id, "code": p.code, "display_name": p.display_name, "phone": p.phone,
            "photo": p.photo_path, "holter": p.holter.label if p.holter else None,
            "referent": p.referent.full_name if p.referent else None,
            "limits": {"low": p.thr_low, "high": p.thr_high, "version": p.thr_version, "state": p.thr_state},
            "interval_min": p.interval_min, "reinforced_until": p.reinforced_until,
            "status": ["critique", "importante", "info", "stable"][level],
            "last_uplink": _uplink_json(last) if last else None, "alerts_7d": week,
            "open_alerts": [_alert_json(a) for a in open_alerts]}


# ---------- urgences ----------

@router.get("/alerts")
def urgent(user: User = Depends(current_user), db: Session = Depends(get_db)):
    q = select(Alert).join(Patient).where(Alert.status == "ouverte")
    if user.role != "admin":
        # le référent voit ses alertes ; tout médecin voit celles déjà escaladées à la garde
        q = q.where((Patient.referent_id == user.id) | Alert.escalated_at.is_not(None))
    alerts = db.execute(q).scalars().all()
    alerts.sort(key=lambda a: (SEVERITY_ORDER[a.severity], a.escalate_at or a.started_at))
    out = []
    for a in alerts:
        item = _alert_json(a)
        last = _last_uplink(db, a.patient_id)
        item["last_uplink"] = _uplink_json(last) if last else None
        item["limits"] = {"low": a.patient.thr_low, "high": a.patient.thr_high}
        out.append(item)
    return out


class AckIn(BaseModel):
    outcome: Optional[Literal["appel_ras", "consultation", "urgences", "fausse_alerte", "autre"]] = None
    note: Optional[str] = Field(default=None, max_length=500)


@router.post("/alerts/{alert_id}/ack")
def ack(alert_id: int, body: AckIn, user: User = Depends(require_medecin), db: Session = Depends(get_db)):
    a = db.get(Alert, alert_id)
    if a is None or a.status != "ouverte":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "alerte introuvable ou déjà traitée")
    if a.patient.referent_id != user.id and a.escalated_at is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "alerte introuvable ou déjà traitée")
    monitoring.acknowledge(db, a, user, body.note, utcnow(), body.outcome)
    db.commit()
    return _alert_json(a)


# ---------- patients ----------

@router.get("/patients")
def my_patients(scope: Literal["mine", "unassigned"] = "mine", user: User = Depends(current_user),
                db: Session = Depends(get_db)):
    q = select(Patient).where(Patient.active)
    if scope == "unassigned":
        q = q.where(Patient.referent_id.is_(None))
    elif user.role != "admin":
        q = q.where(Patient.referent_id == user.id)
    patients = [_patient_json(db, p) for p in db.execute(q).scalars()]
    order = {"critique": 0, "importante": 1, "info": 2, "stable": 3}
    patients.sort(key=lambda p: (order[p["status"]], p["code"]))
    if scope == "unassigned":  # liste réduite : pas de données médicales avant prise en charge
        return [{"id": p["id"], "code": p["code"], "holter": p["holter"]} for p in patients]
    return patients


@router.get("/patients/{patient_id}")
def patient_detail(patient_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _patient_json(db, _patient_for(db, patient_id, user))


@router.get("/patients/{patient_id}/uplinks")
def patient_uplinks(patient_id: int, start: datetime = Query(...), end: datetime = Query(...),
                    user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = _patient_for(db, patient_id, user)
    start, end = start.replace(tzinfo=None), end.replace(tzinfo=None)
    if end <= start or end - start > timedelta(days=31):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "période invalide (31 jours maximum)")
    rows = db.execute(select(Uplink).where(Uplink.patient_id == p.id, Uplink.received_at >= start,
                                           Uplink.received_at <= end).order_by(Uplink.received_at)).scalars()
    return [_uplink_json(u) for u in rows]


@router.post("/patients/{patient_id}/claim")
def claim(patient_id: int, user: User = Depends(require_medecin), db: Session = Depends(get_db)):
    p = db.get(Patient, patient_id)
    if p is None or not p.active or p.referent_id is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "patient introuvable ou déjà suivi")
    p.referent_id = user.id
    audit.record(db, "prise_en_charge", actor=user, patient_id=p.id)
    db.commit()
    return {"ok": True}


class LimitsIn(BaseModel):
    low: int = Field(ge=30, le=100, description="limite basse entre 30 et 100 bpm")
    high: int = Field(ge=80, le=220, description="limite haute entre 80 et 220 bpm")

    @model_validator(mode="after")
    def _gap(self):
        if self.high - self.low < 20:
            raise ValueError("il faut au moins 20 bpm d'écart entre la limite basse et la limite haute")
        return self


@router.put("/patients/{patient_id}/limits")
def set_limits(patient_id: int, body: LimitsIn, user: User = Depends(require_medecin), db: Session = Depends(get_db)):
    p = _patient_for(db, patient_id, user)
    dl = monitoring.request_limits(db, p, body.low, body.high, user, utcnow())
    db.commit()
    return {"version": p.thr_version, "state": p.thr_state, "downlink": dl.status}


class RhythmIn(BaseModel):
    mode: Literal["normal", "renforce"]
    duration_min: Literal[60, 120, 360] = 120


@router.put("/patients/{patient_id}/rhythm")
def set_rhythm(patient_id: int, body: RhythmIn, user: User = Depends(require_medecin), db: Session = Depends(get_db)):
    p = _patient_for(db, patient_id, user)
    dl = monitoring.request_rhythm(db, p, body.mode == "renforce", body.duration_min, user, utcnow())
    db.commit()
    return {"interval_min": p.interval_min, "reinforced_until": p.reinforced_until, "downlink": dl.status}


# ---------- transferts et disponibilité ----------

class TransferIn(BaseModel):
    to_user_id: int


@router.post("/patients/{patient_id}/transfers")
def transfer(patient_id: int, body: TransferIn, user: User = Depends(require_medecin), db: Session = Depends(get_db)):
    p = _patient_for(db, patient_id, user)
    to = db.get(User, body.to_user_id)
    if to is None or not to.active or to.role != "medecin" or to.id == user.id:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "destinataire invalide")
    t = Transfer(patient_id=p.id, from_id=user.id, to_id=to.id)
    db.add(t)
    db.flush()
    audit.record(db, "transfert_demande", actor=user, patient_id=p.id, details={"vers": to.full_name})
    db.commit()
    return {"id": t.id, "status": t.status}


@router.get("/transfers")
def my_transfers(user: User = Depends(require_medecin), db: Session = Depends(get_db)):
    rows = db.execute(select(Transfer).where(Transfer.to_id == user.id, Transfer.status == "demande")).scalars()
    return [{"id": t.id, "patient_id": t.patient_id, "from": db.get(User, t.from_id).full_name,
             "created_at": t.created_at} for t in rows]


class AnswerIn(BaseModel):
    accept: bool


@router.post("/transfers/{transfer_id}")
def answer_transfer(transfer_id: int, body: AnswerIn, user: User = Depends(require_medecin),
                    db: Session = Depends(get_db)):
    t = db.get(Transfer, transfer_id)
    if t is None or t.to_id != user.id or t.status != "demande":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "transfert introuvable")
    t.status, t.answered_at = ("acceptee" if body.accept else "refusee"), utcnow()
    if body.accept:
        db.get(Patient, t.patient_id).referent_id = user.id  # le demandeur reste référent jusqu'ici
    audit.record(db, "transfert_" + t.status, actor=user, patient_id=t.patient_id)
    db.commit()
    return {"status": t.status}


class AvailabilityIn(BaseModel):
    available: bool


@router.put("/me/availability")
def availability(body: AvailabilityIn, user: User = Depends(require_medecin), db: Session = Depends(get_db)):
    user.available = body.available
    audit.record(db, "disponible" if body.available else "absent", actor=user)
    db.commit()
    return {"available": user.available}


@router.get("/doctors")
def doctors(user: User = Depends(require_medecin), db: Session = Depends(get_db)):
    rows = db.execute(select(User).where(User.role == "medecin", User.active, User.id != user.id)).scalars()
    return [{"id": u.id, "full_name": u.full_name, "available": u.available} for u in rows]
