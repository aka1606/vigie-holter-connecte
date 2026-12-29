"""Administration : comptes, holters, patients. L'admin ne voit pas les données médicales."""
import secrets
from datetime import datetime, timedelta
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import audit
from ..config import get_settings
from ..db import get_db, utcnow
from ..deps import require_admin
from ..models import Holter, Patient, User, UserSession
from ..security import hash_password
from ..services import monitoring

router = APIRouter(prefix="/admin", tags=["administration"])
EMAIL = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class Body(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)


def _flush(db: Session, conflict: str) -> None:
    """Envoie les changements à la base ; une contrainte d'unicité violée devient une erreur 409 lisible."""
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, conflict)


# ---------- comptes ----------

class UserIn(Body):
    email: str = Field(max_length=254, pattern=EMAIL)
    full_name: str = Field(min_length=1, max_length=120)
    role: Literal["medecin", "admin"] = "medecin"


class UserPatch(Body):
    email: Optional[str] = Field(default=None, max_length=254, pattern=EMAIL)
    full_name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    active: Optional[bool] = None
    unlock: Optional[bool] = None
    reset_mfa: Optional[bool] = None
    reset_password: Optional[bool] = None


def _user_json(u: User) -> dict:
    return {"id": u.id, "email": u.email, "full_name": u.full_name, "role": u.role, "active": u.active,
            "mfa_enabled": u.mfa_enabled, "locked_until": u.locked_until,
            "locked": bool(u.locked_until and u.locked_until > utcnow()), "available": u.available}


def _temporary_password() -> str:
    return secrets.token_urlsafe(12) + "!A1"  # à changer à la première connexion


def _close_sessions(db: Session, u: User) -> None:
    for s in db.execute(select(UserSession).where(UserSession.user_id == u.id)).scalars():
        s.revoked = True


