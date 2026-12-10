import base64
import os
import time
from urllib.parse import parse_qs, urlparse

import pyotp
import pytest
from cryptography.fernet import Fernet

os.environ.update({
    "VIGIE_DATA_KEY": Fernet.generate_key().decode(),
    "VIGIE_INGEST_TOKEN": "jeton-node-red-test",
    "VIGIE_COOKIE_SECURE": "0",
    "VIGIE_JOBS_ENABLED": "0",
    "VIGIE_SMTP_HOST": "127.0.0.1",
    "VIGIE_SMTP_PORT": "1",
})

from fastapi.testclient import TestClient  # noqa: E402

from app import db as dbmod, mailer  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.models import Holter, Patient, User  # noqa: E402
from app.security import hash_password  # noqa: E402
from app.services import monitoring  # noqa: E402

PASSWORD = "Correct-Cheval-42"


@pytest.fixture
def app_db(tmp_path, monkeypatch):
    monkeypatch.setenv("VIGIE_DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    get_settings.cache_clear()
    dbmod.reset_engine()
    dbmod.init_db()
    mailer.outbox.clear()
    pushed = []

    class FakeResp:
        def raise_for_status(self):
            pass

    monkeypatch.setattr(monitoring.httpx, "post", lambda url, json, **kw: pushed.append(json) or FakeResp())

    class FakeSMTP:  # serveur de mail qui accepte tout ; un test peut le remplacer pour simuler une panne
        def __init__(self, *a, **kw):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def send_message(self, msg):
            pass

    monkeypatch.setattr(mailer.smtplib, "SMTP", FakeSMTP)
    from app.main import app
    yield app, pushed
    dbmod.reset_engine()


@pytest.fixture
def session(app_db):
    s = dbmod.SessionLocal()
    yield s
    s.close()


@pytest.fixture
def world(session):
    """Deux médecins, un admin, un holter associé au patient 231 dont le Dr Durand est référent."""
    durand = User(email="durand@hopital.test", full_name="Dr Durand", role="medecin", password_hash=hash_password(PASSWORD))
    martin = User(email="martin@hopital.test", full_name="Dr Martin", role="medecin", password_hash=hash_password(PASSWORD))
    admin = User(email="admin@hopital.test", full_name="Admin", role="admin", password_hash=hash_password(PASSWORD))
    holter = Holter(dev_eui="0004A30B001E43CB", ttn_device_id="holter-patient-1", label="holter 231")
    session.add_all([durand, martin, admin, holter])
    session.flush()
    p = Patient(code="231", display_name="Patient 231", holter_id=holter.id, referent_id=durand.id)
    session.add(p)
    session.commit()
    return {"durand": durand, "martin": martin, "admin": admin, "holter": holter, "patient": p}


def client(app_db):
    c = TestClient(app_db[0])
    c.headers["X-Vigie"] = "1"
    return c


def login(c, email, secrets_store):
    r = c.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    if email not in secrets_store:
        uri = c.post("/api/v1/auth/mfa/setup").json()["otpauth_uri"]
        secrets_store[email] = {"secret": parse_qs(urlparse(uri).query)["secret"][0], "next": 0}
    st = secrets_store[email]
    step = max(int(time.time()) // 30, st["next"])
    code = pyotp.TOTP(st["secret"]).at(step * 30)
    st["next"] = step + 1  # le même code ne sera pas rejoué
    r = c.post("/api/v1/auth/mfa/verify", json={"code": code})
    assert r.status_code == 200, r.text
    return c


def uplink(c, raw: bytes, device="holter-patient-1", rssi=-61.0, snr=8.5):
    msg = {"end_device_ids": {"device_id": device},
           "uplink_message": {"f_port": 1, "f_cnt": 1, "frm_payload": base64.b64encode(raw).decode(),
                              "rx_metadata": [{"rssi": rssi, "snr": snr, "gateway_ids": {"gateway_id": "ttn-ceri-v3"}}]}}
    return c.post("/api/v1/internal/ttn/uplink", json=msg, headers={"Authorization": "Bearer jeton-node-red-test"})
