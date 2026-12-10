"""Cas ajoutés après la relecture critique du projet."""
from datetime import timedelta

from app import mailer
from app.db import SessionLocal, utcnow
from app.models import Alert, Holter, Patient, Uplink
from app.payload import decode_uplink
from app.services import monitoring
from conftest import client, login, uplink


def _tick(minutes):
    db = SessionLocal()
    monitoring.tick(db, utcnow() + timedelta(minutes=minutes))
    db.commit()
    db.close()


def _alert(alert_id):
    db = SessionLocal()
    a = db.get(Alert, alert_id)
    db.close()
    return a


def test_bit_rythme_renforce_dans_la_trame():
    assert decode_uplink(bytes([0x80, 70, 64, 78, 0, 0x1C])).reinforced is True
    assert decode_uplink(bytes([0x81, 36, 34, 39, 1, 0x1C])).msg_type == "evenement"
    assert decode_uplink(bytes([78, 0, 1])).reinforced is None  # ancien format : on ne sait pas


def test_rythme_reste_en_attente_tant_que_le_holter_ne_confirme_pas(app_db, world):
    c = login(client(app_db), "durand@hopital.test", {})
    pid = world["patient"].id
    c.put(f"/api/v1/patients/{pid}/rhythm", json={"mode": "renforce", "duration_min": 120})
    assert c.get(f"/api/v1/patients/{pid}").json()["rhythm_state"] == "pending"
    _tick(31)  # même après le délai de renvoi, aucune confirmation inventée
    assert c.get(f"/api/v1/patients/{pid}").json()["rhythm_state"] == "pending"
    uplink(c, bytes([0x00, 70, 64, 78, 0, 0x1C]))  # trame sans le bit : toujours en attente
    assert c.get(f"/api/v1/patients/{pid}").json()["rhythm_state"] == "pending"
    uplink(c, bytes([0x80, 70, 64, 78, 0, 0x1C]))  # le holter annonce le rythme renforcé
    assert c.get(f"/api/v1/patients/{pid}").json()["rhythm_state"] == "applied"


def test_rythme_jamais_applique_leve_une_alerte(app_db, world):
    c = login(client(app_db), "durand@hopital.test", {})
    c.put(f"/api/v1/patients/{world['patient'].id}/rhythm", json={"mode": "renforce", "duration_min": 120})
    for m in (31, 62, 93, 124):
        _tick(m)
    kinds = [a["kind"] for a in c.get("/api/v1/alerts").json()]
    assert "reglage_non_applique" in kinds


def test_mail_referent_en_echec_escalade_et_nouvel_essai(app_db, world, monkeypatch):
    class Down:
        def __init__(self, *a, **kw):
            raise OSError("serveur de mail injoignable")
    monkeypatch.setattr(mailer.smtplib, "SMTP", Down)
    c = login(client(app_db), "durand@hopital.test", {})
    uplink(c, bytes([1, 36, 34, 39, 1, 0x10]))
    a = c.get("/api/v1/alerts").json()[0]
    assert a["escalated_at"] is not None  # pas d'attente de 15 min si le référent n'a pas pu être prévenu
    assert _alert(a["id"]).mail_failed
    monkeypatch.undo()  # le serveur de mail revient
    import smtplib

    class Up:
        def __init__(self, *a, **kw): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def send_message(self, msg): pass
    monkeypatch.setattr(smtplib, "SMTP", Up)
    _tick(1)
    assert not _alert(a["id"]).mail_failed
    events = [e["event"] for e in c.get("/api/v1/audit").json()]
    assert "mail_echec" in events


def test_rappel_a_la_garde(app_db, world):
    c = login(client(app_db), "durand@hopital.test", {})
    uplink(c, bytes([1, 36, 34, 39, 1, 0x10]))
    _tick(16)
    rappels = lambda: sum("Rappel" in m["Subject"] for m in mailer.outbox)  # noqa: E731
    assert rappels() == 0
    _tick(32)
    assert rappels() == 1


def test_absence_envoie_les_alertes_deja_ouvertes(app_db, world):
    c = login(client(app_db), "durand@hopital.test", {})
    uplink(c, bytes([1, 36, 34, 39, 1, 0x10]))
    assert c.get("/api/v1/alerts").json()[0]["escalated_at"] is None
    r = c.put("/api/v1/me/availability", json={"available": False})
    assert r.json()["escalated_alerts"] == 1
    assert c.get("/api/v1/alerts").json()[0]["escalated_at"] is not None


def test_holter_qui_n_a_jamais_emis(app_db, world):
    db = SessionLocal()
    h = Holter(dev_eui="70B3D57ED0000999", ttn_device_id="holter-999", label="neuf")
    db.add(h)
    db.flush()
    db.add(Patient(code="999", display_name="Patient 999", holter_id=h.id, referent_id=world["durand"].id,
                   created_at=utcnow() - timedelta(minutes=40)))
    db.commit()
    db.close()
    c = login(client(app_db), "durand@hopital.test", {})
    _tick(0)
    assert any(a["kind"] == "perte_signal" and a["patient_code"] == "999" for a in c.get("/api/v1/alerts").json())


def test_trame_rejouee_ignoree(app_db, world):
    c = client(app_db)
    assert uplink(c, bytes([0, 70, 64, 78, 0, 0x10])).json()["state"] == "normal"
    assert uplink(c, bytes([0, 70, 64, 78, 0, 0x10])).json() == {"ignored": "doublon"}
    db = SessionLocal()
    assert db.query(Uplink).count() == 1
    db.close()


def test_seul_l_admin_designe_le_referent(app_db, world):
    c = login(client(app_db), "martin@hopital.test", {})
    assert c.post(f"/api/v1/patients/{world['patient'].id}/claim").status_code in (404, 405)


def test_mot_de_passe_provisoire_a_changer(app_db, world):
    from conftest import PASSWORD
    admin = login(client(app_db), "admin@hopital.test", {})
    r = admin.post("/api/v1/admin/users", json={"email": "leroy@hopital.test", "full_name": "Dr Leroy"})
    temp = r.json()["temporary_password"]
    c = client(app_db)
    c.post("/api/v1/auth/login", json={"email": "leroy@hopital.test", "password": temp})
    import pyotp
    from urllib.parse import parse_qs, urlparse
    secret = parse_qs(urlparse(c.post("/api/v1/auth/mfa/setup").json()["otpauth_uri"]).query)["secret"][0]
    assert c.post("/api/v1/auth/mfa/verify", json={"code": pyotp.TOTP(secret).now()}).json()["must_change_password"]
    assert c.get("/api/v1/patients").status_code == 403  # rien d'autre tant que le mot de passe n'est pas changé
    weak = c.post("/api/v1/auth/password", json={"current_password": temp, "new_password": "court"})
    assert weak.status_code == 422
    ok = c.post("/api/v1/auth/password", json={"current_password": temp, "new_password": "Un-Vrai-Mot-2026"})
    assert ok.status_code == 200
    assert c.get("/api/v1/patients").status_code == 200
    assert PASSWORD  # le mot de passe des comptes de test n'est pas concerné


def test_journal_de_l_admin_sans_donnees_medicales(app_db, world):
    c = login(client(app_db), "durand@hopital.test", {})
    uplink(c, bytes([1, 36, 34, 39, 1, 0x10]))
    admin = login(client(app_db), "admin@hopital.test", {})
    events = {e["event"] for e in admin.get("/api/v1/audit").json()}
    assert "connexion" in events and "alerte" not in events
    assert admin.get("/api/v1/audit/verify").json()["intact"]
