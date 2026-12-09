"""Journal en ajout seul, chaîné par SHA-256.

Chaque entrée contient l'empreinte de la précédente. Modifier ou supprimer une ligne
(même directement en base) casse la chaîne, et /audit/verify le détecte.
"""
import hashlib
import json
from datetime import datetime
from typing import Optional

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from .db import utcnow
from .models import AuditEntry, User

GENESIS = "0" * 64


def _canonical(details: dict) -> str:
    return json.dumps(details, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)


def compute_hash(prev_hash: str, at: datetime, actor_id, actor_label: str, patient_id, event: str, details: str) -> str:
    material = "|".join([prev_hash, at.isoformat(timespec="microseconds"), str(actor_id), actor_label,
                         str(patient_id), event, details])
    return hashlib.sha256(material.encode()).hexdigest()


def record(db: Session, event: str, actor: Optional[User] = None, patient_id: Optional[int] = None,
           details: Optional[dict] = None, actor_label: Optional[str] = None) -> AuditEntry:
    if db.bind.dialect.name == "postgresql":
        # Un seul écrivain à la fois sur la fin de chaîne.
        db.execute(text("SELECT pg_advisory_xact_lock(424242)"))
    last = db.execute(select(AuditEntry).order_by(AuditEntry.id.desc()).limit(1)).scalar_one_or_none()
    prev = last.hash if last else GENESIS
    at = utcnow()
    label = actor_label or (f"{actor.full_name}" if actor else "Système")
    payload = _canonical(details or {})
    entry = AuditEntry(at=at, actor_id=actor.id if actor else None, actor_label=label, patient_id=patient_id,
                       event=event, details=payload, prev_hash=prev,
                       hash=compute_hash(prev, at, actor.id if actor else None, label, patient_id, event, payload))
    db.add(entry)
    db.flush()
    return entry


def verify(db: Session) -> dict:
    prev = GENESIS
    count = 0
    for e in db.execute(select(AuditEntry).order_by(AuditEntry.id)).scalars():
        expected = compute_hash(prev, e.at, e.actor_id, e.actor_label, e.patient_id, e.event, e.details)
        if e.prev_hash != prev or e.hash != expected:
            return {"intact": False, "entries": count, "first_broken_id": e.id}
        prev = e.hash
        count += 1
    return {"intact": True, "entries": count, "first_broken_id": None, "last_hash": prev}
