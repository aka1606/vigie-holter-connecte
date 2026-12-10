"""Consultation du journal et vérification de la chaîne d'empreintes."""
import json
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import audit
from ..db import get_db
from ..deps import current_user
from ..models import AuditEntry, Patient, User

router = APIRouter(prefix="/audit", tags=["journal"])

# Événements visibles par l'administrateur : comptes, connexions, matériel. Les alertes, prises en charge
# et réglages contiennent des valeurs médicales et restent réservés aux médecins.
ADMIN_EVENTS = ("connexion", "connexion_echec", "connexion_refusee", "mfa_echec", "compte_verrouille", "deconnexion",
                "mot_de_passe_change", "mot_de_passe_echec", "compte_cree", "compte_modifie", "holter_enregistre",
                "patient_cree", "patient_modifie", "disponible", "absent")


@router.get("")
def list_entries(patient_id: Optional[int] = None, event: Optional[str] = None,
                 start: Optional[datetime] = None, end: Optional[datetime] = None,
                 limit: int = Query(200, le=1000), user: User = Depends(current_user),
                 db: Session = Depends(get_db)):
    q = select(AuditEntry).order_by(AuditEntry.id.desc()).limit(limit)
    if user.role == "admin":
        q = q.where(AuditEntry.event.in_(ADMIN_EVENTS))
    else:
        mine = select(Patient.id).where(Patient.referent_id == user.id)
        q = q.where((AuditEntry.patient_id.in_(mine)) | (AuditEntry.actor_id == user.id))
    if patient_id is not None:
        q = q.where(AuditEntry.patient_id == patient_id)
    if event:
        q = q.where(AuditEntry.event == event)
    if start:
        q = q.where(AuditEntry.at >= start.replace(tzinfo=None))
    if end:
        q = q.where(AuditEntry.at <= end.replace(tzinfo=None))
    return [{"id": e.id, "at": e.at, "actor": e.actor_label, "patient_id": e.patient_id, "event": e.event,
             "details": json.loads(e.details), "hash": e.hash} for e in db.execute(q).scalars()]


@router.get("/verify")
def verify(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return audit.verify(db)
