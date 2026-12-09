from datetime import timedelta

from app import mailer
from app.db import SessionLocal, utcnow
from app.models import Alert, Holter
from app.services import monitoring
from conftest import client, login, uplink


def _tick(minutes):
    db = SessionLocal()
    monitoring.tick(db, utcnow() + timedelta(minutes=minutes))
    db.commit()
    db.close()


def test_alerte_escalade_et_acquittement(app_db, world):
    c = login(client(app_db), "durand@hopital.test", {})
    assert uplink(c, bytes([1, 36, 34, 39, 1, 0x10])).json()["state"] == "fc_basse"
    alerts = c.get("/api/v1/alerts").json()
    assert len(alerts) == 1 and alerts[0]["severity"] == "critique" and alerts[0]["value"] == 34
    assert alerts[0]["last_uplink"]["rssi"] == -61.0 and alerts[0]["last_uplink"]["snr"] == 8.5
    assert mailer.outbox[-1]["To"] == "durand@hopital.test"
    assert "36" not in mailer.outbox[-1].get_content()  # aucune donnée médicale dans le mail

    _tick(14)
    assert c.get("/api/v1/alerts").json()[0]["escalated_at"] is None
    _tick(16)
    assert c.get("/api/v1/alerts").json()[0]["escalated_at"] is not None
    assert mailer.outbox[-1]["To"] == "garde@hopital.test"

    r = c.post(f"/api/v1/alerts/{alerts[0]['id']}/ack", json={"note": "patient appelé"})
    assert r.json()["status"] == "acquittee"
    uplink(c, bytes([0, 70, 64, 78, 0, 0x10]))
    db = SessionLocal()
    assert db.get(Alert, alerts[0]["id"]).status == "close"
    db.close()
    events = [e["event"] for e in c.get("/api/v1/audit").json()]
    assert {"alerte", "mail_referent", "escalade", "acquittement", "alerte_close"} <= set(events)
    assert c.get("/api/v1/audit/verify").json()["intact"]


def test_referent_absent_escalade_immediate(app_db, world):
    c = login(client(app_db), "durand@hopital.test", {})
    c.put("/api/v1/me/availability", json={"available": False})
    uplink(c, bytes([1, 169, 150, 181, 2, 0x10]))
    assert mailer.outbox[-1]["To"] == "garde@hopital.test"


def test_limites_envoyees_puis_confirmees(app_db, world):
    _, pushed = app_db
    c = login(client(app_db), "durand@hopital.test", {})
    pid = world["patient"].id
    r = c.put(f"/api/v1/patients/{pid}/limits", json={"low": 45, "high": 120})
    assert r.json() == {"version": 2, "state": "pending", "downlink": "poussee"}
    assert pushed[-1]["f_port"] == 2 and pushed[-1]["device_id"] == "holter-patient-1"
    uplink(c, bytes([0, 70, 64, 78, 0, 0x10]))  # encore l'ancienne version
    assert c.get(f"/api/v1/patients/{pid}").json()["limits"]["state"] == "pending"
    uplink(c, bytes([0, 70, 64, 78, 0, 0x20]))  # le holter annonce la version 2
    assert c.get(f"/api/v1/patients/{pid}").json()["limits"]["state"] == "applied"


def test_limites_incoherentes_refusees(app_db, world):
    c = login(client(app_db), "durand@hopital.test", {})
    assert c.put(f"/api/v1/patients/{world['patient'].id}/limits", json={"low": 90, "high": 100}).status_code == 422


def test_perte_de_signal(app_db, world):
    c = login(client(app_db), "durand@hopital.test", {})
    uplink(c, bytes([0, 70, 64, 78, 0, 0x10]))
    _tick(26)
    alerts = c.get("/api/v1/alerts").json()
    assert alerts[0]["kind"] == "perte_signal" and alerts[0]["severity"] == "importante"


def test_un_medecin_ne_voit_pas_les_patients_dun_autre(app_db, world):
    c = login(client(app_db), "martin@hopital.test", {})
    pid = world["patient"].id
    assert c.get(f"/api/v1/patients/{pid}").status_code == 404
    assert c.put(f"/api/v1/patients/{pid}/limits", json={"low": 45, "high": 120}).status_code == 404
    assert c.get("/api/v1/patients").json() == []


def test_admin_sans_acces_aux_donnees_medicales_via_actions(app_db, world):
    c = login(client(app_db), "admin@hopital.test", {})
    assert c.put(f"/api/v1/patients/{world['patient'].id}/limits", json={"low": 45, "high": 120}).status_code == 403


def test_jeton_node_red_obligatoire(app_db, world):
    c = client(app_db)
    r = c.post("/api/v1/internal/ttn/uplink", json={"end_device_ids": {}, "uplink_message": {}},
               headers={"Authorization": "Bearer mauvais"})
    assert r.status_code == 401


def test_acquittement_avec_conduite_tenue(app_db, world):
    c = login(client(app_db), "durand@hopital.test", {})
    uplink(c, bytes([1, 36, 34, 39, 1, 0x10]))
    a = c.get("/api/v1/alerts").json()[0]
    r = c.post(f"/api/v1/alerts/{a['id']}/ack", json={"outcome": "appel_ras", "note": "va bien"})
    assert r.json()["ack_outcome"] == "appel_ras"
    entry = next(e for e in c.get("/api/v1/audit").json() if e["event"] == "acquittement")
    assert entry["details"]["conduite"] == "Patient appelé, RAS"


def test_message_erreur_lisible(app_db, world):
    c = login(client(app_db), "durand@hopital.test", {})
    r = c.put(f"/api/v1/patients/{world['patient'].id}/limits", json={"low": 10, "high": 120})
    assert r.status_code == 422 and r.json()["detail"] == "La limite basse doit être entre 30 et 100 bpm."


def test_admin_ne_voit_pas_les_donnees_medicales(app_db, world):
    c = login(client(app_db), "admin@hopital.test", {})
    assert c.get("/api/v1/patients").status_code == 403
    assert c.get("/api/v1/alerts").status_code == 403
    assert c.get(f"/api/v1/patients/{world['patient'].id}/uplinks?start=2026-01-01T00:00:00&end=2026-01-02T00:00:00").status_code == 403
