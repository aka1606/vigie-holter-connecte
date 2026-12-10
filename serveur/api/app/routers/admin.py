"""Administration : comptes, holters, patients. L'admin ne voit pas les données médicales."""
import secrets
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import audit
from ..db import get_db
from ..deps import require_admin
from ..models import Holter, Patient, User, UserSession
from ..security import hash_password

router = APIRouter(prefix="/admin", tags=["administration"])


class UserIn(BaseModel):
    email: str = Field(max_length=254)
    full_name: str = Field(max_length=120)
    role: Literal["medecin", "admin"] = "medecin"


class UserPatch(BaseModel):
    active: Optional[bool] = None
    unlock: Optional[bool] = None
    reset_mfa: Optional[bool] = None


def _user_json(u: User) -> dict:
    return {"id": u.id, "email": u.email, "full_name": u.full_name, "role": u.role, "active": u.active,
            "mfa_enabled": u.mfa_enabled, "locked_until": u.locked_until, "available": u.available}


@router.get("/users")
def users(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return [_user_json(u) for u in db.execute(select(User).order_by(User.full_name)).scalars()]


@router.post("/users", status_code=201)
def create_user(body: UserIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    temp = secrets.token_urlsafe(12) + "!A1"  # mot de passe provisoire, à changer à la première connexion
    u = User(email=body.email.strip().lower(), full_name=body.full_name, role=body.role,
             password_hash=hash_password(temp), must_change_password=True)
    db.add(u)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "e-mail déjà utilisé")
    audit.record(db, "compte_cree", actor=admin, details={"compte": u.email, "role": u.role})
    db.commit()
    return {"user": _user_json(u), "temporary_password": temp}


@router.patch("/users/{user_id}")
def patch_user(user_id: int, body: UserPatch, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    u = db.get(User, user_id)
    if u is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "compte introuvable")
    changes = {}
    if body.active is not None:
        u.active = body.active
        changes["actif"] = body.active
        if not body.active:  # désactivation : toutes ses sessions tombent
            for s in db.execute(select(UserSession).where(UserSession.user_id == u.id)).scalars():
                s.revoked = True
    if body.unlock:
        u.locked_until, u.failed_logins = None, 0
        changes["deverrouille"] = True
    if body.reset_mfa:
        u.mfa_enabled, u.totp_secret_enc, u.last_totp_step = False, None, None
        changes["mfa_reinitialise"] = True
    audit.record(db, "compte_modifie", actor=admin, details={"compte": u.email, **changes})
    db.commit()
    return _user_json(u)


class HolterIn(BaseModel):
    dev_eui: str = Field(pattern=r"^[0-9A-Fa-f]{16}$")
    ttn_device_id: str = Field(pattern=r"^[a-z0-9-]{3,36}$")
    label: str = Field(max_length=64)


@router.get("/holters")
def holters(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return [{"id": h.id, "dev_eui": h.dev_eui, "ttn_device_id": h.ttn_device_id, "label": h.label,
             "last_seen_at": h.last_seen_at} for h in db.execute(select(Holter)).scalars()]


@router.post("/holters", status_code=201)
def create_holter(body: HolterIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    h = Holter(dev_eui=body.dev_eui.upper(), ttn_device_id=body.ttn_device_id, label=body.label)
    db.add(h)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "holter déjà enregistré")
    audit.record(db, "holter_enregistre", actor=admin, details={"holter": h.ttn_device_id})
    db.commit()
    return {"id": h.id}


class PatientIn(BaseModel):
    code: str = Field(pattern=r"^[A-Za-z0-9-]{1,32}$")
    display_name: str = Field(max_length=120)
    phone: Optional[str] = Field(default=None, max_length=32)


class PatientPatch(BaseModel):
    holter_id: Optional[int] = None
    referent_id: Optional[int] = None
    unassign_holter: bool = False


@router.get("/patients")
def patients(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return [{"id": p.id, "code": p.code, "display_name": p.display_name, "holter_id": p.holter_id,
             "referent_id": p.referent_id, "active": p.active} for p in db.execute(select(Patient)).scalars()]


@router.post("/patients", status_code=201)
def create_patient(body: PatientIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    p = Patient(code=body.code, display_name=body.display_name, phone=body.phone)
    db.add(p)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "code patient déjà utilisé")
    audit.record(db, "patient_cree", actor=admin, patient_id=p.id)
    db.commit()
    return {"id": p.id}


@router.patch("/patients/{patient_id}")
def patch_patient(patient_id: int, body: PatientPatch, admin: User = Depends(require_admin),
                  db: Session = Depends(get_db)):
    p = db.get(Patient, patient_id)
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "patient introuvable")
    changes = {}
    if body.unassign_holter:
        p.holter_id = None
        changes["holter"] = None
    elif body.holter_id is not None:
        if db.get(Holter, body.holter_id) is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "holter inconnu")
        p.holter_id = body.holter_id
        changes["holter"] = body.holter_id
    if body.referent_id is not None:
        ref = db.get(User, body.referent_id)
        if ref is None or ref.role != "medecin" or not ref.active:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "médecin invalide")
        p.referent_id = ref.id
        changes["referent"] = ref.full_name
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "ce holter est déjà associé à un autre patient")
    audit.record(db, "patient_modifie", actor=admin, patient_id=p.id, details=changes)
    db.commit()
    return {"ok": True}
