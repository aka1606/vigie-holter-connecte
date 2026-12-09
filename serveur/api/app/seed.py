"""Données de démonstration pour tester Vigie en local.

    python -m app.seed            crée les comptes, holters, patients et 24 h d'historique
Les secrets TOTP des comptes de démo sont écrits dans dev-secrets.json (hors dépôt).
Refuse de tourner si VIGIE_DEV n'est pas activé.
"""
import json
import os
import random
from datetime import timedelta
from pathlib import Path

import pyotp
from sqlalchemy import select

from .config import get_settings
from .db import SessionLocal, get_engine, init_db, utcnow
from .models import Holter, Patient, Uplink, User
from .security import encrypt, hash_password

SECRETS_FILE = Path("dev-secrets.json")
ACCOUNTS = [("admin@vigie.test", "Admin Vigie", "admin"),
            ("durand@vigie.test", "Dr Durand", "medecin"),
            ("martin@vigie.test", "Dr Martin", "medecin")]
# code patient, ttn_device_id, DevEUI, FC de base, limites basses
PATIENTS = [("1", "holter-patient-1", "0004A30B001E43CB", 72, 50),
            ("231", "holter-231", "70B3D57ED0000231", 71, 50),
            ("207", "holter-207", "70B3D57ED0000207", 91, 50),
            ("209", "holter-209", "70B3D57ED0000209", 86, 50),
            ("117", "holter-117", "70B3D57ED0000117", 51, 45)]


def _history(db, patient: Patient, holter: Holter, base: int, end_minutes_ago: int, rnd: random.Random):
    now = utcnow()
    t = now - timedelta(hours=24)
    m = float(base)
    while t <= now - timedelta(minutes=end_minutes_ago):
        m += (base - m) * 0.25 + rnd.uniform(-3.5, 3.5)
        spread = rnd.uniform(6, 16)
        db.add(Uplink(patient_id=patient.id, holter_id=holter.id, received_at=t, msg_type="periodique",
                      hr_mean=round(m), hr_min=round(m - spread * rnd.uniform(0.4, 0.7)),
                      hr_max=round(m + spread * rnd.uniform(0.5, 0.9)), state="normal",
                      thr_version=1, quality=rnd.randint(10, 15), rssi=round(rnd.uniform(-66, -56), 1),
                      snr=round(rnd.uniform(6, 10), 1), gateway_id="ttn-ceri-v3", raw=""))
        holter.last_seen_at = t
        t += timedelta(minutes=10)


def main():
    s = get_settings()
    if not s.dev:
        raise SystemExit("seed réservé au mode développement (VIGIE_DEV=1)")
    password = os.getenv("VIGIE_DEV_PASSWORD", "Vigie-Demo-2026!")
    get_engine()
    init_db()
    db = SessionLocal()
    if db.execute(select(User)).first():
        print("Base déjà remplie, rien à faire.")
        return
    secrets_out, users = {}, {}
    for email, name, role in ACCOUNTS:
        secret = pyotp.random_base32()
        u = User(email=email, full_name=name, role=role, password_hash=hash_password(password),
                 totp_secret_enc=encrypt(secret), mfa_enabled=True)
        db.add(u)
        users[email] = u
        secrets_out[email] = secret
    db.flush()
    rnd = random.Random(2026)
    for code, dev_id, eui, base, low in PATIENTS:
        h = Holter(dev_eui=eui, ttn_device_id=dev_id, label=f"holter {code}" if code != "1" else "holter réel")
        db.add(h)
        db.flush()
        p = Patient(code=code, display_name=f"Patient {code}", holter_id=h.id,
                    referent_id=users["durand@vigie.test"].id, thr_low=low)
        db.add(p)
        db.flush()
        # 209 s'arrête d'émettre il y a 32 min : la perte de signal apparaîtra au premier passage des tâches.
        _history(db, p, h, base, 32 if code == "209" else 6, rnd)
    db.commit()
    SECRETS_FILE.write_text(json.dumps(secrets_out, indent=2))
    print(f"Comptes créés (mot de passe : {password}) :")
    for email, _, role in ACCOUNTS:
        print(f"  {role:8} {email}")
    print(f"Secrets TOTP dans {SECRETS_FILE} ; code du moment : python tools/totp.py durand@vigie.test")


if __name__ == "__main__":
    main()