@router.get("/users")
def users(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return [_user_json(u) for u in db.execute(select(User).order_by(User.full_name)).scalars()]


@router.post("/users", status_code=201)
def create_user(body: UserIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    temp = _temporary_password()
    u = User(email=body.email.lower(), full_name=body.full_name, role=body.role,
             password_hash=hash_password(temp), must_change_password=True)
    db.add(u)
    _flush(db, "e-mail déjà utilisé")
    audit.record(db, "compte_cree", actor=admin, details={"compte": u.email, "role": u.role})
    db.commit()
    return {"user": _user_json(u), "temporary_password": temp}


@router.patch("/users/{user_id}")
def patch_user(user_id: int, body: UserPatch, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    u = db.get(User, user_id)
    if u is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "compte introuvable")
    if u.id == admin.id:
        # Garantit aussi qu'il reste toujours un administrateur actif.
        raise HTTPException(status.HTTP_409_CONFLICT, "un autre administrateur doit modifier votre compte")
    account, changes, temp = u.email, {}, None
    if body.full_name is not None and body.full_name != u.full_name:
        u.full_name = changes["nom"] = body.full_name
    if body.email is not None and body.email.lower() != u.email:
        u.email = changes["email"] = body.email.lower()
    if body.active is not None and body.active != u.active:
        if not body.active:
            n = db.execute(select(func.count(Patient.id)).where(Patient.referent_id == u.id, Patient.active)).scalar()
            if n:
                raise HTTPException(status.HTTP_409_CONFLICT, "ce médecin est encore référent de "
                                    f"{n} patient{'s' if n > 1 else ''} : désignez d'abord un autre médecin")
            _close_sessions(db, u)
        u.active = changes["actif"] = body.active
    if body.unlock:
        u.locked_until, u.failed_logins = None, 0
        changes["deverrouille"] = True
    if body.reset_mfa:
        u.mfa_enabled, u.totp_secret_enc, u.last_totp_step = False, None, None
        _close_sessions(db, u)
        changes["mfa_reinitialise"] = True
    if body.reset_password:
        temp = _temporary_password()
        u.password_hash, u.must_change_password = hash_password(temp), True
        u.locked_until, u.failed_logins = None, 0
        _close_sessions(db, u)
        changes["mot_de_passe_reinitialise"] = True
    if changes:
        _flush(db, "e-mail déjà utilisé")
        audit.record(db, "compte_modifie", actor=admin, details={"compte": account, **changes})
        db.commit()
    return {**_user_json(u), **({"temporary_password": temp} if temp else {})}


# ---------- holters ----------

class HolterIn(Body):
    dev_eui: str = Field(pattern=r"^[0-9A-Fa-f]{16}$")
    ttn_device_id: str = Field(pattern=r"^[a-z0-9-]{3,36}$")
    label: str = Field(min_length=1, max_length=64)


class HolterPatch(Body):
    label: Optional[str] = Field(default=None, min_length=1, max_length=64)
    retired: Optional[bool] = None


def _holter_state(h: Holter, wearer: Optional[Patient], now: datetime) -> str:
    """Même règle que l'alerte « holter injoignable » de la surveillance."""
    if h.retired_at:
        return "retire"
    if wearer is None:
        return "libre"
    limit = now - timedelta(minutes=get_settings().signal_loss_minutes)
    if (h.last_seen_at or wearer.created_at) <= limit:
        return "silencieux"
    return "emet" if h.last_seen_at else "en_attente"


@router.get("/holters")
def holters(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    wearers = {p.holter_id: p for p in db.execute(select(Patient).where(Patient.holter_id.is_not(None))).scalars()}
    now = utcnow()
    return [{"id": h.id, "dev_eui": h.dev_eui, "ttn_device_id": h.ttn_device_id, "label": h.label,
             "last_seen_at": h.last_seen_at, "state": _holter_state(h, wearers.get(h.id), now)}
            for h in db.execute(select(Holter).order_by(Holter.label)).scalars()]


@router.post("/holters", status_code=201)
def create_holter(body: HolterIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    h = Holter(dev_eui=body.dev_eui.upper(), ttn_device_id=body.ttn_device_id, label=body.label)
    db.add(h)
    _flush(db, "un holter est déjà enregistré avec ce DevEUI ou cet identifiant TTN")
    audit.record(db, "holter_enregistre", actor=admin, details={"holter": h.ttn_device_id})
    db.commit()
    return {"id": h.id}


@router.patch("/holters/{holter_id}")
def patch_holter(holter_id: int, body: HolterPatch, admin: User = Depends(require_admin),
                 db: Session = Depends(get_db)):
    h = db.get(Holter, holter_id)
    if h is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "holter introuvable")
    changes = {}
    if body.label is not None and body.label != h.label:
        h.label = changes["nom"] = body.label
    if body.retired is not None and body.retired != bool(h.retired_at):
        if body.retired and db.execute(select(Patient.id).where(Patient.holter_id == h.id)).first():
            raise HTTPException(status.HTTP_409_CONFLICT, "ce holter est porté par un patient : dissociez-le d'abord")
        h.retired_at = utcnow() if body.retired else None
        changes["retire"] = body.retired
    if changes:
        audit.record(db, "holter_modifie", actor=admin, details={"holter": h.ttn_device_id, **changes})
        db.commit()
    return {"ok": True}


# ---------- patients ----------

class PatientIn(Body):
    code: str = Field(pattern=r"^[A-Za-z0-9-]{1,32}$")
    display_name: str = Field(min_length=1, max_length=120)
    phone: Optional[str] = Field(default=None, max_length=32)
    holter_id: Optional[int] = None
    referent_id: Optional[int] = None


class PatientPatch(Body):
    display_name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    phone: Optional[str] = Field(default=None, max_length=32)  # chaîne vide : efface le numéro
    holter_id: Optional[int] = None
    referent_id: Optional[int] = None
    unassign_holter: bool = False
    unassign_referent: bool = False
    active: Optional[bool] = None


HOLTER_TAKEN = "ce holter est déjà associé à un autre patient"


def _assign(db: Session, p: Patient, holter_id: Optional[int], referent_id: Optional[int]) -> dict:
    """Associe un holter et désigne un référent ; renvoie ce qui a changé, pour le journal."""
    changes = {}
    if holter_id is not None and holter_id != p.holter_id:
        h = db.get(Holter, holter_id)
        if h is None or h.retired_at:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "holter inconnu ou retiré du parc")
        p.holter_id = h.id
        changes["holter"] = h.ttn_device_id
    if referent_id is not None and referent_id != p.referent_id:
        ref = db.get(User, referent_id)
        if ref is None or ref.role != "medecin" or not ref.active:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "médecin invalide")
        p.referent_id = ref.id
        changes["referent"] = ref.full_name
    return changes


@router.get("/patients")
def patients(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return [{"id": p.id, "code": p.code, "display_name": p.display_name, "phone": p.phone, "holter_id": p.holter_id,
             "referent_id": p.referent_id, "active": p.active}
            for p in db.execute(select(Patient).order_by(Patient.code)).scalars()]


@router.post("/patients", status_code=201)
def create_patient(body: PatientIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    if db.execute(select(Patient.id).where(Patient.code == body.code)).first():
        raise HTTPException(status.HTTP_409_CONFLICT, "code patient déjà utilisé")
    p = Patient(code=body.code, display_name=body.display_name, phone=body.phone or None)
    changes = _assign(db, p, body.holter_id, body.referent_id)
    db.add(p)
    _flush(db, HOLTER_TAKEN if body.holter_id is not None else "code patient déjà utilisé")
    audit.record(db, "patient_cree", actor=admin, patient_id=p.id, details=changes)
    db.commit()
    return {"id": p.id}


@router.patch("/patients/{patient_id}")
def patch_patient(patient_id: int, body: PatientPatch, admin: User = Depends(require_admin),
                  db: Session = Depends(get_db)):
    p = db.get(Patient, patient_id)
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "patient introuvable")
    changes = {}
    if body.active is False and p.active:
        try:
            monitoring.stop_follow_up(db, p, admin, utcnow())
        except monitoring.FollowUpError:
            # Message volontairement neutre : l'administrateur n'a pas à connaître l'état médical du patient.
            raise HTTPException(status.HTTP_409_CONFLICT, "le suivi médical n'est pas terminé : "
                                "voyez avec le médecin référent avant d'archiver ce patient")
        changes["actif"] = False
    elif body.active and not p.active:
        ref = p.referent
        if ref and not ref.active:  # le médecin a pu quitter le service entre-temps
            p.referent_id = None
        p.active = changes["actif"] = True
    if not p.active and (body.holter_id is not None or body.referent_id is not None):
        raise HTTPException(status.HTTP_409_CONFLICT, "ce patient est archivé : réactivez-le d'abord")
    if body.display_name is not None and body.display_name != p.display_name:
        p.display_name = changes["nom"] = body.display_name
    if body.phone is not None and (body.phone or None) != p.phone:
        p.phone = body.phone or None
        changes["telephone"] = True  # le numéro lui-même n'entre pas dans un journal ineffaçable
    if body.unassign_holter and p.holter_id is not None:
        p.holter_id = changes["holter"] = None
    if body.unassign_referent and p.referent_id is not None:
        p.referent_id = changes["referent"] = None
    changes.update(_assign(db, p, None if body.unassign_holter else body.holter_id,
                           None if body.unassign_referent else body.referent_id))
    if changes:
        _flush(db, HOLTER_TAKEN)
        audit.record(db, "patient_modifie", actor=admin, patient_id=p.id, details=changes)
        db.commit()
    return {"ok": True}
